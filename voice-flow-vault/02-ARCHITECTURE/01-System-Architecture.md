
---
type: architecture
version: 1.0
status: proposed
project: VoiceFlow
---

# VoiceFlow System Architecture

## 1. Architecture Philosophy

VoiceFlow follows a modular, local-first architecture.

The system must support two equally important experiences:

1. Dedicated desktop writing workspace.
2. System-wide voice dictation and editing.

Both experiences use the same application core.

## 2. Architectural Layers

### Layer 1: Presentation

Responsibilities:
- Main desktop window
- Notes editor
- Floating recording widget
- Settings interface
- Transcription preview
- Editing confirmation dialogs

Technology: PySide6.

### Layer 2: Application Services

Responsibilities:
- Recording orchestration
- Transcription orchestration
- AI cleanup orchestration
- Command execution
- Document operations
- Session management

### Layer 3: Domain Core

Responsibilities:
- Document models
- Transcript models
- Editing operations
- Command definitions
- Validation
- Undo/redo
- Application events

This layer must not depend on PySide6, Ollama or Windows APIs.

### Layer 4: Infrastructure

Responsibilities:
- Microphone capture
- Speech recognition
- LLM communication
- SQLite persistence
- Markdown storage
- Windows integration
- Logging

## 3. Main Processing Pipeline

Audio Input
    ↓
Audio Capture
    ↓
Speech Recognition
    ↓
Raw Transcript
    ↓
Intent Detection
    ↓
Text Processing
    ↓
Operation Validation
    ↓
Target Resolution
    ↓
Document Modification
    ↓
History and Persistence

## 4. Operating Modes

### Workspace Mode

- Manage multiple notes.
- Dictate into the active note.
- Edit existing content.
- Search and organize documents.
- View operation history.

### Anywhere Mode

- Activate using global shortcuts.
- Record speech.
- Transcribe and clean text.
- Insert into the active application.
- Select and replace existing text.
- Execute supported editing commands.

### Shared Core

Both modes share:
- Audio service
- ASR provider
- LLM provider
- Intent classifier
- Command engine
- Editing engine
- History service

## 5. External Application Architecture

External editing must use an adapter architecture.

Supported interaction methods:

1. Windows UI Automation.
2. Clipboard-based text acquisition.
3. Clipboard-based insertion.
4. Keyboard simulation as a controlled fallback.

The application must detect whether the target application supports
the requested operation.

Never assume that every external application exposes editable text.

## 6. Security and Privacy

- Local inference is the default.
- No automatic audio uploads.
- Cloud providers require explicit opt-in.
- Raw recordings are temporary by default.
- User documents must not be silently overwritten.
- Secrets must never be committed to Git.

## 7. Architectural Boundaries

The domain layer cannot directly import:
- PySide6
- faster_whisper
- ollama
- pywin32

All infrastructure access must pass through interfaces.

## 8. Initial Release Scope

- Windows 10/11.
- English language.
- Local speech recognition.
- Local LLM cleanup.
- Dedicated notes workspace.
- Global voice dictation.
- Basic external text replacement.
- Undo and operation history.

## 9. Future Scope

- Multiple languages.
- Plugin ecosystem.
- Custom vocabularies.
- Advanced document context.
- Cross-platform support.
- Optional cloud providers.
