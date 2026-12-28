from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Intent(str, Enum):
    DICTATE = "dictate"
    INSERT = "insert"
    REPLACE = "replace"
    DELETE = "delete"
    REWRITE = "rewrite"
    MOVE = "move"
    FORMAT = "format"
    SUMMARIZE = "summarize"
    QUERY = "query"
    UNDO = "undo"
    REDO = "redo"


class OperationType(str, Enum):
    INSERT = "insert"
    REPLACE = "replace"
    DELETE = "delete"
    MOVE = "move"
    FORMAT = "format"


@dataclass(slots=True)
class Transcript:
    transcript_id: str
    raw_text: str
    cleaned_text: str | None = None
    language: str = "en"
    confidence: float | None = None

    def __post_init__(self) -> None:
        if not self.transcript_id.strip():
            raise ValueError("transcript_id must not be empty")
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")


@dataclass(slots=True)
class Document:
    document_id: str
    title: str
    content: str
    file_path: Path | None = None
    revision: int = 0

    def __post_init__(self) -> None:
        if not self.document_id.strip():
            raise ValueError("document_id must not be empty")
        if self.revision < 0:
            raise ValueError("revision must not be negative")


@dataclass(slots=True)
class EditingOperation:
    operation_id: str
    operation_type: OperationType
    target_text: str | None = None
    replacement_text: str | None = None
    start_offset: int | None = None
    end_offset: int | None = None
    requires_confirmation: bool = True
    document_id: str | None = None
    target_revision: int | None = None
    destination_offset: int | None = None
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if not self.operation_id.strip():
            raise ValueError("operation_id must not be empty")
        if (self.start_offset is None) != (self.end_offset is None):
            raise ValueError("start_offset and end_offset must be set together")
        if self.start_offset is not None and self.end_offset is not None:
            if self.start_offset < 0 or self.end_offset < self.start_offset:
                raise ValueError("operation offsets must be non-negative and ordered")


@dataclass(frozen=True, slots=True)
class CommandResult:
    success: bool
    message: str
    operation: EditingOperation | None = None


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    seq: int
    operation_type: str
    before: str
    after: str
    undone: bool
    created_at: str


__all__ = [
    "CommandResult",
    "Document",
    "EditingOperation",
    "HistoryEntry",
    "Intent",
    "OperationType",
    "Transcript",
]
