# VoiceFlow

VoiceFlow is a local-first voice writing assistant for Windows. It turns speech
into clean text and edits documents by voice, in its own notes workspace or in
other applications.

## Requirements

- Windows 10 or 11, Python 3.12 or newer, a microphone
- [Ollama](https://ollama.com) running locally
- Optional: an NVIDIA GPU (speech recognition falls back to the CPU without one)

## Setup

From the repository root:

```powershell
./scripts/setup_dev.ps1
.venv\Scripts\python.exe -m pip install -e ".[gpu]"   # NVIDIA GPU only
.venv\Scripts\python.exe -m voiceflow --download-models
ollama pull qwen2.5:3b
.venv\Scripts\python.exe -m voiceflow --check
.venv\Scripts\python.exe -m voiceflow
```

The model downloads need the internet once. After that VoiceFlow works offline.

## Using it

| Hotkey | Action |
| --- | --- |
| Ctrl+Alt+Space | Start or stop dictation |
| Ctrl+Alt+E | Start or stop an edit command (select text first in other apps) |
| Ctrl+Alt+Z | Undo the last VoiceFlow edit |
| Escape | Cancel while recording or processing |

With the VoiceFlow window focused, the hotkeys act on the open note. Anywhere
else they act on the focused application. Closing the window keeps VoiceFlow in
the system tray.

Example commands: "delete the last paragraph", "replace Monday with Friday",
"add a heading called Project Requirements", "move this section below the
introduction", "rewrite this paragraph professionally", "make this a bullet
list", "summarize", "undo". `Ctrl+K` accepts a typed command.

Notes, the database, settings and logs are in `%USERPROFILE%\.voiceflow`.
Change the location with `VOICEFLOW_DATA_DIR`. Audio is never written to disk.
Transcripts are stored locally so nothing you said is lost.

## Limits

- Other applications are edited through the clipboard. Terminals cannot be
  edited (dictation into them is flattened to one line), and applications running
  as administrator are refused.
- Some editors copy the whole line when nothing is selected. Check the preview
  before applying a change.
- Undo in other applications sends their own Ctrl+Z.

## Development

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check .
```

## Project Layout

- `src/voiceflow/core/`: configuration, events, exceptions, and provider contracts
- `src/voiceflow/domain/`: models, command parsing and editing rules
- `src/voiceflow/application/`: dictation, command and history workflows
- `src/voiceflow/infrastructure/`: audio, speech, Ollama, storage and Windows adapters
- `src/voiceflow/ui/`: PySide6 desktop application
- `tests/`: unit and integration tests
- `voice-flow-vault/`: project specifications and architecture documentation

See [`docs/README.md`](docs/README.md) for design decisions and the manual test
checklist.
