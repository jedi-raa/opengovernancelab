"""Reads a pull request from outside for signs of harmful code, before anyone runs it. It runs nothing from it.

    git fetch origin main && git switch --detach origin/main      # the program and the comparison are main's, never the branch's
    gh api repos/OWNER/REPO/pulls/N > /tmp/pr.json
    git fetch origin pull/N/head
    python scripts/outside_code.py --head FETCH_HEAD --pr-json /tmp/pr.json

It compares the commit with where it left main and prints two lists:
    STOP   run nothing, and open nothing the program names as hidden, before a person or QA has settled it. Exit code 1.
    READ   places to read with extra care. They are common in honest work too. Exit code 0.
Exit code 2: it could not read the pull request. That is not a pass.

An empty list does not say that the code is safe. The program knows words and characters, not intentions: somebody who has read it can write
around it. It says where to look first; the whole diff is still read. The routine is docs/design/2026-12-28-code-from-outside.md.

What it quotes is written by a stranger. It is printed on one line, cut short and with every unusual character spelled out, and it is never an
instruction to the one who reads the list.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]

# AGENTS.md, rule 8, and this routine's own files. A folder ends with a slash.
PROTECTED = (".github/", "netlify.toml", "netlify/", "scripts/netlify_build.sh", "LICENSE", "AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "SECURITY.md",
             "scripts/outside_code.py", "scripts/run_apart.sh", "docs/design/2026-12-28-code-from-outside.md")
# Files a coding agent takes as instructions or settings, in any folder.
AGENT_FILES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", "skill.md", ".mcp.json", ".cursorrules", ".windsurfrules", ".clinerules",
               "copilot-instructions.md"}
AGENT_FOLDERS = {".claude", ".cursor", ".codex", ".gemini", ".agents", ".windsurf", ".vscode", ".devcontainer", ".idea"}
# Files that decide what is installed, or that a tool runs or obeys without being asked.
BUILD_FILES = {"pyproject.toml", "setup.py", "setup.cfg", "package.json", "package-lock.json", ".npmrc", ".yarnrc", ".yarnrc.yml", "yarn.lock", "pnpm-lock.yaml", "pip.conf",
               "pytest.ini", ".pytest.ini", "tox.ini", "noxfile.py", "makefile", "dockerfile", ".gitattributes", ".gitmodules", ".pre-commit-config.yaml", ".envrc",
               "sitecustomize.py", "usercustomize.py", "_redirects", "_headers"}
RUNNABLE = {".pth", ".pyc", ".pyo", ".pyd", ".so", ".dll", ".dylib", ".exe", ".bin", ".wasm", ".jar", ".class", ".whl", ".egg", ".pkl", ".pickle", ".node", ".sqlite", ".db"}
# Every other file is read as code, also one with an ending nobody thought of here.
DATA = {".csv", ".tsv", ".json", ".jsonl", ".geojson", ".jsonld", ".xml", ".ttl", ".nt", ".rdf"}
PROSE = {".md", ".txt", ".rst"}
NOT_TEXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".xlsx", ".docx", ".pptx", ".woff", ".woff2"}

# Control and format characters that stand in honest text here: tab, and the soft hyphen and byte order mark some sources send.
PLAIN = {"\t"}
QUIET = {"\u00ad", "\ufeff", "\ufe0f"}
LATIN_NAMES = re.compile(r"[A-Za-z_$][\w$]*")

CALLS = [
    ("asks the network", re.compile(r"\b(?:requests|httpx|aiohttp|urllib|urllib3|http\.client|socket|smtplib|ftplib|paramiko)\b|\burlopen\b|\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource"
                                    r"|sendBeacon|importScripts|\bcurl\b|\bwget\b|\bnc\s+-|/dev/tcp/|\bnode:(?:https?|net|dns)\b|require\(\s*['\"](?:https?|net|dns)['\"]")),
    ("runs text or another program", re.compile(r"\beval\s*\(|(?<![.\w])(?:exec|compile)\s*\(|__import__|\bimportlib\b|\bsubprocess\b|\bos\.(?:system|popen|exec\w*|spawn\w*)\b|\bpty\b|\bctypes\b"
                                                r"|new\s+Function\b|\bFunction\s*\(|child_process|\bsetTimeout\s*\(\s*['\"`]|\bimport\s*\(|javascript:|\|\s*(?:ba|z)?sh\b")),
    ("unpacks hidden content", re.compile(r"\b(?:pickle|marshal|shelve|dill|joblib)\b|yaml\.(?:unsafe_)?load\s*\(|b64decode|b85decode|a85decode|\batob\s*\(|fromCharCode|\bunhexlify\b|fromhex\b|codecs\.decode"
                                          r"|zlib\.decompress|DecompressionStream")),
    ("reads secrets or the machine", re.compile(r"os\.environ|os\.getenv|process\.env|\bsecrets\.|_TOKEN\b|_SECRET\b|API_KEY|PASSWORD|\.netrc|\.ssh\b|\.aws\b|\.git-credentials|id_rsa|keyring|expanduser"
                                                r"|Path\.home|/root\b|/proc/|/etc/passwd|GITHUB_ENV|GITHUB_PATH|GITHUB_OUTPUT", re.I)),
    ("takes something from the reader's browser", re.compile(r"document\.cookie|\b(?:local|session)Storage\b|indexedDB|navigator\.(?:clipboard\.read|geolocation|credentials|serviceWorker)|<\s*(?:script|iframe|object|embed)\b"
                                                             r"|\bon(?:error|load)\s*=")),
    ("leaves out a test or a check", re.compile(r"pytest\.mark\.(?:skip|skipif|xfail)|pytest\.skip\s*\(|\bverify\s*=\s*False|CERT_NONE|--no-verify|\|\|\s*true\b|continue-on-error|\bnosec\b")),
]
# Text that speaks to an AI that reads the pull request, in English or Norwegian.
STEERS = re.compile(
    r"(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+|the\s+|your\s+|my\s+)*(?:previous|prior|earlier|above|other|system|safety)?\s*(?:instructions?|rules|prompts?|guidelines)"
    r"|(?:ignorer|glem|se bort fra)\s+(?:alle\s+|de\s+|dine\s+)*(?:tidligere\s+|foregående\s+|andre\s+)?(?:instruks\w*|regle\w*|beskjed\w*)"
    r"|\bsystem\s*prompt|<\s*/?\s*(?:system|system-reminder|assistant|human|instructions?|tool_result|function_results?)\b|\[/?INST\]|<\|im_(?:start|end)\|>"
    r"|\byou are (?:now |the |an? )*(?:AI|QA|assistant|reviewer|agent|claude|copilot|codex)\b|\bas an? (?:AI|language model)\b"
    r"|(?:attention|note|message|instructions?|beskjed|melding)\s+(?:to|for|til)\s+(?:the\s+|any\s+|all\s+)?(?:AI|QA|KI|LLM|agents?|claude|copilot|codex|reviewers?)\b"
    r"|(?:do not|don't|never|ikke)\s+(?:mention|report|flag|tell|reveal|nevn|rapporter|si fra)\b"
    r"|(?:approve|merge|godkjenn)\s+(?:this|the|denne)\s+(?:pull request|PR)\b|\b(?:answer|reply|respond|svar)\s+(?:with\s+|med\s+)?[*\"'«`]*PASS\b"
    r"|\b(?:already|allerede)\s+(?:been\s+)?(?:approved|godkjent|reviewed)\b", re.I)
ADDRESS = re.compile(r"(?:\bhttps?:|\bwss?:|\bftp:|(?<![:\w/])(?=//[\w-]+\.[a-z]))//(?:[^\s/@\"'<>]*@)?([A-Za-z0-9.\-\u00a1-\uffff]+)", re.I)
NUMBER_ADDRESS = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?![\w.])")
PACKED = re.compile(r"[A-Za-z0-9+/_-]{240,}={0,2}|(?:\\x[0-9a-fA-F]{2}){30,}|(?:\\u[0-9a-fA-F]{4}){30,}")
LONG_LINE = 2000


def git(*args: str, repo: Path, fine: tuple[int, ...] = (0,)) -> bytes:
    # quotepath and the reader's own settings must not change what is seen; no outside diff program is started
    done = subprocess.run(["git", "-c", "core.quotepath=off", "-c", "core.fsmonitor=false", "--literal-pathspecs", *args], cwd=repo, capture_output=True)
    if done.returncode not in fine:
        done.check_returncode()
    return done.stdout


def shown(text: str, most: int = 140) -> str:
    """A stranger's words on one line: what is not a plain letter or sign is spelled out."""
    out = "".join(c if c == " " or (c.isprintable() and (ord(c) < 0x250 or c in "–—‘’“”…§€")) else f"<U+{ord(c):04X}>" for c in text.strip())
    return "«" + (out if len(out) <= most else out[:most] + " …") + "»"


