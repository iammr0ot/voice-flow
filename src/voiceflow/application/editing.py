from voiceflow.core.exceptions import CommandError, ConflictError
from voiceflow.core.interfaces import HistoryStore
from voiceflow.domain.editing import apply_operation
from voiceflow.domain.models import CommandResult, EditingOperation


class EditingService:
    """Applies operations to saved documents with persistent undo and redo."""

    def __init__(self, storage: HistoryStore) -> None:
        self._storage = storage

    def execute(self, operation: EditingOperation) -> CommandResult:
        if operation.document_id is None:
            raise CommandError("The edit has no target document.")
        document = self._storage.get(operation.document_id)
        if (
            operation.target_revision is not None
            and document.revision != operation.target_revision
        ):
            raise ConflictError("The document changed. Please try again.")
        before = document.content
        after = apply_operation(before, operation)
        if after == before:
            return CommandResult(False, "Nothing to change.", operation)
        document.content = after
        self._storage.save(document)
        self._storage.record_operation(operation, before, after, document.revision)
        return CommandResult(True, "Applied.", operation)

    def undo(self, document_id: str) -> bool:
        return self._restore(document_id, undo=True)

    def redo(self, document_id: str) -> bool:
        return self._restore(document_id, undo=False)

    def _restore(self, document_id: str, undo: bool) -> bool:
        entry = self._storage.next_history(document_id, undone=not undo)
        if entry is None:
            return False
        document = self._storage.get(document_id)
        expected = entry.after if undo else entry.before
        if document.content != expected:
            raise ConflictError(
                "The document was edited after that change, so it cannot be "
                "reversed safely. Use Ctrl+Z for typing, or see History."
            )
        document.content = entry.before if undo else entry.after
        self._storage.save(document)
        self._storage.set_undone(entry.seq, undo)
        return True
