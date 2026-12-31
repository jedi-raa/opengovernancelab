"""Runs a script of the tests' own in Node. It goes in on standard input: Linux refuses a single argument over 128 KiB, and a test that pastes whole parts of the portal soon has one."""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

NODE = shutil.which("node")


def run_node(script: str, *flags: str, **options: Any) -> subprocess.CompletedProcess[str]:
    return subprocess.run([NODE, *flags, "-"], input=script, capture_output=True, text=True, encoding="utf-8", **options)