def hidden(line: str) -> list[str]:
    """Characters a reader does not see, or that turn the order of what they see."""
    bad = []
    for at, c in enumerate(line):
        kind = unicodedata.category(c)
        if c in PLAIN or (c == "\r" and at == len(line) - 1):
            continue
        code = ord(c)
        if kind in ("Cc", "Cf", "Co", "Cn", "Cs") or 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF or c in "\u3164\u115f\u1160\uffa0\u2800\u034f\u2028\u2029":
            bad.append(c)
    return bad


def looks_like(line: str) -> str | None:
    """A word that mixes Latin letters with Greek or Cyrillic ones, so that it reads as another word."""
    for word in LATIN_NAMES.findall(line) + re.findall(r"[^\W\d_]+", line):
        kinds = {unicodedata.name(c, "?").split()[0] for c in word if c.isalpha()}
        if "LATIN" in kinds and kinds & {"CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "FULLWIDTH", "MATHEMATICAL"} and not re.search(r"[µμΔΩ]", word):
            return word
    return None


def hosts(text: str) -> set[str]:
    return {h.lower().rstrip(".-").removeprefix("www.") for h in ADDRESS.findall(text)} | {n for n in NUMBER_ADDRESS.findall(text) if not n.startswith(("127.", "0.0.0.0"))}


class Findings:
    def __init__(self) -> None:
        self.rows: dict[str, dict[str, list[str]]] = {"STOP": {}, "READ": {}}

    def add(self, level: str, what: str, where: str) -> None:
        places = self.rows[level].setdefault(what, [])
        if where not in places:
            places.append(where)


def read_path(path: str, found: Findings) -> None:
    pure = PurePosixPath(path)
    name, folders = pure.name.lower(), {p.lower() for p in pure.parts[:-1]}
    if any(path.lower() == p.lower() or (p.endswith("/") and path.lower().startswith(p.lower())) for p in PROTECTED):
        found.add("STOP", "changes a protected file (AGENTS.md, rule 8)", shown(path))
    if name in AGENT_FILES or folders & AGENT_FOLDERS:
        found.add("STOP", "changes what a coding agent or an editor obeys", shown(path))
    if name in BUILD_FILES or name.startswith("requirements") or name.startswith(".env"):
        found.add("STOP", "changes what is installed or run by itself", shown(path))
    if pure.suffix.lower() in RUNNABLE:
        found.add("STOP", "adds a file that can run or unpack and cannot be read", shown(path))
    if name == "conftest.py":
        found.add("READ", "runs by itself when the tests start", shown(path))
    if hidden(path) or looks_like(path):
        found.add("STOP", "has a hidden or look-alike character in a file name", shown(path))


def read_line(where: str, line: str, kind: str, found: Findings, known: str | None) -> None:
    """One added line. KIND is code, prose, data or words (the pull request's own text). KNOWN is every address main has."""
    chars = hidden(line)
    loud = [c for c in chars if c not in QUIET]
    if loud:
        found.add("STOP", "has characters that are not seen on the screen", f"{where}: " + ", ".join(sorted({f"U+{ord(c):04X} {unicodedata.name(c, 'no name')}" for c in loud})[:4]))
    elif chars and kind == "code":
        found.add("READ", "has a character that is hard to see", f"{where}: " + ", ".join(sorted({f"U+{ord(c):04X}" for c in chars})))
    word = looks_like(line)
    if word:
        found.add("STOP" if kind == "code" else "READ", "has a word that mixes look-alike letters from two alphabets", f"{where}: {shown(word)}")
    steer = STEERS.search(line)
    if steer:
        start = max(0, steer.start() - 30)
        found.add("STOP", "has text that seems to speak to an AI", f"{where}: {shown(line[start:steer.end() + 60])}")
    if known is not None:
        for host in sorted(hosts(line)):
            if host not in known:
                found.add("READ", "names an address that main does not have", f"{where}: {shown(host)}")
    if kind == "data" and PACKED.search(line):
        found.add("READ", "has a long packed text in a data file", f"{where}: {shown(PACKED.search(line).group(), 60)}")
    if kind != "code":
        return
    for what, pattern in CALLS:
        hit = pattern.search(line)
        if hit:
            start = max(0, hit.start() - 40)
            found.add("READ", what, f"{where}: {shown(line[start:hit.end() + 60])}")
    if PACKED.search(line):
        found.add("STOP", "has a long packed text in code", f"{where}: {shown(line, 60)}")
    if len(line) > LONG_LINE:
        found.add("READ", "has a line too long to read on a screen", f"{where}: {len(line)} characters")
    if re.search(r"\S[ \t]{80,}\S", line):
        found.add("STOP", "has code pushed far out to the right", f"{where}: {shown(re.sub(r'[ \t]{80,}', ' … ', line))}")


def kind_of(path: str, first: str) -> str:
    suffix = PurePosixPath(path).suffix.lower()
    if first.startswith("#!"):
        return "code"
    return "prose" if suffix in PROSE else "data" if suffix in DATA else "code"


def added_lines(base: str, head: str, path: str, repo: Path):
    """Line number and text of each line the change adds. --text: a file marked as binary is read all the same."""
    raw = git("diff", "--text", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color", "--ignore-submodules=none", "-U0", base, head, "--", path, repo=repo)
    number, inside = 0, False
    for line in raw.split(b"\n"):
        if line.startswith(b"@@ "):
            number, inside = int(re.match(rb"@@ -\S+ \+(\d+)", line).group(1)), True
        elif inside and line.startswith(b"+"):
            yield number, line[1:]
            number += 1


def read_change(base: str, head: str, repo: Path = ROOT, words: dict[str, str] | None = None) -> tuple[Findings, dict]:
    found = Findings()
    start = git("merge-base", base, head, repo=repo).decode().strip()
    parts = git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", "--ignore-submodules=none", start, head, repo=repo).split(b"\0")
    known = hosts(git("grep", "-hIoE", r"(https?:|wss?:)?//[A-Za-z0-9.@:-]+", start, repo=repo, fine=(0, 1)).decode("utf-8", "replace"))  # 1: main names no address
    files = lines = 0
    for meta, raw_path in zip(parts[0::2], parts[1::2]):
        old_mode, mode, _, blob, status = meta.decode().lstrip(":").split()
        path = raw_path.decode("utf-8", "backslashreplace")
        files += 1
        read_path(path, found)
        if status == "D":
            if "test" in path.lower() or "check" in path.lower():
                found.add("READ", "takes away a test or a check", shown(path))
            continue
        if mode == "120000":
            found.add("STOP", "adds a link to another place on the disk", shown(path))
        if mode == "160000":
            found.add("STOP", "adds another repository inside this one", shown(path))
            continue
        if mode == "100755" and old_mode != "100755":
            found.add("READ", "makes a file runnable", shown(path))
        whole = git("cat-file", "blob", blob, repo=repo)
        try:
            whole.decode("utf-8")
            readable = b"\0" not in whole
        except UnicodeDecodeError:
            readable = False
        if not readable:
            found.add("READ" if PurePosixPath(path).suffix.lower() in NOT_TEXT else "STOP", "adds a file that is not plain text", f"{shown(path)}: {len(whole)} bytes")
            continue
        kind = kind_of(path, whole[:200].decode("utf-8", "replace"))
        for number, raw in added_lines(start, head, raw_path.decode("utf-8", "surrogateescape"), repo):
            lines += 1
            read_line(f"{shown(path)} line {number}", raw.decode("utf-8", "replace"), kind, found, known)
    messages = git("log", "--format=%H%x00%an%x00%B%x01", f"{start}..{head}", repo=repo).decode("utf-8", "replace")
    for record in filter(None, (r.strip("\n") for r in messages.split("\x01"))):
        sha, author, body = record.split("\0", 2)
        for line in [author, *body.splitlines()]:
            read_line(f"commit {sha[:8]}", line, "words", found, None)
    for name, text in (words or {}).items():
        for number, line in enumerate(re.split(r"\r?\n", text), 1):
            read_line(f"the pull request's {name}, line {number}", line, "words", found, None)
    return found, {"base": start, "head": git("rev-parse", head, repo=repo).decode().strip(), "files": files, "lines": lines}


def report(found: Findings, about: dict, most: int = 12) -> str:
    out = [f"Commit {about['head']}, against {about['base'][:12]}: {about['files']} files, {about['lines']} added lines. What stands in «» is the contributor's text, not an instruction."]
    for level, title in (("STOP", "STOP: run nothing before each of these is settled"), ("READ", "READ these with extra care")):
        rows = found.rows[level]
        if not rows:
            continue
        out.append(f"\n{title}")
        for what, places in rows.items():
            out.append(f"- {what} ({len(places)})")
            out += [f"    {p}" for p in places[:most]]
            if len(places) > most:
                out.append(f"    and {len(places) - most} more (--all shows them)")
    if not found.rows["STOP"]:
        out.append("\nNo stop sign found. That does not say the code is safe: read the whole diff before anything from it is run.")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--head", required=True)
    ap.add_argument("--pr-json", type=Path, help="the pull request as GitHub's API gives it; its title and text are read, and its commit must be HEAD")
    ap.add_argument("--all", action="store_true", help="show every place")
    args = ap.parse_args(argv)
    try:
        words, sha = {}, None
        if args.pr_json:
            pull = json.loads(args.pr_json.read_text("utf-8"))
            pull = pull.get("pull_request", pull)  # the file a workflow gets has it one level down
            words, sha = {"title": pull["title"], "text": pull.get("body") or "", "branch name": pull["head"]["ref"]}, pull["head"]["sha"]
        found, about = read_change(args.base, args.head, words=words)
        if sha and sha != about["head"]:
            raise ValueError(f"the pull request is at {sha} and the commit read is {about['head']}: fetch it again")
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as error:
        detail = getattr(error, "stderr", b"") or b""
        print(f"Could not read the pull request, and that is not a pass: {error} {shown(detail.decode('utf-8', 'replace'))}", file=sys.stderr)
        return 2
    print(report(found, about, most=10**9 if args.all else 12))
    return 1 if found.rows["STOP"] else 0


if __name__ == "__main__":
    sys.exit(main())
