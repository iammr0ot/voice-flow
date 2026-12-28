"""Microphone capture. Audio stays in memory and is never written to disk."""

import logging
import time

from voiceflow.core.exceptions import AudioError

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
_MIN_SECONDS = 0.3
_SILENCE_PEAK = 0.003  # raise if a noisy microphone gets past the empty check
_STALL_SECONDS = 2.0


def _sounddevice():
    try:
        import sounddevice
    except (ImportError, OSError) as error:
        raise AudioError(f"Audio support is not installed: {error}") from error
    return sounddevice


def list_input_devices() -> list[str]:
    sd = _sounddevice()
    default_api = sd.default.hostapi
    return [
        device["name"]
        for device in sd.query_devices()
        if device["max_input_channels"] > 0 and device["hostapi"] == default_api
    ]


def _device_index(name: str) -> int | None:
    if not name:
        return None
    sd = _sounddevice()
    for index, device in enumerate(sd.query_devices()):
        if (
            device["name"] == name
            and device["max_input_channels"] > 0
            and device["hostapi"] == sd.default.hostapi
        ):
            return index
    raise AudioError(f'Microphone "{name}" is not connected.')


class Recorder:
    def __init__(self, device: str = "", max_seconds: int = 120) -> None:
        self._device = device
        self._max_seconds = max_seconds
        self._stream = None
        self._chunks: list = []
        self._frames = 0
        self._rate = SAMPLE_RATE
        self._last_audio = 0.0
        self.level = 0.0  # peak of the latest block, 0 to 1

    @property
    def recording(self) -> bool:
        return self._stream is not None

    @property
    def over_limit(self) -> bool:
        return self._frames >= self._max_seconds * self._rate

    @property
    def disconnected(self) -> bool:
        return self._stream is not None and (
            not self._stream.active
            or time.monotonic() - self._last_audio > _STALL_SECONDS
        )

    def start(self) -> None:
        if self._stream is not None:
            raise AudioError("Already recording.")
        sd = _sounddevice()
        self._chunks, self._frames, self.level = [], 0, 0.0

        def on_audio(data, frames, _time, status) -> None:
            if status:
                log.debug("Audio status: %s", status)
            self._last_audio = time.monotonic()
            if not self.over_limit:
                self._chunks.append(data[:, 0].copy())
                self._frames += frames
                self.level = float(abs(data).max())

        try:
            device = _device_index(self._device)
            try:
                self._rate = SAMPLE_RATE
                sd.check_input_settings(
                    device=device, channels=1, samplerate=SAMPLE_RATE, dtype="float32"
                )
            except (sd.PortAudioError, ValueError):
                info = sd.query_devices(device, "input")
                self._rate = int(info["default_samplerate"])
            self._last_audio = time.monotonic()
            self._stream = sd.InputStream(
                device=device,
                channels=1,
                samplerate=self._rate,
                dtype="float32",
                callback=on_audio,
            )
            self._stream.start()
        except (sd.PortAudioError, ValueError) as error:
            self.cancel()
            raise AudioError(f"Cannot use the microphone: {error}") from error

    def cancel(self) -> None:
        stream, self._stream = self._stream, None
        self.level = 0.0
        if stream is not None:
            try:
                stream.abort()
                stream.close()
            except Exception as error:  # device may already be gone
                log.warning("Closing the stream failed: %s", type(error).__name__)

    def stop(self) -> bytes:
        if self._stream is None:
            raise AudioError("Not recording.")
        failed = self.disconnected
        stream, self._stream = self._stream, None
        self.level = 0.0
        try:
            stream.stop()
            stream.close()
        except Exception as error:
            raise AudioError(f"Recording failed: {error}") from error
        chunks, self._chunks = self._chunks, []
        if failed:
            raise AudioError("The microphone disconnected. Please record again.")

        import numpy as np

        samples = np.concatenate(chunks) if chunks else np.zeros(0, dtype="float32")
        if (
            len(samples) < _MIN_SECONDS * self._rate
            or float(np.abs(samples).max()) < _SILENCE_PEAK
        ):
            raise AudioError("The recording was empty. Check the microphone.")
        if self._rate != SAMPLE_RATE:
            # ponytail: linear resampling with no anti-alias filter, only used when
            # the device refuses 16 kHz. Use soxr or scipy if accuracy suffers.
            target = np.arange(0, len(samples), self._rate / SAMPLE_RATE)
            samples = np.interp(target, np.arange(len(samples)), samples)
        return samples.astype("float32").tobytes()
