from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from voiceflow.core.config import AppConfig
from voiceflow.core.exceptions import VoiceFlowError
from voiceflow.domain.models import HistoryEntry
from voiceflow.infrastructure.audio import list_input_devices
from voiceflow.infrastructure.ollama import OllamaProvider
from voiceflow.infrastructure.windows import parse_hotkey


def _on_top(dialog: QDialog) -> None:
    dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)


def _viewer(text: str) -> QPlainTextEdit:
    box = QPlainTextEdit(text)
    box.setReadOnly(True)
    box.setTabChangesFocus(True)
    return box


def _compare(
    parent: QWidget | None,
    title: str,
    left: tuple[str, str],
    right: tuple[str, str],
    buttons: list[str],
) -> str | None:
    """Show two texts side by side and return the label of the clicked button."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.resize(720, 360)
    _on_top(dialog)
    columns = QHBoxLayout()
    for heading, text in (left, right):
        column = QVBoxLayout()
        label = QLabel(heading)
        box = _viewer(text)
        label.setBuddy(box)
        column.addWidget(label)
        column.addWidget(box)
        columns.addLayout(column)

    chosen: list[str] = []
    row = QDialogButtonBox()
    for name in buttons:
        button = row.addButton(name, QDialogButtonBox.ButtonRole.ActionRole)
        button.setAutoDefault(False)

        def pick(_checked=False, name=name) -> None:
            chosen.append(name)
            dialog.accept()

        button.clicked.connect(pick)
    cancel = row.addButton(QDialogButtonBox.StandardButton.Cancel)
    cancel.setDefault(True)  # Enter must never apply a change by accident
    cancel.clicked.connect(dialog.reject)

    layout = QVBoxLayout(dialog)
    layout.addLayout(columns)
    layout.addWidget(row)
    dialog.exec()
    return chosen[0] if chosen else None


def confirm_change(parent: QWidget | None, before: str, after: str) -> bool:
    return (
        _compare(
            parent,
            "Confirm change",
            ("Current text", before),
            ("After the change", after),
            ["Apply"],
        )
        == "Apply"
    )


def review_cleanup(parent: QWidget | None, original: str, cleaned: str) -> str | None:
    """The chosen text, or None to discard."""
    choice = _compare(
        parent,
        "The cleanup changed a lot. Which version?",
        ("What you said", original),
        ("Cleaned", cleaned),
        ["Use original", "Use cleaned"],
    )
    return {"Use original": original, "Use cleaned": cleaned}.get(choice)


def show_text(parent: QWidget | None, title: str, text: str) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.resize(560, 400)
    _on_top(dialog)
    close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    close.rejected.connect(dialog.reject)
    layout = QVBoxLayout(dialog)
    layout.addWidget(_viewer(text))
    layout.addWidget(close)
    dialog.exec()


def show_history(parent: QWidget, entries: list[HistoryEntry]) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("Voice edit history")
    dialog.resize(800, 450)
    listing = QListWidget()
    for entry in entries:
        state = " (undone)" if entry.undone else ""
        when = entry.created_at[:19].replace("T", " ")
        listing.addItem(f"{when} UTC  {entry.operation_type}{state}")
    before, after = _viewer(""), _viewer("")

    def show(row: int) -> None:
        if 0 <= row < len(entries):
            before.setPlainText(entries[row].before)
            after.setPlainText(entries[row].after)

    listing.currentRowChanged.connect(show)
    listing.setCurrentRow(0)
    texts = QHBoxLayout()
    texts.addWidget(before)
    texts.addWidget(after)
    close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    close.rejected.connect(dialog.reject)
    layout = QVBoxLayout(dialog)
    layout.addWidget(listing)
    layout.addWidget(QLabel("Before (left) and after (right). Copy to recover text."))
    layout.addLayout(texts)
    layout.addWidget(close)
    dialog.exec()


class SettingsDialog(QDialog):
    _TEXT_FIELDS = (
        ("default_language", "Language code"),
        ("whisper_model", "Speech model"),
        ("whisper_fallback_model", "CPU fallback model"),
        ("ollama_url", "Ollama URL"),
        ("llm_model", "Language model"),
        ("hotkey_dictate", "Dictation hotkey"),
        ("hotkey_edit", "Edit hotkey"),
        ("hotkey_undo", "Undo hotkey"),
    )

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self._config = config
        form = QFormLayout(self)

        self._fields = {}
        for name, label in self._TEXT_FIELDS:
            self._fields[name] = QLineEdit(getattr(config, name))
            form.addRow(label, self._fields[name])

        self._device = QComboBox()
        self._device.addItems(["cuda", "cpu", "auto"])
        self._device.setCurrentText(config.whisper_device)
        form.addRow("Speech device", self._device)
        self._compute = QComboBox()
        self._compute.addItems(["float16", "int8_float16", "int8", "float32"])
        self._compute.setCurrentText(config.whisper_compute_type)
        form.addRow("Compute type", self._compute)

        self._microphone = QComboBox()
        self._microphone.addItem("System default", "")
        try:
            for name in list_input_devices():
                self._microphone.addItem(name, name)
        except VoiceFlowError:
            pass  # recording will report the problem
        self._microphone.setCurrentIndex(
            max(0, self._microphone.findData(config.microphone))
        )
        form.addRow("Microphone", self._microphone)

        self._seconds = QSpinBox()
        self._seconds.setRange(5, 600)
        self._seconds.setValue(config.max_record_seconds)
        form.addRow("Maximum recording (seconds)", self._seconds)
        self._cleanup = QCheckBox("Clean up dictation with the language model")
        self._cleanup.setChecked(config.llm_cleanup)
        form.addRow(self._cleanup)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _save(self) -> None:
        values = {name: field.text().strip() for name, field in self._fields.items()}
        try:
            config = replace(
                self._config,
                whisper_device=self._device.currentText(),
                whisper_compute_type=self._compute.currentText(),
                microphone=self._microphone.currentData(),
                max_record_seconds=self._seconds.value(),
                llm_cleanup=self._cleanup.isChecked(),
                **values,
            )
            OllamaProvider(
                config.ollama_url, config.llm_model, local_only=config.local_only
            )
            for name in ("hotkey_dictate", "hotkey_edit", "hotkey_undo"):
                parse_hotkey(getattr(config, name))
            config.save_settings()
        except (VoiceFlowError, OSError) as error:
            QMessageBox.warning(self, "Settings", str(error))
            return
        QMessageBox.information(self, "Settings", "Restart VoiceFlow to apply.")
        self.accept()
