from pathlib import Path
from typing import Protocol

from voiceflow.domain.models import (
    CommandResult,
    Document,
    EditingOperation,
    Intent,
    ProcessingContext,
    Transcript,
)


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


class PathProvider(Protocol):
    def user_data_dir(self) -> Path: ...
