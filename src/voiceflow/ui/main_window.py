"""Notes workspace, tray icon and global hotkeys."""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QSplitter,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from voiceflow.application.commands import CommandService, Outcome
from voiceflow.application.dictation import Cleanup, DictationService
from voiceflow.application.editing import EditingService
from voiceflow.core.config import AppConfig
from voiceflow.core.exceptions import ConflictError, VoiceFlowError
from voiceflow.domain.editing import apply_operation
from voiceflow.domain.models import (
    Document,
    EditingOperation,
    Intent,
    OperationType,
    Transcript,
)
from voiceflow.domain.text import join_for_insert
from voiceflow.infrastructure import windows
from voiceflow.infrastructure.storage import Storage
from voiceflow.ui.anywhere import AnywhereController
from voiceflow.ui.dialogs import (
    SettingsDialog,
    confirm_change,
    review_cleanup,
    show_history,
    show_text,
)
from voiceflow.ui.overlay import Overlay
from voiceflow.ui.voice import VoiceSession

log = logging.getLogger(__name__)

_DICTATE, _EDIT, _UNDO, _CANCEL = 1, 2, 3, 4


# Qt counts positions in UTF-16 units; Python counts code points.
def _to_python(text: str, position: int) -> int:
    return len(text.encode("utf-16-le")[: position * 2].decode("utf-16-le", "ignore"))


def _to_qt(text: str, offset: int) -> int:
    return len(text[:offset].encode("utf-16-le")) // 2


@dataclass(frozen=True, slots=True)
class _Snapshot:
    """The document as it was when the user started speaking."""

    document_id: str
    content: str
    revision: int
    cursor: int
    selection: tuple[int, int]


