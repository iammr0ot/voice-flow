from pathlib import Path
from typing import Protocol

from voiceflow.domain.commands import Command
from voiceflow.domain.models import (
    CommandResult,
    Document,
    EditingOperation,
    HistoryEntry,
    Transcript,
)


class AudioProvider(Protocol):
    def start(self) -> None: ...

    def stop(self) -> bytes:
        """Return mono float32 PCM at 16 kHz."""
        ...


class SpeechProvider(Protocol):
    def transcribe(self, audio: bytes) -> Transcript: ...


class LLMProvider(Protocol):
    def clean_text(self, text: str) -> str: ...

    def parse_command(self, instruction: str) -> Command: ...

    def transform(self, instruction: str, text: str) -> str:
        """Rewrite, summarize, or answer a question about text."""
        ...


class DocumentRepository(Protocol):
    def get(self, document_id: str) -> Document: ...

    def save(self, document: Document) -> None: ...


class HistoryStore(DocumentRepository, Protocol):
    def record_operation(
        self,
        operation: EditingOperation,
        before: str,
        after: str,
        revision_after: int,
    ) -> None: ...

    def next_history(self, document_id: str, undone: bool) -> HistoryEntry | None: ...

    def set_undone(self, seq: int, undone: bool) -> None: ...


class ExternalEditorAdapter(Protocol):
    def get_selected_text(self) -> str | None: ...

    def insert_text(self, text: str) -> None: ...

    def replace_selection(self, text: str) -> None: ...


class HistoryService(Protocol):
    def execute(self, operation: EditingOperation) -> CommandResult: ...

    def undo(self, document_id: str) -> bool: ...

    def redo(self, document_id: str) -> bool: ...


class PathProvider(Protocol):
    def user_data_dir(self) -> Path: ...
