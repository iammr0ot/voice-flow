
voiceflow/
│
├── pyproject.toml
├── README.md
├── LICENSE
├── AGENTS.md
├── .gitignore
│
├── src/
│   └── voiceflow/
│       ├── __init__.py
│       ├── main.py
│       │
│       ├── core/
│       │   ├── events.py
│       │   ├── exceptions.py
│       │   ├── config.py
│       │   ├── interfaces.py
│       │   └── service_container.py
│       │
│       ├── domain/
│       │   ├── models/
│       │   │   ├── document.py
│       │   │   ├── transcript.py
│       │   │   ├── command.py
│       │   │   ├── operation.py
│       │   │   └── session.py
│       │   │
│       │   ├── enums/
│       │   │   ├── intent.py
│       │   │   └── operation_type.py
│       │   │
│       │   └── services/
│       │       ├── text_processor.py
│       │       ├── operation_validator.py
│       │       └── document_resolver.py
│       │
│       ├── application/
│       │   ├── recording_service.py
│       │   ├── transcription_service.py
│       │   ├── dictation_service.py
│       │   ├── editing_service.py
│       │   ├── command_service.py
│       │   └── session_service.py
│       │
│       ├── infrastructure/
│       │   ├── audio/
│       │   │   ├── recorder.py
│       │   │   └── audio_buffer.py
│       │   │
│       │   ├── speech/
│       │   │   ├── faster_whisper.py
│       │   │   └── model_manager.py
│       │   │
│       │   ├── llm/
│       │   │   ├── ollama_provider.py
│       │   │   ├── model_scheduler.py
│       │   │   └── prompt_templates.py
│       │   │
│       │   ├── storage/
│       │   │   ├── sqlite_repository.py
│       │   │   ├── markdown_repository.py
│       │   │   └── migrations.py
│       │   │
│       │   └── windows/
│       │       ├── hotkeys.py
│       │       ├── clipboard.py
│       │       ├── input_controller.py
│       │       ├── foreground_app.py
│       │       └── ui_automation.py
│       │
│       ├── ui/
│       │   ├── main_window.py
│       │   ├── editor/
│       │   ├── widgets/
│       │   ├── dialogs/
│       │   └── tray/
│       │
│       ├── resources/
│       │   ├── icons/
│       │   └── prompts/
│       │
│       └── utils/
│           ├── logging.py
│           └── paths.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── windows/
│   ├── performance/
│   └── fixtures/
│
├── scripts/
│   ├── setup_dev.ps1
│   ├── benchmark_models.py
│   └── build_windows.ps1
│
└── docs/
    ├── architecture/
    └── development/
