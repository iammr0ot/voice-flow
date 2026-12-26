---
type: technology-stack
status: proposed
---

# VoiceFlow Technology Stack

## Desktop
- Python 3.12+
- PySide6
- Qt multimedia / sounddevice

## Speech Recognition
- faster-whisper
- Whisper large-v3-turbo
- Whisper small.en fallback

## Language Models
- Ollama
- Qwen2.5 3B
- Qwen3 4B

## Persistence
- SQLite
- Markdown
- JSON configuration

## Development
- Git
- GitHub
- pytest
- Ruff
- PyInstaller

## Future Integrations
- Alternative speech recognition providers
- Alternative local LLM runtimes
- Optional cloud providers
- Plugin system