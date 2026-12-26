
---
type: technical-specification
component: audio-engine
status: proposed
---

# Audio Recording Engine

## Objective

Capture microphone audio reliably in both Workspace and Anywhere modes.

## Recommended Packages

- sounddevice
- numpy
- scipy
- soundfile

## Audio Configuration

- Sample rate: 16000 Hz for ASR input
- Capture: Native microphone sample rate where practical
- Channels: Mono for ASR
- Sample format: float32 internally
- Recording: Push-to-talk initially
- Voice activity detection: Optional

Do not assume every microphone supports 16 kHz natively.
Resample when necessary.

## Recording Lifecycle

IDLE
  ↓
INITIALIZING
  ↓
RECORDING
  ↓
STOPPING
  ↓
PROCESSING
  ↓
COMPLETED

Error state: FAILED.

## Required Features

- Device enumeration.
- Microphone selection.
- Input level monitoring.
- Recording start and stop.
- Audio buffering.
- Maximum recording duration.
- Cancellation.
- Device disconnection recovery.

## Privacy

Audio must be held temporarily in memory or temporary files.
Do not permanently retain recordings unless the user enables it.

## Acceptance Criteria

- Start and stop recording without blocking the UI.
- Recover from microphone disconnection.
- Detect empty recordings.
- Never submit incomplete recordings as successful.
- Handle repeated recording sessions.
