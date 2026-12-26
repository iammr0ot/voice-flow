class VoiceFlowError(Exception):
    """Base exception for expected application errors."""


class ConfigurationError(VoiceFlowError, ValueError):
    """Raised when application configuration is invalid."""


class ProviderError(VoiceFlowError):
    """Raised when an external or local provider fails."""


class DocumentNotFoundError(VoiceFlowError, LookupError):
    """Raised when a requested document does not exist."""
