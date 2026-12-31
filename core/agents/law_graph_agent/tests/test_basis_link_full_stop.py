"""A basis link that ends with a full stop is still placed on its section (issue #970).

No network. Cut from two real files of Lovdata's packs as they were on 27 December 2026: the header of
sf/sf-19800104-8566.xml without its table of contents, and the header and § 19 of Grunnloven, nl/nl-18140517-000.xml.
"""

from __future__ import annotations

import io
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import build_corpus_graph as corpus  # noqa: E402

REGULATION = '''<!DOCTYPE html><html lang="no"><head><title>Forskrift om renten på kontolån til statskassen. Særavtaler.</title><base href="https://lovdata.no/" /></head><body><header class="documentHeader" id="hode"><dl class="data-document-key-info"><dt class="legacyID">Datokode</dt><dd class="legacyID">FOR-1980-01-04-8566</dd><dt class="dokid">DokumentID</dt><dd class="dokid">SF/forskrift/1980-01-04-8566</dd><dt class="ministry">Departement</dt><dd class="ministry"><ul><li>Finansdepartementet</li></ul></dd><dt class="subunit">Etat</dt><dd class="subunit"><ul><li>Økonomiavd.</li></ul></dd><dt class="appliesTo">Gjelder for</dt><dd class="appliesTo">Norge</dd><dt class="basedOn">Hjemmel</dt><dd class="basedOn"><ul><li><a href="lov/1814-05-17/§19.">lov/1814-05-17/§19.</a></li></ul></dd><dt class="titleShort">Korttittel</dt><dd class="titleShort">Forskr. om rente på kontolån til statskassen</dd><dt class="title">Tittel</dt><dd class="title">Forskrift om renten på kontolån til statskassen. Særavtaler.</dd><dt class="refid">RefID</dt><dd class="refid">forskrift/1980-01-04-8566</dd><dt class="eli">European Legislative Identifier</dt><dd class="eli">/eli/forskrift/1980/01/04/8566</dd></dl></header></body></html>'''

GRUNNLOVEN = '''<!DOCTYPE html><html lang="nb"><head><title>Kongeriket Norges Grunnlov</title><base href="https://lovdata.no/" /></head><body><header class="documentHeader" id="hode"><dl class="data-document-key-info"><dt class="legacyID">Datokode</dt><dd class="legacyID">LOV-1814-05-17</dd><dt class="dokid">DokumentID</dt><dd class="dokid">NL/lov/1814-05-17</dd><dt class="title">Tittel</dt><dd class="title">Kongeriket Norges Grunnlov</dd></dl></header><main class="documentBody"><article class="legalArticle" data-lovdata-URL="NL/lov/1814-05-17/§19" data-name="§19" id="kapittel-2-paragraf-17"><h3 class="legalArticleHeader" data-text-align="center"><span class="legalArticleValue" data-legalArea="29.05">§ 19</span>.</h3><article class="legalP" id="kapittel-2-paragraf-17-ledd-1">Kongen våker over at statens eiendommer og regalier anvendes og bestyres på den av Stortinget bestemte og for samfunnet nyttigste måte.</article><article class="changesToParent">Endret ved grunnlovsvedtak 6 mai 2014 kunngjort ved <a href="forskrift/2014-05-09-613">res. 9 mai 2014 nr. 613</a>.</article></article></main></body></html>'''


def pack(path: Path, name: str, html: str) -> Path:
    data = html.encode()
    with tarfile.open(path, "w:bz2") as archive:
        member = tarfile.TarInfo(name)
        member.size = len(data)
        archive.addfile(member, io.BytesIO(data))
    return path


def test_the_regulation_is_tied_to_grunnloven_19(tmp_path: Path):
    graph = corpus.build_corpus_graph(pack(tmp_path / "laws.tar.bz2", "nl/nl-18140517-000.xml", GRUNNLOVEN),
                                      pack(tmp_path / "regulations.tar.bz2", "sf/sf-19800104-8566.xml", REGULATION))
    nodes = {n["id"]: n for n in graph["nodes"]}
    basis = [nodes[e["to"]] for e in graph["edges"] if e["type"] == "HJEMLER" and e["from"] == "forskrift:1980-01-04-8566"]
    assert [(n["type"], n.get("number"), n.get("law_id")) for n in basis] == [("section", "19", "law:1814-05-17-0")]
