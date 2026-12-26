
flowchart TD
    A["Microphone Input"] --> B["Audio Preprocessing"]
    B --> C["Whisper Transcription"]
    C --> D["Raw Transcript"]
    D --> E["Text Cleanup"]
    E --> F["Intent Classification"]

    F --> G{"Intent?"}
    G -->|"Dictation"| H["Grammar and Style Correction"]
    G -->|"Edit Command"| I["Command Extraction"]
    G -->|"Question"| J["Assistant Response"]

    H --> K["Document Insertion"]
    I --> L["Structured Operation"]
    L --> M["Validation"]
    M --> N["Document Controller"]
    K --> O["Save Document"]
    N --> O
