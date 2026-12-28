"""Record, then process on one background thread.

The single worker thread means speech and language models never run at the same
time (ADR-004), and the UI never blocks on them.
"""

import logging
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from voiceflow.core.exceptions import VoiceFlowError
from voiceflow.core.interfaces import SpeechProvider
from voiceflow.infrastructure.audio import Recorder

log = logging.getLogger(__name__)


class VoiceSession(QObject):
    state_changed = Signal(str)  # "idle", "recording", or "processing"
    level_changed = Signal(float)
    failed = Signal(str)
    _completed = Signal(int, object, object)

    def __init__(
        self, recorder: Recorder, speech: SpeechProvider, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._recorder = recorder
        self._speech = speech
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="voiceflow")
        self._generation = 0
        self._on_transcript: Callable[[Any], None] | None = None
        self.state = "idle"
        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._tick)
        self._completed.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    def _set_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.state_changed.emit(state)

    def warm_up(self, load: Callable[[], object]) -> None:
        def run() -> None:
            try:
                load()
            except Exception as error:  # reported properly on first use
                log.warning("Model warm-up failed: %s", error)

        self._pool.submit(run)

    def start(self, on_transcript: Callable[[Any], None]) -> None:
        if self.state != "idle":
            return
        try:
            self._recorder.start()
        except VoiceFlowError as error:
            self.fail(str(error))
            return
        self._on_transcript = on_transcript
        self._set_state("recording")
        self._timer.start()

    def stop(self) -> None:
        if self.state != "recording":
            return
        self._timer.stop()
        try:
            audio = self._recorder.stop()
        except VoiceFlowError as error:
            self.fail(str(error))
            return
        self.process(lambda: self._speech.transcribe(audio), self._on_transcript)

    def process(
        self, work: Callable[[], Any], on_done: Callable[[Any], None]
    ) -> None:
        """Run work in the background. on_done runs on the UI thread."""
        self._set_state("processing")
        generation = self._generation

        def completed(future: Future) -> None:
            self._completed.emit(generation, on_done, future)

        self._pool.submit(work).add_done_callback(completed)

    def _deliver(self, generation: int, on_done, future: Future) -> None:
        if generation != self._generation:
            return  # cancelled
        try:
            on_done(future.result())
        except VoiceFlowError as error:
            self.fail(str(error))
        except Exception as error:
            log.error("Processing failed", exc_info=True)
            self.fail(f"Unexpected error: {type(error).__name__}. See the log.")

    def _tick(self) -> None:
        self.level_changed.emit(self._recorder.level)
        if self._recorder.over_limit or self._recorder.disconnected:
            self.stop()

    def finish(self) -> None:
        self._timer.stop()
        self.level_changed.emit(0.0)
        self._set_state("idle")

    def fail(self, message: str) -> None:
        self.finish()
        self.failed.emit(message)

    def cancel(self) -> None:
        self._generation += 1
        self._recorder.cancel()
        self.finish()

    def close(self) -> None:
        self.cancel()
        self._pool.shutdown(wait=False, cancel_futures=True)
