
---
type: technical-specification
component: quality-assurance
status: proposed
---

# Testing and Benchmarks

## Testing Framework

pytest

Additional packages:
- pytest-qt
- pytest-cov
- pytest-mock
- hypothesis

## Unit Tests

Test independently:

- Audio buffering.
- Transcript normalization.
- Filler detection.
- Grammar processing.
- Intent classification.
- Operation validation.
- Document editing.
- Undo and redo.
- Model scheduling.

## Integration Tests

Test:

- Microphone to transcription.
- Transcription to cleanup.
- Cleanup to document insertion.
- Voice command to document replacement.
- SQLite persistence.
- Markdown persistence.
- Ollama connectivity.

## Windows Tests

Test on actual Windows systems:

- Global hotkeys.
- Foreground application detection.
- Clipboard restoration.
- Selection replacement.
- UI Automation.
- Application focus changes.

## Hardware Benchmarks

Target hardware:

RTX 2080 Super
32 GB RAM
Windows 10/11

Measure:

- Model loading time.
- GPU VRAM usage.
- System RAM usage.
- Transcription latency.
- LLM generation latency.
- Total time from speech stop to final text.
- CPU fallback performance.

## Speech Quality

Use a controlled English test dataset.

Measure Word Error Rate (WER).

Evaluate:
- Normal speech.
- Hesitations.
- Technical vocabulary.
- Background noise.
- Different speaking speeds.

## Grammar Quality

Use human-reviewed test examples.

Check:
- Grammar accuracy.
- Meaning preservation.
- Filler removal.
- Technical term preservation.
- Unwanted summarization.

## External Editing Quality

Test:

- Cursor insertion.
- Selection replacement.
- Multi-paragraph editing.
- Focus changes.
- Clipboard recovery.
- Unsupported controls.

## Initial MVP Acceptance Criteria

1. No loss of original transcription.
2. No silent document overwrites.
3. Successful local inference.
4. Reliable push-to-talk recording.
5. Dedicated editor supports dictation.
6. External insertion works in supported applications.
7. Basic selected-text replacement works.
8. Undo and redo work in VoiceFlow workspace.
9. Automated tests pass.
10. Application can recover from expected failures.

## Performance Targets

Establish baseline measurements first.

Proposed initial goals:

- UI remains responsive during processing.
- Short recording cleanup generally completes within a few seconds.
- Model initialization is measured separately from inference.
- No unexplained memory growth during repeated sessions.
- No GPU out-of-memory failures under the supported profile.

Do not claim real-time performance until benchmarks demonstrate it.
