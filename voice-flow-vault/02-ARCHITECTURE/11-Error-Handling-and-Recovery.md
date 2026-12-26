
---
type: technical-specification
component: reliability
status: proposed
---

# Error Handling and Recovery

## Design Principle

A failure in one subsystem must not destroy user content
or crash the entire application.

## Error Categories

### Audio Errors

- Microphone unavailable.
- Recording device disconnected.
- Unsupported format.
- Empty recording.

### Speech Errors

- Model unavailable.
- CUDA initialization failure.
- Out-of-memory error.
- Invalid audio input.
- Transcription timeout.

### LLM Errors

- Ollama unavailable.
- Model not installed.
- Invalid JSON response.
- Generation timeout.
- Out-of-memory error.

### Windows Errors

- Clipboard unavailable.
- Target application changed.
- UI Automation unsupported.
- Permission mismatch.
- Text insertion failure.

### Storage Errors

- Database unavailable.
- File permission denied.
- Disk full.
- Concurrent modification.
- Failed Markdown write.

## Recovery Rules

- Preserve original transcripts.
- Never discard uncommitted edits.
- Save recovery checkpoints.
- Report failures clearly.
- Retry only safe operations.
- Do not retry destructive operations automatically.
- Keep application UI responsive.

## Logging

Use Python logging with rotating log files.

Log:
- Error categories.
- Operation identifiers.
- Model initialization failures.
- Timing information.
- Application version.

Do not log raw audio, complete private documents,
or sensitive clipboard contents by default.

## Recovery Features

- Automatic session recovery.
- Operation history.
- Document backups.
- Temporary processing recovery.
- Safe application shutdown.

## Acceptance Criteria

Simulate failures in every major subsystem.

Verify that existing documents remain recoverable.
