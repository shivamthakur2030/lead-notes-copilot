
class LLMGenerationError(Exception):
    """Gemini API request failed."""


class LLMOutputError(Exception):
    """Gemini returned an empty or invalid response."""

class LLMTimeoutError(Exception):
    """Raised when the LLM provider request times out."""
    pass

class LLMConfigurationError(Exception):
    """Raised when LLM provider configuration or authentication fails."""
    pass