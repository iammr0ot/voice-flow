# Developer Documentation

VoiceFlow is organized into four layers:

- `ui` presents the workspace and system-wide controls.
- `application` coordinates user-facing workflows.
- `domain` contains models and rules without UI or provider dependencies.
- `infrastructure` adapts audio, AI, storage, and Windows APIs to core interfaces.

Provider contracts live in `src/voiceflow/core/interfaces.py`. Keep local
processing as the default and require explicit configuration before adding any
network-backed provider. Never log raw audio or private document content.

## How editing stays safe

1. Common commands are parsed by rules (`domain/commands.py`). Anything else goes
   to the model, whose JSON is validated.
2. The model never chooses character offsets. `domain/editing.py` resolves the
   target and refuses ambiguous requests.
3. An operation applies only if the document revision and target text still match.
4. Saves are atomic, keep a backup, and never overwrite an external change.

## Differences from the vault specifications

| Specification | Implementation | Reason |
| --- | --- | --- |
| pywin32 | `ctypes` | No dependency for a few Win32 calls |
| `classify_intent`, `generate_operation` | `parse_command`, `transform` | The model describes intent, code resolves the target |
| UI Automation strategy | Not implemented, clipboard only | Add when an application fails with the clipboard |
| Settings in SQLite | `settings.json` | Readable and editable by hand |
| scipy, soundfile | Not used | Audio stays in memory at 16 kHz |
| Model scheduler | One worker thread | Gives the same one-at-a-time guarantee (ADR-004) |

Not built yet: Windows installer and packaging, performance benchmarks, voice
activity auto-stop, streaming transcription.

## Manual test checklist

Run `voiceflow --check` first, then `pytest -q` and `ruff check .`.

- Dictate a paragraph into a note. Restart and confirm it is still there.
- "Delete the last sentence", confirm, then undo and redo.
- Unplug the microphone while recording. An error appears and nothing is inserted.
- Stop Ollama and dictate. The text is inserted without AI cleanup.
- Dictate into Notepad, Word, a browser and VS Code.
- Switch windows while processing. Nothing is pasted into the wrong window.
- Copy an image, dictate into Notepad, then confirm the image is still on the
  clipboard.
- Select text in Notepad, say "rewrite this professionally", review the preview.
- Try an application running as administrator. It is refused.
- Press Escape while recording and while processing.
