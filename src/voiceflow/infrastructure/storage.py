"""Markdown files for content, SQLite for metadata and history.

Use from one thread only (the UI thread).
"""

import hashlib
import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from voiceflow.core.exceptions import (
    ConflictError,
    DocumentNotFoundError,
    StorageError,
)
from voiceflow.domain.models import (
    Document,
    EditingOperation,
    HistoryEntry,
    Transcript,
)

_SCHEMA_VERSION = 1
_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, file_path TEXT NOT NULL,
    revision INTEGER NOT NULL, content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, mode TEXT NOT NULL,
    started_at TEXT NOT NULL, ended_at TEXT);
CREATE TABLE IF NOT EXISTS operations (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL,
    document_id TEXT NOT NULL REFERENCES documents(id),
    operation_type TEXT NOT NULL, before_content TEXT NOT NULL,
    after_content TEXT NOT NULL, revision_before INTEGER NOT NULL,
    revision_after INTEGER NOT NULL, undone INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS operations_by_document
    ON operations(document_id, undone, seq);
CREATE TABLE IF NOT EXISTS transcripts (
    id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
    raw_text TEXT NOT NULL, cleaned_text TEXT, created_at TEXT NOT NULL);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise DocumentNotFoundError(f"The file is missing: {path}") from error
    except (OSError, UnicodeDecodeError) as error:
        raise StorageError(f"Cannot read {path.name}: {error}") from error


def _write(path: Path, content: str) -> None:
    """Atomic write: a failure leaves the previous file untouched."""
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise StorageError(f"Cannot save {path.name}: {error}") from error


class Storage:
    def __init__(self, data_dir: Path) -> None:
        self._documents = data_dir / "documents"
        self._backups = data_dir / "backups"
        try:
            self._documents.mkdir(parents=True, exist_ok=True)
            self._backups.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(data_dir / "voiceflow.db")
            self._db.row_factory = sqlite3.Row
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version > _SCHEMA_VERSION:
                raise StorageError("The database was made by a newer VoiceFlow.")
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(_SCHEMA)
            self._db.execute(f"PRAGMA user_version={_SCHEMA_VERSION}")
        except (OSError, sqlite3.Error) as error:
            raise StorageError(f"Cannot open storage: {error}") from error

    def close(self) -> None:
        self._db.close()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        try:
            with self._db:
                yield self._db
        except sqlite3.Error as error:
            raise StorageError(f"Database error: {error}") from error

    # Documents

    def _row(self, document_id: str) -> sqlite3.Row:
        with self._transaction() as db:
            row = db.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        if row is None:
            raise DocumentNotFoundError(f"Unknown document: {document_id}")
        return row

    def create(self, title: str, content: str = "") -> Document:
        document_id = str(uuid4())
        slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:40] or "note"
        path = self._documents / f"{slug}-{document_id[:8]}.md"
        _write(path, content)
        now = _now()
        with self._transaction() as db:
            db.execute(
                "INSERT INTO documents VALUES (?, ?, ?, 0, ?, ?, ?)",
                (document_id, title, str(path), _hash(content), now, now),
            )
        return Document(document_id, title, content, path, 0)

    def list_documents(self, query: str = "") -> list[tuple[str, str]]:
        """(id, title) pairs, newest first, filtered by title or content."""
        with self._transaction() as db:
            rows = db.execute(
                "SELECT id, title, file_path FROM documents ORDER BY updated_at DESC"
            ).fetchall()
        needle = query.casefold()
        result = []
        for row in rows:
            if needle and needle not in row["title"].casefold():
                try:
                    if needle not in _read(Path(row["file_path"])).casefold():
                        continue
                except (StorageError, DocumentNotFoundError):
                    continue
            result.append((row["id"], row["title"]))
        return result

    def get(self, document_id: str) -> Document:
        row = self._row(document_id)
        path = Path(row["file_path"])
        content = _read(path)
        revision = row["revision"]
        if _hash(content) != row["content_hash"]:  # edited outside VoiceFlow
            revision += 1
            with self._transaction() as db:
                db.execute(
                    "UPDATE documents SET revision=?, content_hash=?, updated_at=? "
                    "WHERE id=?",
                    (revision, _hash(content), _now(), document_id),
                )
        return Document(document_id, row["title"], content, path, revision)

    def save(self, document: Document) -> None:
        row = self._row(document.document_id)
        path = Path(row["file_path"])
        current = _read(path) if path.exists() else None
        if document.revision != row["revision"] or (
            current is not None and _hash(current) != row["content_hash"]
        ):
            raise ConflictError("The document changed on disk since it was opened.")
        if current == document.content:
            return
        if current is not None:
            _write(self._backups / f"{document.document_id}.bak", current)
        _write(path, document.content)
        with self._transaction() as db:
            db.execute(
                "UPDATE documents SET revision=?, content_hash=?, updated_at=? "
                "WHERE id=?",
                (
                    document.revision + 1,
                    _hash(document.content),
                    _now(),
                    document.document_id,
                ),
            )
        document.revision += 1

    # Operation history

    def record_operation(
        self,
        operation: EditingOperation,
        before: str,
        after: str,
        revision_after: int,
    ) -> None:
        with self._transaction() as db:
            db.execute(  # a new edit discards the redo stack
                "DELETE FROM operations WHERE document_id=? AND undone=1",
                (operation.document_id,),
            )
            db.execute(
                "INSERT INTO operations (id, document_id, operation_type, "
                "before_content, after_content, revision_before, revision_after, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    operation.operation_id,
                    operation.document_id,
                    operation.operation_type.value,
                    before,
                    after,
                    revision_after - 1,
                    revision_after,
                    _now(),
                ),
            )

    def history(self, document_id: str, limit: int = 100) -> list[HistoryEntry]:
        with self._transaction() as db:
            rows = db.execute(
                "SELECT * FROM operations WHERE document_id=? "
                "ORDER BY seq DESC LIMIT ?",
                (document_id, limit),
            ).fetchall()
        return [self._entry(row) for row in rows]

    def next_history(self, document_id: str, undone: bool) -> HistoryEntry | None:
        """The next entry to redo (undone=True) or undo (undone=False)."""
        order = "ASC" if undone else "DESC"
        with self._transaction() as db:
            row = db.execute(
                "SELECT * FROM operations WHERE document_id=? AND undone=? "
                f"ORDER BY seq {order} LIMIT 1",
                (document_id, int(undone)),
            ).fetchone()
        return None if row is None else self._entry(row)

    def set_undone(self, seq: int, undone: bool) -> None:
        with self._transaction() as db:
            db.execute(
                "UPDATE operations SET undone=? WHERE seq=?", (int(undone), seq)
            )

    @staticmethod
    def _entry(row: sqlite3.Row) -> HistoryEntry:
        return HistoryEntry(
            row["seq"],
            row["operation_type"],
            row["before_content"],
            row["after_content"],
            bool(row["undone"]),
            row["created_at"],
        )

    # Sessions and transcripts

    def start_session(self, mode: str) -> str:
        session_id = str(uuid4())
        with self._transaction() as db:
            db.execute(
                "INSERT INTO sessions VALUES (?, ?, ?, NULL)",
                (session_id, mode, _now()),
            )
        return session_id

    def end_session(self, session_id: str) -> None:
        with self._transaction() as db:
            db.execute(
                "UPDATE sessions SET ended_at=? WHERE id=?", (_now(), session_id)
            )

    def add_transcript(self, session_id: str, transcript: Transcript) -> None:
        with self._transaction() as db:
            db.execute(
                "INSERT INTO transcripts VALUES (?, ?, ?, ?, ?)",
                (
                    transcript.transcript_id,
                    session_id,
                    transcript.raw_text,
                    transcript.cleaned_text,
                    _now(),
                ),
            )

    def set_cleaned(self, transcript_id: str, cleaned_text: str) -> None:
        with self._transaction() as db:
            db.execute(
                "UPDATE transcripts SET cleaned_text=? WHERE id=?",
                (cleaned_text, transcript_id),
            )

    def recent_transcripts(self, limit: int = 50) -> list[tuple[str, str, str]]:
        """(created_at, raw_text, cleaned_text), newest first."""
        with self._transaction() as db:
            rows = db.execute(
                "SELECT created_at, raw_text, cleaned_text FROM transcripts "
                "ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [(row[0], row[1], row[2] or "") for row in rows]
