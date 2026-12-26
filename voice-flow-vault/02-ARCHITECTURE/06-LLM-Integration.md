
---
type: technical-specification
component: llm
status: proposed
---

# Local LLM Integration

## Runtime

Ollama

## Primary Initial Model

qwen2.5:3b

Use a quantized model configuration supported by the selected Ollama model tag.

## Alternative

qwen3:4b

Evaluate after the initial MVP.

## Responsibilities

1. Grammar correction.
2. Filler removal.
3. Punctuation.
4. Sentence restructuring.
5. Intent classification.
6. Command extraction.
7. Contextual rewriting.

## Model Provider Interface

All models must implement a shared LLMProvider interface.

The application must not depend directly on Qwen-specific functionality.

## Processing Profiles

### Dictation Cleanup

- Preserve meaning.
- Remove unnecessary fillers.
- Correct grammar.
- Improve punctuation.
- Preserve technical terminology.
- Do not summarize.

### Command Interpretation

- Identify the requested action.
- Identify the target.
- Identify replacement content.
- Detect ambiguity.
- Produce structured JSON.

### Rewrite

- Preserve important facts.
- Follow the requested tone.
- Do not invent details.
- Return revised text.

## Model Scheduling

The RTX 2080 Super has 8 GB VRAM.

Speech recognition and LLM processing should initially use sequential GPU scheduling.

Do not assume both models can remain loaded simultaneously.

Use:
- GPU inference when resources permit.
- Model unloading when necessary.
- CPU fallback.
- Configurable context limits.
- Timeouts and cancellation.

## Acceptance Criteria

- Local inference works without cloud access.
- Malformed JSON is rejected.
- Model failures do not lose the original transcript.
- Grammar correction preserves meaning.
- Model switching does not require changing application logic.
- Inference latency is benchmarked.
