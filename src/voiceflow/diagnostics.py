"""`voiceflow --check`: report whether this computer is ready."""

import platform
import sys

from voiceflow.core.config import AppConfig
from voiceflow.core.exceptions import VoiceFlowError
from voiceflow.infrastructure.audio import list_input_devices
from voiceflow.infrastructure.ollama import OllamaProvider
from voiceflow.infrastructure.speech import add_cuda_dll_dirs
from voiceflow.infrastructure.windows import parse_hotkey


def check(config: AppConfig) -> int:
    failures = 0

    def report(name: str, ok: bool, detail: str) -> None:
        nonlocal failures
        failures += not ok
        print(f"[{'ok' if ok else 'FAIL'}] {name}: {detail}")

    report("Windows", sys.platform == "win32", platform.platform())
    report("Python", sys.version_info >= (3, 12), platform.python_version())

    try:
        devices = list_input_devices()
        report("Microphone", bool(devices), ", ".join(devices) or "none found")
    except VoiceFlowError as error:
        report("Microphone", False, str(error))

    try:
        add_cuda_dll_dirs()
        import ctranslate2
        from faster_whisper import download_model

        gpus = ctranslate2.get_cuda_device_count()
        report(
            "GPU",
            gpus > 0 or config.whisper_device == "cpu",
            f"{gpus} CUDA device(s), configured: {config.whisper_device}",
        )
        for name in (config.whisper_model, config.whisper_fallback_model):
            try:
                download_model(name, local_files_only=True)
                report("Speech model", True, name)
            except Exception:
                report(
                    "Speech model",
                    False,
                    f"{name} missing, run voiceflow --download-models",
                )
    except (ImportError, OSError) as error:
        report("faster-whisper", False, str(error))

    try:
        llm = OllamaProvider(
            config.ollama_url, config.llm_model, local_only=config.local_only
        )
        models = llm.installed_models()
        wanted = {config.llm_model, f"{config.llm_model}:latest"}
        report(
            "Language model",
            bool(wanted & set(models)),
            f"{config.llm_model} (installed: {', '.join(models) or 'none'})",
        )
    except VoiceFlowError as error:
        report("Ollama", False, str(error))

    for spec in (config.hotkey_dictate, config.hotkey_edit, config.hotkey_undo):
        try:
            parse_hotkey(spec)
            report("Hotkey", True, spec)
        except VoiceFlowError as error:
            report("Hotkey", False, str(error))

    print(f"Data folder: {config.data_dir}")
    return 1 if failures else 0
