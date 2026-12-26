# Developer Documentation

VoiceFlow is organized into four layers:

- `ui` presents the workspace and system-wide controls.
- `application` coordinates user-facing workflows.
- `domain` contains models and rules without UI or provider dependencies.
- `infrastructure` adapts audio, AI, storage, and Windows APIs to core interfaces.

Provider contracts live in `src/voiceflow/core/interfaces.py`. Keep local
processing as the default and require explicit configuration before adding any
network-backed provider. Never log raw audio or private document content.

Run `python -m pytest` for tests and `ruff check .` for linting after setting up
the development environment with `scripts/setup_dev.ps1`.
