"""Read every source in the manifest and turn it into chunks with provenance.

Four kinds, four parsers, one shape out. Each source also gets a content hash,
so a re-sync can re-ingest only the sources whose bytes actually changed (see
`changed_sources`). Decoding is tolerant and parsing is guarded per source, so
one mis-encoded or malformed file does not zero out the whole knowledge base.
"""

from __future__ import annotations

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path

from .schema import Chunk, Source


def _hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()[:16]


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _sections_markdown(text: str) -> list[tuple[str, str]]:
    """Each H2 (## ) starts a section. Content under the H1 title or before the
    first H2 is kept as a leading section under the title, not dropped."""
    out, title, heading, body = [], "Overview", None, []

    def flush():
        if heading is not None:
            b = "\n".join(body).strip()
            if b:
                out.append((heading, b))

    for line in text.splitlines():
        if line.startswith("## "):
            flush()
            heading, body = line[3:].strip(), []
        elif line.startswith("# "):
            title = line[2:].strip()
            if heading is None:
                heading, body = title, []
        else:
            if heading is None:
                heading, body = title, []
            body.append(line)
    flush()
    return out


def _sections_faq(text: str) -> list[tuple[str, str]]:
    items = json.loads(text)
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        q, a = it.get("q"), it.get("a")
        if q and a:                       # skip entries missing either field
            out.append((q.strip(), a.strip()))
    return out


def _sections_text(text: str) -> list[tuple[str, str]]:
    out, heading, body = [], None, []
    for line in text.splitlines():
        if line.startswith("Section:"):
            if heading is not None:
                out.append((heading, "\n".join(body).strip()))
            heading, body = line[len("Section:"):].strip(), []
        elif heading is not None:
            body.append(line)
    if heading is not None:
        out.append((heading, "\n".join(body).strip()))
    return [(h, b) for h, b in out if b]


class _WikiParser(HTMLParser):
    """Collect (heading, body) pairs from an exported wiki page. Headings come
    from h1/h2/h3; body from p/li/td so list and table content is not lost.
    Content before the first heading is kept under 'Overview'."""

    _BODY = ("p", "li", "td")

    def __init__(self) -> None:
        super().__init__()
        self.sections: list[tuple[str, str]] = []
        self._heading: str | None = None
        self._mode: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3"):
            self._mode, self._buf = "h", []
        elif tag in self._BODY:
            self._mode, self._buf = "b", []

    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3"):
            self._heading = "".join(self._buf).strip()
            self._mode, self._buf = None, []
        elif tag in self._BODY:
            body = "".join(self._buf).strip()
            if body:
                self.sections.append((self._heading or "Overview", body))
            self._mode, self._buf = None, []

    def handle_data(self, data):
        if self._mode in ("h", "b"):
            self._buf.append(data)


def _sections_html(text: str) -> list[tuple[str, str]]:
    p = _WikiParser()
    p.feed(text)
    return p.sections


_PARSERS = {
    "markdown": _sections_markdown,
    "faq": _sections_faq,
    "text": _sections_text,
    "html": _sections_html,
}


def load_manifest(data_dir) -> list[dict]:
    return json.loads((Path(data_dir) / "sources.json").read_text())


def read_source(entry: dict, base_dir) -> tuple[Source, list[Chunk]]:
    raw = (Path(base_dir) / entry["path"]).read_bytes()
    pairs = _PARSERS[entry["kind"]](_decode(raw))
    src = Source(
        id=entry["id"], kind=entry["kind"], path=entry["path"],
        version=entry["version"], content_hash=_hash(raw),
    )
    chunks = [
        Chunk(source_id=src.id, ordinal=i, heading=h, text=b)
        for i, (h, b) in enumerate(pairs)
    ]
    return src, chunks


def ingest_all(data_dir) -> tuple[list[Source], list[Chunk]]:
    base = Path(data_dir) / "sources"
    sources, chunks = [], []
    for entry in load_manifest(data_dir):
        try:
            s, cs = read_source(entry, base)
        except Exception as e:  # one bad file should not sink the whole base
            print(f"[source-of-truth] skipping source {entry.get('id', '?')}: {e}", flush=True)
            continue
        sources.append(s)
        chunks.extend(cs)
    return sources, chunks


def changed_sources(data_dir, known_hashes: dict[str, str]) -> list[str]:
    """The ids of sources whose content hash differs from `known_hashes` (a
    {source_id: hash} map saved from a previous run), so a re-sync re-ingests
    only what changed. This is what the content hash is for."""
    base = Path(data_dir) / "sources"
    changed = []
    for entry in load_manifest(data_dir):
        raw = (base / entry["path"]).read_bytes()
        if _hash(raw) != known_hashes.get(entry["id"]):
            changed.append(entry["id"])
    return changed
