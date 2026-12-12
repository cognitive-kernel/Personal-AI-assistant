"""Source-attributed local knowledge index using SQLite FTS5."""
from __future__ import annotations

from contextlib import closing
import hashlib
import ipaddress
import re
import socket
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from ..infrastructure import database, schema
from ..adapters.pinned_http import PinnedHTTPSHandler

_ALLOWED_HOSTS = {"learn.microsoft.com", "www.w3schools.com", "microsoft.github.io"}
_MAX_BYTES = 2_000_000
_TIMEOUT_SECONDS = 12
_CHUNK_CHARS = 1800
_OVERLAP_CHARS = 250


_SOURCE_INDEX_MIGRATIONS = (
    database.Migration(1, "knowledge-source-index", (
        """CREATE TABLE knowledge_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            license_note TEXT NOT NULL DEFAULT 'Reuse terms not independently reviewed; retain source attribution.',
            status TEXT NOT NULL DEFAULT 'indexed',
            fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE knowledge_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id INTEGER NOT NULL REFERENCES knowledge_sources(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding_json TEXT,
            embedding_model TEXT,
            UNIQUE(source_id, chunk_index)
        )""",
        "CREATE VIRTUAL TABLE knowledge_chunks_fts USING fts5(content)",
        "CREATE INDEX idx_knowledge_chunks_source ON knowledge_chunks(source_id, chunk_index)",
    )),
)


def initialize_store() -> None:
    schema.initialize_store()

