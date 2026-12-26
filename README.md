# VoiceFlow

VoiceFlow is a local-first voice writing assistant intended to turn speech into
text and support controlled, conversational document editing. This repository
contains the initial Python project scaffold; audio capture, transcription,
desktop UI, persistence, and editing workflows are not implemented yet.

## Requirements

- Python 3.12 or newer
- Windows for the current development setup script

## Setup

From the repository root, run:

```powershell
./scripts/setup_dev.ps1
```

Then run the tests and linter:

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check .
```

The command-line entry point currently reports the scaffold status:

```powershell
.venv\Scripts\python.exe -m voiceflow --version
```

## Project Layout

- `src/voiceflow/core/`: configuration, events, exceptions, and provider contracts
- `src/voiceflow/domain/`: core domain models
- `src/voiceflow/application/`: workflow orchestration
- `src/voiceflow/infrastructure/`: provider and platform adapters
- `src/voiceflow/ui/`: user interface
- `tests/`: unit and integration tests
- `voice-flow-vault/`: project specifications and architecture documentation

See [`docs/README.md`](docs/README.md) for the layer boundaries and privacy
guidance. The project vault is kept separate from the Python source tree.