"""faster-whisper speech recognition with CPU fallback."""

import importlib.util
import logging
import math
import os
import time
from pathlib import Path
from uuid import uuid4

from voiceflow.core.exceptions import ProviderError
from voiceflow.domain.models import Transcript

log = logging.getLogger(__name__)


def add_cuda_dll_dirs() -> None:
    """Make CUDA DLLs from the optional nvidia-* pip packages loadable."""
    if os.name != "nt":
        return
    for package in ("nvidia.cublas", "nvidia.cudnn"):
        try:
            spec = importlib.util.find_spec(package)
        except ModuleNotFoundError:
            continue
        for location in (spec.submodule_search_locations or []) if spec else []:
            directory = Path(location) / "bin"
            if directory.is_dir():
                os.add_dll_directory(str(directory))
                os.environ["PATH"] = f"{directory}{os.pathsep}{os.environ['PATH']}"


class FasterWhisperProvider:
    def __init__(
        self,
        model: str,
        fallback_model: str,
        device: str,
        compute_type: str,
        language: str,
        local_only: bool = True,
    ) -> None:
        self._name = model
        self._fallback = fallback_model
        self._device = device
        if device == "cpu" and "float16" in compute_type:
            compute_type = "int8"  # CPUs cannot run float16 models
        self._compute_type = compute_type
        self._language = language
        self._local_only = local_only
        self._model = None

    def preload(self) -> None:
        """Load the model early. Call from the same thread as transcribe."""
        self._load()

    def _load(self):
        if self._model is None:
            add_cuda_dll_dirs()
            from faster_whisper import WhisperModel

            started = time.monotonic()
            self._model = WhisperModel(
                self._name,
                device=self._device,
                compute_type=self._compute_type,
                local_files_only=self._local_only,
            )
            log.info(
                "Loaded %s on %s in %.1fs",
                self._name,
                self._device,
                time.monotonic() - started,
            )
        return self._model

    def _run(self, samples) -> tuple[str, float | None]:
        segments, _ = self._load().transcribe(
            samples, language=self._language, beam_size=5, vad_filter=True
        )
        segments = list(segments)  # lazy: GPU errors surface here
        text = " ".join(segment.text.strip() for segment in segments).strip()
        if not segments:
            return text, None
        mean = sum(segment.avg_logprob for segment in segments) / len(segments)
        return text, max(0.0, min(1.0, math.exp(mean)))

    def transcribe(self, audio: bytes) -> Transcript:
        import numpy as np

        samples = np.frombuffer(audio, dtype="float32")
        started = time.monotonic()
        try:
            text, confidence = self._run(samples)
        except Exception as error:  # ctranslate2 raises bare RuntimeError and others
            log.error("Transcription failed on %s: %s", self._device, error)
            if self._device == "cpu":
                raise ProviderError(
                    f"Speech recognition failed: {error}. "
                    "Run 'voiceflow --download-models' if the model is missing."
                ) from error
            log.warning("Falling back to %s on CPU", self._fallback)
            self._model = None
            self._name, self._device = self._fallback, "cpu"
            self._compute_type = "int8"
            try:
                text, confidence = self._run(samples)
            except Exception as fallback_error:
                raise ProviderError(
                    f"Speech recognition failed: {fallback_error}. "
                    "Run 'voiceflow --download-models' if the model is missing."
                ) from fallback_error
        log.info(
            "Transcribed %.1fs of audio in %.1fs",
            len(samples) / 16_000,
            time.monotonic() - started,
        )
        if not text:
            raise ProviderError("No speech was detected.")
        return Transcript(
            transcript_id=str(uuid4()),
            raw_text=text,
            language=self._language,
            confidence=confidence,
        )


def download_models(names: list[str]) -> None:
    from faster_whisper import download_model

    for name in names:
        print(f"Downloading speech model {name} ...")
        download_model(name)