class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a small number of redirects, validating every target against the URL policy."""
    _MAX_REDIRECTS = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if len(getattr(req, "redirect_dict", {})) >= self._MAX_REDIRECTS:
            return None
        target = urllib.parse.urljoin(req.full_url, newurl)
        try:
            # Enforce scheme/host/port policy here. DNS is validated exactly once
            # by the pinned transport immediately before the TCP connection.
            _parse_url_policy(target)
        except ValueError:
            return None
        return super().redirect_request(req, fp, code, msg, headers, target)

class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.title_parts = [], []
        self._skip, self._in_title = 0, False
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header"}: self._skip += 1
        if tag == "title": self._in_title = True
        if tag in {"p", "div", "section", "article", "li", "h1", "h2", "h3", "br"}: self.parts.append("\n")
    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header"} and self._skip: self._skip -= 1
        if tag == "title": self._in_title = False
        if tag in {"p", "div", "section", "article", "li", "h1", "h2", "h3", "br"}: self.parts.append("\n")
    def handle_data(self, data):
        if self._in_title: self.title_parts.append(data)
        if not self._skip:
            cleaned = re.sub(r"\s+", " ", data).strip()
            if cleaned: self.parts.append(cleaned + " ")

def _parse_url_policy(url: str) -> urllib.parse.SplitResult:
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("URL نامعتبر یا بیش از حد طولانی است.")
    try:
        parsed = urllib.parse.urlsplit(url.strip())
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL نامعتبر است.") from exc
    if parsed.scheme != "https" or parsed.hostname not in _ALLOWED_HOSTS:
        raise ValueError("فعلاً فقط HTTPS از دامنه‌های رسمی allowlist شده پشتیبانی می‌شود.")
    if (parsed.username is not None or parsed.password is not None
            or parsed.netloc.endswith(":") or port not in (None, 443)):
        raise ValueError("URL نباید اطلاعات ورود یا پورت سفارشی داشته باشد.")
    if not parsed.path or parsed.path.startswith("//"):
        raise ValueError("مسیر URL معتبر نیست.")
    return parsed


def _public_addresses(hostname: str) -> list[str]:
    try:
        records = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("دامنه قابل resolve نیست.") from exc
    addresses = sorted({record[4][0] for record in records})
    try:
        safe = bool(addresses) and all(ipaddress.ip_address(address).is_global for address in addresses)
    except ValueError as exc:
        raise ValueError("DNS نشانی IP معتبر برنگرداند.") from exc
    if not safe:
        raise ValueError("دامنه به نشانی شبکه عمومی resolve نمی‌شود.")
    return addresses


def _validate_url(url: str) -> urllib.parse.SplitResult:
    parsed = _parse_url_policy(url)
    _public_addresses(parsed.hostname or "")
    return parsed


def _resolve_pinned_ip(url: str) -> str:
    # Resolve once per actual request and pin the connection to the validated IP.
    parsed = _parse_url_policy(url)
    return _public_addresses(parsed.hostname or "")[0]

def _fetch(url: str) -> tuple[str, str]:
    # Parse policy without resolving DNS; the transport validates every DNS
    # answer and pins the selected address immediately before connecting.
    parsed = _parse_url_policy(url)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _SafeRedirect,
        PinnedHTTPSHandler(_resolve_pinned_ip),
    )
    request = urllib.request.Request(urllib.parse.urlunsplit(parsed),
        headers={"User-Agent": "Personal-AI-Assistant-KnowledgeIndexer/0.1", "Accept": "text/html"}, method="GET")
    try:
        with opener.open(request, timeout=_TIMEOUT_SECONDS) as response:
            if response.status != 200: raise ValueError(f"منبع HTTP {response.status} برگرداند.")
            if response.headers.get_content_type() not in {"text/html", "application/xhtml+xml"}:
                raise ValueError("فعلاً فقط صفحات HTML پشتیبانی می‌شوند.")
            raw = response.read(_MAX_BYTES + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise ValueError("redirect به مقصد غیرمجاز یا بیش از ۳ مرحله بود؛ مقصد باید HTTPS و در فهرست دامنه‌های مجاز باشد.") from exc
        raise OSError(f"HTTP {exc.code}") from exc
    if len(raw) > _MAX_BYTES: raise ValueError("حجم صفحه از سقف ۲ مگابایت بیشتر است.")
    try: page = raw.decode(charset, errors="replace")
    except LookupError: page = raw.decode("utf-8", errors="replace")
    parser = _TextExtractor()
    parser.feed(page)
    text = re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t]+", " ", "".join(parser.parts))).strip()
    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()
    if len(text) < 200: raise ValueError("متن قابل استفاده کافی از صفحه استخراج نشد.")
    return title or parsed.path.rsplit("/", 1)[-1] or parsed.hostname, text

def _chunks(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    chunks, start = [], 0
    while start < len(text):
        end = min(len(text), start + _CHUNK_CHARS)
        if end < len(text):
            boundary = text.rfind(". ", start + _CHUNK_CHARS // 2, end)
            if boundary > start: end = boundary + 1
        chunk = text[start:end].strip()
        if chunk: chunks.append(chunk)
        if end >= len(text): break
        start = max(start + 1, end - _OVERLAP_CHARS)
    return chunks

def ingest_url(url: str, title: str | None = None) -> dict[str, Any]:
    # Network policy is enforced again at the pinned transport boundary; avoid
    # an unnecessary DNS lookup before the actual request.
    parsed = _parse_url_policy(url)
    canonical_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))
    fetched_title, content = _fetch(canonical_url)
    title = (title or fetched_title).strip()[:300]
    digest, chunks = hashlib.sha256(content.encode("utf-8")).hexdigest(), _chunks(content)
    license_note = "Reuse terms not independently reviewed; retain source attribution."
    initialize_store()
    with database.connection() as conn:
        existing = conn.execute("SELECT id, content_hash FROM knowledge_sources WHERE url=?", (canonical_url,)).fetchone()
        if existing and existing["content_hash"] == digest:
            count = conn.execute("SELECT COUNT(*) AS n FROM knowledge_chunks WHERE source_id=?", (existing["id"],)).fetchone()["n"]
            return {"source_id": existing["id"], "url": canonical_url, "title": title, "chunks": count, "unchanged": True, "status": "indexed"}
        if existing:
            source_id = existing["id"]
            conn.execute("DELETE FROM knowledge_chunks_fts WHERE rowid IN (SELECT id FROM knowledge_chunks WHERE source_id=?)", (source_id,))
            conn.execute("DELETE FROM knowledge_chunks WHERE source_id=?", (source_id,))
            conn.execute("UPDATE knowledge_sources SET title=?, content_hash=?, status='indexed', fetched_at=CURRENT_TIMESTAMP, license_note=? WHERE id=?",
                         (title, digest, license_note, source_id))
        else:
            cur = conn.execute("INSERT INTO knowledge_sources(url, title, content_hash, license_note) VALUES (?, ?, ?, ?)",
                               (canonical_url, title, digest, license_note))
            source_id = int(cur.lastrowid)
        for index, chunk in enumerate(chunks):
            cur = conn.execute("INSERT INTO knowledge_chunks(source_id, chunk_index, content) VALUES (?, ?, ?)", (source_id, index, chunk))
            conn.execute("INSERT INTO knowledge_chunks_fts(rowid, content) VALUES (?, ?)", (cur.lastrowid, chunk))
    return {"source_id": source_id, "url": canonical_url, "title": title, "chunks": len(chunks),
            "unchanged": False, "status": "indexed", "license_note": license_note}

def search(query: str, limit: int = 5) -> list[dict[str, Any]]:
    terms = re.findall(r"[\w-]{2,}", query.casefold(), flags=re.UNICODE)[:12]
    if not terms: return []
    fts_query = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)
    initialize_store()
    with database.connection() as conn:
        rows = conn.execute("""SELECT c.id, c.content, s.id AS source_id, s.title, s.url
            FROM knowledge_chunks_fts f JOIN knowledge_chunks c ON c.id=f.rowid
            JOIN knowledge_sources s ON s.id=c.source_id
            WHERE knowledge_chunks_fts MATCH ? ORDER BY bm25(knowledge_chunks_fts) LIMIT ?""",
            (fts_query, max(1, min(20, int(limit))))).fetchall()
    return [{"chunk_id": r["id"], "source_id": r["source_id"], "title": r["title"], "url": r["url"],
             "content": r["content"], "retrieval": "sqlite_fts5"} for r in rows]

def list_sources() -> list[dict[str, Any]]:
    initialize_store()
    with database.connection() as conn:
        rows = conn.execute("""SELECT s.id, s.url, s.title, s.content_hash, s.license_note, s.status,
            s.fetched_at, COUNT(c.id) AS chunk_count FROM knowledge_sources s
            LEFT JOIN knowledge_chunks c ON c.source_id=s.id GROUP BY s.id ORDER BY s.fetched_at DESC, s.id DESC""").fetchall()
    return [dict(row) for row in rows]



def import_source_index_export(export_path: str) -> dict[str, int]:
    """Import a versioned source-index export without opening Learning's database."""
    import json

    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Knowledge source-index export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 50 * 1024 * 1024:
        raise ValueError("Knowledge source-index export must be a regular file no larger than 50 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Knowledge source-index export is not valid UTF-8 JSON.") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "sources", "chunks", "sequences"}
        or payload.get("format") != "knowledge-source-index-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("sources"), list)
        or not isinstance(payload.get("chunks"), list)
        or len(payload["sources"]) > 10000
        or len(payload["chunks"]) > 200000
        or not isinstance(payload.get("sequences"), dict)
        or set(payload["sequences"]) != {"knowledge_sources", "knowledge_chunks"}
    ):
        raise ValueError("Knowledge source-index export contract is unsupported or invalid.")

    source_columns = ("id", "url", "title", "content_hash", "license_note", "status", "fetched_at", "created_at")
    chunk_columns = ("id", "source_id", "chunk_index", "content", "embedding_json", "embedding_model")
    sources = []
    for row in payload["sources"]:
        if not isinstance(row, dict) or set(row) != set(source_columns):
            raise ValueError("Knowledge source-index export contains an invalid source record.")
        if isinstance(row["id"], bool) or not isinstance(row["id"], int) or row["id"] < 1:
            raise ValueError("Knowledge source-index export contains an invalid source ID.")
        if not isinstance(row["url"], str) or not row["url"].strip() or len(row["url"]) > 2048:
            raise ValueError("Knowledge source-index export contains an invalid source URL.")
        for key in ("title", "content_hash", "license_note", "status", "fetched_at", "created_at"):
            if not isinstance(row[key], str) or len(row[key]) > 20000:
                raise ValueError("Knowledge source-index export contains invalid source metadata.")
        sources.append(row)
    if len({row["id"] for row in sources}) != len(sources) or len({row["url"] for row in sources}) != len(sources):
        raise ValueError("Knowledge source-index export contains duplicate source identifiers.")

    chunks = []
    for row in payload["chunks"]:
        if not isinstance(row, dict) or set(row) != set(chunk_columns):
            raise ValueError("Knowledge source-index export contains an invalid chunk record.")
        if any(isinstance(row[key], bool) or not isinstance(row[key], int) or row[key] < 1
               for key in ("id", "source_id")) or (
            isinstance(row["chunk_index"], bool)
            or not isinstance(row["chunk_index"], int)
            or row["chunk_index"] < 0
        ):
            raise ValueError("Knowledge source-index export contains invalid chunk identifiers.")
        if not isinstance(row["content"], str) or len(row["content"]) > 200000:
            raise ValueError("Knowledge source-index export contains invalid chunk content.")
        if row["embedding_json"] is not None and not isinstance(row["embedding_json"], str):
            raise ValueError("Knowledge source-index export contains invalid embedding JSON.")
        if row["embedding_model"] is not None and not isinstance(row["embedding_model"], str):
            raise ValueError("Knowledge source-index export contains invalid embedding model.")
        chunks.append(row)
    for key in ("knowledge_sources", "knowledge_chunks"):
        value = payload["sequences"][key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("Knowledge source-index export contains invalid sequence metadata.")
    source_ids_present = {row["id"] for row in sources}
    if any(row["source_id"] not in source_ids_present for row in chunks):
        raise ValueError("Knowledge source-index export contains chunks with missing source references.")

    initialize_store()
    source_ids: dict[int, int] = {}
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for row in sources:
            destination.execute(
                """INSERT INTO knowledge_sources(url,title,content_hash,license_note,status,fetched_at,created_at)
                   VALUES (?,?,?,?,?,?,?) ON CONFLICT(url) DO NOTHING""",
                tuple(row[key] for key in source_columns[1:]),
            )
            mapped = destination.execute(
                "SELECT id,content_hash FROM knowledge_sources WHERE url=?", (row["url"],)
            ).fetchone()
            if mapped is None or mapped["content_hash"] != row["content_hash"]:
                raise RuntimeError("Imported Knowledge source conflicts with module-owned source data.")
            source_ids[int(row["id"])] = int(mapped["id"])
        for row in chunks:
            mapped_source = source_ids[int(row["source_id"])]
            destination.execute(
                """INSERT INTO knowledge_chunks(source_id,chunk_index,content,embedding_json,embedding_model)
                   VALUES (?,?,?,?,?) ON CONFLICT(source_id,chunk_index) DO NOTHING""",
                (mapped_source,row["chunk_index"],row["content"],row["embedding_json"],row["embedding_model"]),
            )
            stored = destination.execute(
                """SELECT content,embedding_json,embedding_model FROM knowledge_chunks
                   WHERE source_id=? AND chunk_index=?""",
                (mapped_source,row["chunk_index"]),
            ).fetchone()
            if stored is None or tuple(stored) != (
                row["content"],row["embedding_json"],row["embedding_model"]
            ):
                raise RuntimeError("Imported Knowledge chunk conflicts with module-owned content.")
        destination.execute("DELETE FROM knowledge_chunks_fts")
        destination.execute(
            "INSERT INTO knowledge_chunks_fts(rowid,content) SELECT id,content FROM knowledge_chunks ORDER BY id"
        )
        for table, sequence in payload["sequences"].items():
            if sequence:
                current = destination.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
                ).fetchone()
                if current is None:
                    destination.execute(
                        "INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)", (table,sequence)
                    )
                elif int(current["seq"]) < sequence:
                    destination.execute(
                        "UPDATE sqlite_sequence SET seq=? WHERE name=?", (sequence,table)
                    )
        stored_source_count = int(destination.execute(
            "SELECT COUNT(*) FROM knowledge_sources WHERE url IN (" +
            ",".join("?" for _ in sources) + ")",
            tuple(row["url"] for row in sources),
        ).fetchone()[0]) if sources else 0
        stored_chunk_count = sum(
            int(destination.execute(
                "SELECT COUNT(*) FROM knowledge_chunks WHERE source_id=?", (new_id,)
            ).fetchone()[0])
            for new_id in source_ids.values()
        )
        fts_count = int(destination.execute("SELECT COUNT(*) FROM knowledge_chunks_fts").fetchone()[0])
        if (
            stored_source_count != len(sources)
            or stored_chunk_count < len(chunks)
            or fts_count != int(destination.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0])
        ):
            raise RuntimeError("Knowledge source-index export failed row-count validation.")
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        violations = destination.execute("PRAGMA foreign_key_check").fetchall()
        if integrity is None or integrity[0] != "ok" or violations:
            raise RuntimeError("Knowledge database failed integrity validation after source-index import.")
    return {"sources": len(sources), "chunks": len(chunks)}
