"""Composition root: build the providers and start the desktop application."""

import logging

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox

from voiceflow.application.commands import CommandService
from voiceflow.application.dictation import DictationService
from voiceflow.core.config import AppConfig
from voiceflow.core.exceptions import VoiceFlowError
from voiceflow.infrastructure.audio import Recorder
from voiceflow.infrastructure.logs import setup_logging
from voiceflow.infrastructure.ollama import OllamaProvider
from voiceflow.infrastructure.speech import FasterWhisperProvider
from voiceflow.infrastructure.storage import Storage
from voiceflow.ui.main_window import MainWindow
from voiceflow.ui.voice import VoiceSession

log = logging.getLogger(__name__)


def build_speech(config: AppConfig) -> FasterWhisperProvider:
    return FasterWhisperProvider(
        config.whisper_model,
        config.whisper_fallback_model,
        config.whisper_device,
        config.whisper_compute_type,
        config.default_language,
        config.local_only,
    )


def build_llm(config: AppConfig) -> OllamaProvider:
    return OllamaProvider(
        config.ollama_url,
        config.llm_model,
        config.llm_timeout,
        config.llm_num_ctx,
        config.llm_keep_alive,
        config.local_only,
    )


def run() -> int:
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("VoiceFlow")
    app.setQuitOnLastWindowClosed(False)  # lives in the tray
    try:
        config = AppConfig.load()
        config.data_dir.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(config.data_dir / "voiceflow.lock"))
        lock.setStaleLockTime(0)  # only a dead process makes the lock stale
        if not lock.tryLock(100):
            QMessageBox.information(None, "VoiceFlow", "VoiceFlow is already running.")
            return 1
        setup_logging(config.data_dir, config.log_level)

        storage = Storage(config.data_dir)
        llm = build_llm(config)
        speech = build_speech(config)
        session = VoiceSession(
            Recorder(config.microphone, config.max_record_seconds), speech
        )
        window = MainWindow(
            config,
            storage,
            storage.start_session("desktop"),
            session,
            DictationService(llm if config.llm_cleanup else None),
            CommandService(llm),
        )
    except (VoiceFlowError, OSError) as error:
        log.error("Startup failed: %s", error)
        QMessageBox.critical(None, "VoiceFlow could not start", str(error))
        return 2

    window.show()
    session.warm_up(speech.preload)
    try:
        return app.exec()
    finally:
        storage.close()
        lock.unlock()
