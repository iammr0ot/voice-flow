
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Protocol


class Intent(str, Enum):
    DICTATE = "dictate"
    INSERT = "insert"
    REPLACE = "replace"
    DELETE = "delete"
    REWRITE = "rewrite"
    FORMAT = "format"
    SUMMARIZE = "summarize"
    QUERY = "query"
    UNDO = "undo"
    REDO = "redo"


class OperationType(str, Enum):
    INSERT = "insert"
    REPLACE = "replace"
    DELETE = "delete"
    FORMAT = "format"


@dataclass
class Transcript:
    transcript_id: str
    raw_text: str
    cleaned_text: str | None = None
    language: str = "en"
    confidence: float | None = None


@dataclass
class Document:
    document_id: str
    title: str
    content: str
    file_path: Path | None = None
    revision: int = 0


@dataclass
class EditingOperation:
    operation_id: str
    operation_type: OperationType
    target_text: str | None = None
    replacement_text: str | None = None
    start_offset: int | None = None
    end_offset: int | None = None
    requires_confirmation: bool = True


@dataclass
class CommandResult:
    success: bool
    message: str
    operation: EditingOperation | None = None


@dataclass
class ProcessingContext:
    mode: str
    target_application: str | None = None
    document_id: str | None = None
    selected_text: str | None = None


class AudioProvider(Protocol):
    def start(self) -> None: ...
    def stop(self) -> bytes: ...


class SpeechProvider(Protocol):
    def transcribe(self, audio: bytes) -> Transcript: ...


class LLMProvider(Protocol):
    def clean_text(self, text: str) -> str: ...
    def classify_intent(self, text: str) -> Intent: ...
    def generate_operation(
        self, instruction: str, context: ProcessingContext
    ) -> EditingOperation: ...


class DocumentRepository(Protocol):
    def get(self, document_id: str) -> Document: ...
    def save(self, document: Document) -> None: ...


class ExternalEditorAdapter(Protocol):
    def get_selected_text(self) -> str | None: ...
    def insert_text(self, text: str) -> None: ...
    def replace_selection(self, text: str) -> None: ...


class HistoryService(Protocol):
    def execute(self, operation: EditingOperation) -> CommandResult: ...
    def undo(self) -> bool: ...
    def redo(self) -> bool: ...