class MainWindow(QMainWindow):
    def __init__(
        self,
        config: AppConfig,
        storage: Storage,
        session_id: str,
        session: VoiceSession,
        dictation: DictationService,
        commands: CommandService,
    ) -> None:
        super().__init__()
        self._config = config
        self._storage = storage
        self._session_id = session_id
        self._session = session
        self._dictation = dictation
        self._commands = commands
        self._editing = EditingService(storage)
        self._overlay = Overlay()
        self._anywhere = AnywhereController(
            session, storage, session_id, dictation, commands, self._overlay
        )
        self._document: Document | None = None
        self._loading = False

        self.setWindowTitle("VoiceFlow")
        self.resize(1000, 650)
        self._build_widgets()
        self._build_actions()
        self._build_tray()

        self._autosave = QTimer(self)
        self._autosave.setSingleShot(True)
        self._autosave.setInterval(1500)
        self._autosave.timeout.connect(self._flush)

        session.state_changed.connect(self._on_state)
        session.level_changed.connect(self._on_level)
        session.failed.connect(self._notify)

        self._refresh_list()
        if self._list.count():
            self._list.setCurrentRow(0)  # reopen the last edited note
        self._register_hotkeys()

    # Layout

    def _build_widgets(self) -> None:
        self._search = QLineEdit(placeholderText="Search notes")
        self._search.setAccessibleName("Search notes")
        self._search.textChanged.connect(lambda _: self._refresh_list())
        self._list = QListWidget()
        self._list.setAccessibleName("Notes")
        self._list.currentItemChanged.connect(self._on_selected)
        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.addWidget(self._search)
        side_layout.addWidget(self._list)

        self._editor = QPlainTextEdit()
        self._editor.setAccessibleName("Note text")
        self._editor.setEnabled(False)
        self._editor.textChanged.connect(self._on_text_changed)
        self._heard = QLabel(wordWrap=True)
        self._heard.setTextFormat(Qt.TextFormat.PlainText)
        self._heard.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.addWidget(self._editor, 1)
        main_layout.addWidget(self._heard)

        splitter = QSplitter()
        splitter.addWidget(side)
        splitter.addWidget(main)
        splitter.setSizes([250, 750])
        self.setCentralWidget(splitter)

        self._level = QProgressBar(maximum=100, textVisible=False)
        self._level.setMaximumWidth(150)
        self._level.setAccessibleName("Microphone level")
        self.statusBar().addPermanentWidget(self._level)

    def _action(
        self, text: str, slot: Callable[[], None], shortcut: str = ""
    ) -> QAction:
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(lambda _checked=False: self._guarded(slot))
        return action

    def _build_actions(self) -> None:
        dictate = self._action("Dictate", self._toggle_dictation, "Ctrl+D")
        command = self._action("Voice command", self._toggle_command, "Ctrl+E")
        cancel = self._action("Cancel", self._session.cancel, "Escape")
        undo = self._action("Undo voice edit", self._undo, "Ctrl+Alt+Shift+Z")
        redo = self._action("Redo voice edit", self._redo, "Ctrl+Alt+Shift+Y")
        new = self._action("New note", self._new_note, "Ctrl+N")

        file_menu = self.menuBar().addMenu("File")
        file_menu.addActions(
            [
                new,
                self._action("Settings", self._settings),
                self._action("Quit", self.quit, "Ctrl+Q"),
            ]
        )
        voice_menu = self.menuBar().addMenu("Voice")
        voice_menu.addActions(
            [
                dictate,
                command,
                self._action("Type a command", self._typed_command, "Ctrl+K"),
                cancel,
                undo,
                redo,
            ]
        )
        view_menu = self.menuBar().addMenu("History")
        view_menu.addActions(
            [
                self._action("Voice edit history", self._history),
                self._action("Recent transcripts", self._transcripts),
            ]
        )
        toolbar = self.addToolBar("Main")
        toolbar.setMovable(False)
        toolbar.addActions([new, dictate, command, cancel, undo, redo])

    def _build_tray(self) -> None:
        self._tray: QSystemTrayIcon | None = None
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_MediaVolume)
        self.setWindowIcon(icon)
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self._tray = QSystemTrayIcon(icon, self)
        menu = QMenu(self)
        menu.addActions(
            [
                self._action("Open VoiceFlow", self._show),
                self._action("Quit", self.quit),
            ]
        )
        self._tray.setContextMenu(menu)
        self._tray.setToolTip("VoiceFlow")
        self._tray.activated.connect(
            lambda reason: reason == QSystemTrayIcon.ActivationReason.Trigger
            and self._show()
        )
        self._tray.show()

    def _show(self) -> None:
        self.showNormal()
        self.activateWindow()

    def _notify(self, message: str) -> None:
        self.statusBar().showMessage(message, 10_000)
        if not self.isActiveWindow():
            self._overlay.status(message, 6000)

    def _guarded(self, work: Callable[[], None]) -> None:
        try:
            work()
        except VoiceFlowError as error:
            self._notify(str(error))

    # Hotkeys

    def _register_hotkeys(self) -> None:
        failed = []
        for hotkey_id, spec in (
            (_DICTATE, self._config.hotkey_dictate),
            (_EDIT, self._config.hotkey_edit),
            (_UNDO, self._config.hotkey_undo),
        ):
            try:
                if not windows.register_hotkey(int(self.winId()), hotkey_id, spec):
                    failed.append(spec)
            except (VoiceFlowError, OSError, AttributeError):
                failed.append(spec)  # AttributeError: not running on Windows
        if failed:
            log.warning("Hotkeys not registered: %s", ", ".join(failed))
            self._notify(f"Hotkeys unavailable (already in use?): {', '.join(failed)}")

    def nativeEvent(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            hotkey = windows.hotkey_from_message(int(message))
            if hotkey is not None:
                # Leave the native callback before doing any work.
                QTimer.singleShot(0, lambda: self._guarded(lambda: self._hot(hotkey)))
                return True, 0
        return super().nativeEvent(event_type, message)

    def _hot(self, hotkey: int) -> None:
        if hotkey == _CANCEL:
            self._session.cancel()
            self._overlay.status("Cancelled", 2000)
            return
        if QApplication.activeModalWidget() or self._anywhere.busy:
            return
        if hotkey in (_DICTATE, _EDIT) and self._session.state == "recording":
            self._session.stop()
            return
        if self._session.state != "idle":
            return
        target = windows.foreground_window()
        if hotkey == _DICTATE:
            if target.is_own:
                self._toggle_dictation()
            else:
                self._anywhere.dictate(target)
        elif hotkey == _EDIT:
            if target.is_own:
                self._toggle_command()
            else:
                self._anywhere.edit(target)
        elif target.is_own:
            self._undo()
        else:
            self._anywhere.undo(target)

    def _on_state(self, state: str) -> None:
        busy = state != "idle"
        # Lock the note so speech cannot land in text that changed meanwhile.
        self._editor.setReadOnly(busy)
        self._list.setEnabled(not busy)
        self._search.setEnabled(not busy)
        messages = {"recording": "Listening...", "processing": "Processing..."}
        message = messages.get(state)
        if message:
            self.statusBar().showMessage(message)
            self._overlay.status(f"{message}  (Esc cancels)")
        else:
            self.statusBar().clearMessage()
            self._overlay.hide()
        try:
            hwnd = int(self.winId())
            if busy:  # Escape is global only while there is something to cancel
                windows.register_hotkey(hwnd, _CANCEL, "escape")
            else:
                windows.unregister_hotkey(hwnd, _CANCEL)
        except (OSError, AttributeError):
            pass

    def _on_level(self, level: float) -> None:
        self._level.setValue(min(100, int(level * 100)))

    # Notes

    def _refresh_list(self) -> None:
        current = self._document.document_id if self._document else None
        self._list.blockSignals(True)
        self._list.clear()
        for document_id, title in self._storage.list_documents(self._search.text()):
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, document_id)
            self._list.addItem(item)
            if document_id == current:
                self._list.setCurrentItem(item)
        self._list.blockSignals(False)

    def _on_selected(self, item: QListWidgetItem | None, _previous=None) -> None:
        if item is not None:
            document_id = item.data(Qt.ItemDataRole.UserRole)
            self._guarded(lambda: self._open(document_id))

    def _open(self, document_id: str) -> None:
        if not self._flush():
            return
        document = self._storage.get(document_id)
        self._document = document
        self._loading = True
        self._editor.setPlainText(document.content)
        self._loading = False
        self._editor.setEnabled(True)
        self._editor.moveCursor(QTextCursor.MoveOperation.End)
        self.setWindowTitle(f"{document.title} - VoiceFlow")

    def _new_note(self) -> None:
        title, ok = QInputDialog.getText(self, "New note", "Title:")
        if ok and title.strip():
            self._create(title.strip())

    def _create(self, title: str) -> None:
        self._reopen(self._storage.create(title))

    def _reopen(self, document: Document) -> None:
        self._search.clear()
        self._refresh_list()
        self._open(document.document_id)
        self._refresh_list()

    def _on_text_changed(self) -> None:
        if not self._loading:
            self._autosave.start()

    def _flush(self) -> bool:
        """Save pending typing. False means the editor changed underneath us."""
        self._autosave.stop()
        document = self._document
        if document is None:
            return True
        text = self._editor.toPlainText()
        if text == document.content:
            return True
        previous = document.content
        document.content = text
        try:
            self._storage.save(document)
            return True
        except ConflictError:
            # Keep both versions: the file on disk and what was typed here.
            copy = self._storage.create(f"{document.title} (recovered copy)", text)
            self._document = None
            # Deferred: we may be inside a signal from the list being rebuilt.
            QTimer.singleShot(0, lambda: self._guarded(lambda: self._reopen(copy)))
            self._notify("The note changed on disk. Your text was saved as a copy.")
            return False
        except VoiceFlowError as error:
            document.content = previous  # still unsaved, so try again later
            self._notify(str(error))
            return False

    def _reload(self, cursor: int) -> None:
        """Show the saved document after a voice edit, keeping Ctrl+Z history."""
        self._document = self._storage.get(self._document.document_id)
        content = self._document.content
        self._loading = True
        editor_cursor = self._editor.textCursor()
        editor_cursor.select(QTextCursor.SelectionType.Document)
        editor_cursor.insertText(content)
        editor_cursor.setPosition(_to_qt(content, min(cursor, len(content))))
        self._editor.setTextCursor(editor_cursor)
        self._loading = False

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if (
            event.type() == QEvent.Type.ActivationChange
            and self.isActiveWindow()
            and self._document is not None
            and self._session.state == "idle"
            and self._editor.toPlainText() == self._document.content
        ):
            self._guarded(self._pick_up_external_changes)

    def _pick_up_external_changes(self) -> None:
        latest = self._storage.get(self._document.document_id)
        if latest.revision != self._document.revision:
            self._reload(self._snapshot().cursor)

    # Voice in the workspace

    def _snapshot(self) -> _Snapshot:
        text = self._editor.toPlainText()
        cursor = self._editor.textCursor()
        return _Snapshot(
            self._document.document_id,
            self._document.content,
            self._document.revision,
            _to_python(text, cursor.position()),
            (
                _to_python(text, cursor.selectionStart()),
                _to_python(text, cursor.selectionEnd()),
            ),
        )

    def _ready(self) -> bool:
        if self._session.state != "idle":
            return False
        if self._document is None:
            self._create("Untitled")
        return self._flush()

    def _toggle_dictation(self) -> None:
        if self._session.state == "recording":
            self._session.stop()
        elif self._ready():
            snapshot = self._snapshot()
            self._session.start(lambda t: self._dictated(t, snapshot))

    def _toggle_command(self) -> None:
        if self._session.state == "recording":
            self._session.stop()
        elif self._ready():
            snapshot = self._snapshot()
            self._session.start(lambda t: self._command_heard(t, snapshot))

    def _typed_command(self) -> None:
        if not self._ready():
            return
        snapshot = self._snapshot()
        text, ok = QInputDialog.getText(self, "Command", "Instruction:")
        if ok and text.strip():
            self._run_command(text.strip(), snapshot)

    def _dictated(self, transcript: Transcript, snapshot: _Snapshot) -> None:
        self._storage.add_transcript(self._session_id, transcript)
        self._heard.setText(f"Heard: {transcript.raw_text}")
        self._session.process(
            lambda: self._dictation.clean(transcript.raw_text),
            lambda cleanup: self._insert(transcript, cleanup, snapshot),
        )

    def _insert(
        self, transcript: Transcript, cleanup: Cleanup, snapshot: _Snapshot
    ) -> None:
        self._storage.set_cleaned(transcript.transcript_id, cleanup.text)
        self._session.finish()
        self._heard.setText(f"Heard: {transcript.raw_text}\nCleaned: {cleanup.text}")
        if cleanup.warning:
            self._notify(cleanup.warning)
        text = cleanup.text
        if text and cleanup.needs_review:
            text = review_cleanup(self, transcript.raw_text, text)
        if not text:
            return
        document = self._storage.get(snapshot.document_id)
        start, end = snapshot.selection
        if document.content != snapshot.content:
            start = end = len(document.content)  # changed outside: append instead
        piece = join_for_insert(document.content[:start], document.content[end:], text)
        operation = EditingOperation(
            operation_id=transcript.transcript_id,
            operation_type=OperationType.INSERT
            if start == end
            else OperationType.REPLACE,
            target_text=document.content[start:end],
            replacement_text=piece,
            start_offset=start,
            end_offset=end,
            requires_confirmation=False,
            document_id=document.document_id,
            target_revision=document.revision,
        )
        self._editing.execute(operation)
        self._reload(start + len(piece))

    def _command_heard(self, transcript: Transcript, snapshot: _Snapshot) -> None:
        self._storage.add_transcript(self._session_id, transcript)
        self._heard.setText(f"Command: {transcript.raw_text}")
        self._run_command(transcript.raw_text, snapshot)

    def _run_command(self, instruction: str, snapshot: _Snapshot) -> None:
        self._session.process(
            lambda: self._commands.handle(
                instruction,
                snapshot.content,
                snapshot.cursor,
                snapshot.selection,
                snapshot.document_id,
                snapshot.revision,
            ),
            lambda outcome: self._apply(outcome, snapshot),
        )

    def _apply(self, outcome: Outcome, snapshot: _Snapshot) -> None:
        self._session.finish()
        if outcome.history is Intent.UNDO:
            self._undo()
        elif outcome.history is Intent.REDO:
            self._redo()
        elif outcome.answer is not None:
            show_text(self, "Answer", outcome.answer)
        elif outcome.operation is not None:
            operation = outcome.operation
            if operation.requires_confirmation:
                if operation.operation_type is OperationType.MOVE:
                    before = snapshot.content
                    after = apply_operation(before, operation)
                else:
                    before = operation.target_text or ""
                    after = operation.replacement_text or ""
                if not confirm_change(self, before, after):
                    return
            self._editing.execute(operation)
            self._reload(operation.start_offset or 0)

    def _undo(self) -> None:
        self._history_step(self._editing.undo, "undo")

    def _redo(self) -> None:
        self._history_step(self._editing.redo, "redo")

    def _history_step(self, step: Callable[[str], bool], name: str) -> None:
        if not self._ready():
            return
        cursor = self._snapshot().cursor
        if step(self._document.document_id):
            self._reload(cursor)
        else:
            self._notify(f"Nothing to {name}.")

    # Dialogs and shutdown

    def _history(self) -> None:
        if self._document is not None:
            show_history(self, self._storage.history(self._document.document_id))

    def _transcripts(self) -> None:
        entries = self._storage.recent_transcripts()
        text = "\n\n".join(
            f"{created[:19].replace('T', ' ')} UTC\nHeard: {raw}"
            + (f"\nCleaned: {cleaned}" if cleaned else "")
            for created, raw, cleaned in entries
        )
        show_text(self, "Recent transcripts", text or "Nothing recorded yet.")

    def _settings(self) -> None:
        SettingsDialog(self._config, self).exec()

    def closeEvent(self, event) -> None:
        self._guarded(self._flush)
        if self._tray is None:
            event.accept()
            self.quit()
            return
        event.ignore()
        self.hide()
        self._tray.showMessage("VoiceFlow", "Still running. Hotkeys stay active.")

    def quit(self) -> None:
        self._guarded(self._flush)
        if self._document is not None and (
            self._editor.toPlainText() != self._document.content
        ):
            answer = QMessageBox.question(
                self, "VoiceFlow", "Your last changes could not be saved. Quit anyway?"
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._session.close()
        for hotkey_id in (_DICTATE, _EDIT, _UNDO, _CANCEL):
            try:
                windows.unregister_hotkey(int(self.winId()), hotkey_id)
            except (OSError, AttributeError):
                break
        try:
            self._storage.end_session(self._session_id)
        except VoiceFlowError as error:
            log.warning("Could not end session: %s", type(error).__name__)
        QApplication.quit()
