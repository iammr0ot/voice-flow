
---
type: agent-contract
version: 1.0
status: proposed
---

# VoiceFlow Implementation Contract

## Source of Truth

The approved technical blueprint and architecture decision records
are the source of truth.

Read AGENTS.md before modifying source code.

## Development Principles

- Use Python.
- Follow the defined package structure.
- Maintain domain/infrastructure separation.
- Use dependency injection.
- Implement provider interfaces.
- Use type annotations.
- Write automated tests.
- Keep UI operations asynchronous.

## Implementation Sequence

### Phase 1: Foundation

- Initialize repository.
- Configure Python.
- Create package structure.
- Configure testing and linting.
- Implement configuration and logging.

### Phase 2: Audio

- Microphone discovery.
- Recording service.
- Audio buffering.
- Recording lifecycle.
- Audio tests.

### Phase 3: Speech Recognition

- faster-whisper provider.
- Model management.
- Transcription pipeline.
- GPU benchmarking.

### Phase 4: Language Processing

- Ollama provider.
- Grammar cleanup.
- Intent detection.
- Structured operations.
- Validation.

### Phase 5: Workspace

- PySide6 main window.
- Notes editor.
- Markdown storage.
- SQLite.
- History and undo/redo.

### Phase 6: Anywhere Mode

- Global hotkeys.
- Foreground application detection.
- Clipboard adapter.
- UI Automation adapter.
- External text insertion.
- External selected-text replacement.

### Phase 7: Release

- Automated tests.
- Performance benchmarks.
- Packaging.
- Installer.
- GitHub release.

## Mandatory Rules

1. Never implement all modules in one large change.
2. Never silently modify architectural decisions.
3. Never delete user documents automatically.
4. Never claim tests passed without running them.
5. Never commit credentials or model binaries.
6. Never send user recordings to cloud services without consent.
7. Every new feature requires tests.
8. Every architecture change requires documentation.
9. Every destructive external edit requires safe validation.
10. Keep the application functional throughout development.
