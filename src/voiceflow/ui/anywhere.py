"""System-wide dictation and selected-text editing in other applications."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from voiceflow.application.commands import CommandService, Outcome
from voiceflow.application.dictation import Cleanup, DictationService
from voiceflow.core.exceptions import ExternalEditorError, VoiceFlowError
from voiceflow.domain.editing import apply_operation
from voiceflow.domain.models import Intent, Transcript
from voiceflow.infrastructure.storage import Storage
from voiceflow.infrastructure.windows import ClipboardEditorAdapter, TargetWindow
from voiceflow.ui.dialogs import confirm_change, review_cleanup, show_text
from voiceflow.ui.overlay import Overlay
from voiceflow.ui.voice import VoiceSession

log = logging.getLogger(__name__)


def wait(milliseconds: int) -> None:
    """Pause while still serving events, including clipboard requests."""
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


class AnywhereController:
    def __init__(
        self,
        session: VoiceSession,
        storage: Storage,
        session_id: str,
        dictation: DictationService,
        commands: CommandService,
        overlay: Overlay,
    ) -> None:
        self._session = session
        self._storage = storage
        self._session_id = session_id
        self._dictation = dictation
        self._commands = commands
        self._overlay = overlay
        self._last_edited: int | None = None
        self.busy = False  # true while touching another application

    def _adapter(self, target: TargetWindow) -> ClipboardEditorAdapter:
        return ClipboardEditorAdapter(QApplication.clipboard(), target, wait)

    @contextmanager
    def _external(self) -> Iterator[None]:
        """Report failures and block new hotkeys while editing another app."""
        self.busy = True
        try:
            yield
        except VoiceFlowError as error:
            log.warning("External edit failed: %s", type(error).__name__)
            self._session.fail(str(error))
        finally:
            self.busy = False

    # Dictation

    def dictate(self, target: TargetWindow) -> None:
        adapter = self._adapter(target)
        self._session.start(lambda transcript: self._dictated(transcript, adapter))

    def _dictated(
        self, transcript: Transcript, adapter: ClipboardEditorAdapter
    ) -> None:
        self._storage.add_transcript(self._session_id, transcript)
        self._session.process(
            lambda: self._dictation.clean(transcript.raw_text),
            lambda cleanup: self._insert(transcript, cleanup, adapter),
        )

    def _insert(
        self,
        transcript: Transcript,
        cleanup: Cleanup,
        adapter: ClipboardEditorAdapter,
    ) -> None:
        self._storage.set_cleaned(transcript.transcript_id, cleanup.text)
        text = cleanup.text
        if not text:
            self._session.fail("Nothing to insert.")
            return
        with self._external():
            if cleanup.needs_review:
                self._session.finish()
                text = review_cleanup(None, transcript.raw_text, text)
                if text is None:
                    return
                adapter.focus()
            adapter.insert_text(text)
            self._last_edited = adapter.target.hwnd
            self._session.finish()
            self._overlay.status(cleanup.warning or "Inserted", 4000)

    # Editing

    def edit(self, target: TargetWindow) -> None:
        adapter = self._adapter(target)
        with self._external():
            # Read the selection now, so "this" means what is selected right now.
            selected = adapter.get_selected_text()
            if not selected:
                raise ExternalEditorError("Select some text first.")
            self._session.start(
                lambda transcript: self._heard(transcript, adapter, selected)
            )

    def _heard(
        self,
        transcript: Transcript,
        adapter: ClipboardEditorAdapter,
        selected: str,
    ) -> None:
        self._storage.add_transcript(self._session_id, transcript)
        self._session.process(
            lambda: self._commands.handle(
                transcript.raw_text,
                selected,
                cursor=len(selected),
                selection=(0, len(selected)),
            ),
            lambda outcome: self._apply(outcome, adapter, selected),
        )

    def _apply(
        self, outcome: Outcome, adapter: ClipboardEditorAdapter, selected: str
    ) -> None:
        self._session.finish()
        self._overlay.hide()
        with self._external():
            if outcome.history is Intent.UNDO:
                adapter.focus()
                self.undo(adapter.target)
            elif outcome.history is Intent.REDO:
                raise ExternalEditorError("Use the application's own redo.")
            elif outcome.answer is not None:
                show_text(None, "Answer", outcome.answer)
            elif outcome.operation is not None:
                result = apply_operation(selected, outcome.operation)
                # Always preview: some editors copy a whole line with no selection.
                if not confirm_change(None, selected, result):
                    return
                adapter.focus()
                if adapter.get_selected_text() != selected:
                    raise ExternalEditorError(
                        "The selection changed, so nothing was replaced."
                    )
                adapter.replace_selection(result)
                self._last_edited = adapter.target.hwnd
                self._overlay.status("Replaced", 3000)

    def undo(self, target: TargetWindow) -> None:
        if target.hwnd != self._last_edited:
            self._overlay.status("Nothing from VoiceFlow to undo here.", 3000)
            return
        with self._external():
            self._adapter(target).undo()
            self._last_edited = None
            self._overlay.status("Sent undo", 2000)
