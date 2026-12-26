# VoiceFlow Agent Instructions

VoiceFlow is a local-first voice writing assistant. Preserve the user's meaning
and documents, keep raw audio and private document content out of logs, and do
not add secrets or model weights to source control.

## Architecture

- Keep `domain` independent of UI, model providers, and operating-system APIs.
- Put workflow orchestration in `application` and external adapters in
  `infrastructure`.
- Add integrations behind typed contracts in `core/interfaces.py`.
- Local processing is the default; cloud services require explicit opt-in.
- Do not silently overwrite documents. Validate structured editing operations.

## Development

- Target Python 3.12+.
- Add focused pytest coverage for behavior changes.
- Run `ruff check .` and `pytest -q` before proposing a change as complete.
- Read relevant specifications in `voice-flow-vault/` before changing behavior.
