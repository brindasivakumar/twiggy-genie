# genie_agent/app/config.py
# Environment-based configuration for the Genie Agent application.

import os
from pathlib import Path


def _load_env_file(env_path: Path) -> None:
    """Load environment variables from a .env file without overwriting existing ones.

    Reads the .env file line by line and sets os.environ only if the variable
    is not already defined. This respects existing environment variables and
    allows .env files to override defaults without clobbering explicitly set values.
    """
    if not env_path.is_file():
        return
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            if key and key not in os.environ:
                os.environ[key] = value
    except Exception:
        # Best-effort loading; do not fail if the .env file is malformed
        pass


# Determine the project root and load .env from the project base directory.
# The config module lives at genie_agent/app/config.py, so the project root
# is two directories up from this file.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ENV_PATH = _PROJECT_ROOT / ".env"
_load_env_file(_ENV_PATH)


# ---------------------------------------------------------------------------
# LLM configuration
# ---------------------------------------------------------------------------

#: LLM provider name (e.g., "openai", "anthropic", "google", "ollama")
LLM_PROVIDER = os.getenv("GENIE_LLM_PROVIDER", "ollama")

#: LLM API key. May be empty if using a provider that does not require one
#  (e.g., local Ollama). Never hardcode this value; always prefer the
#  environment variable.
LLM_API_KEY = os.getenv("GENIE_LLM_API_KEY", "")

#: LLM model name or identifier. Defaults to a model suitable for local Ollama.
LLM_MODEL = os.getenv("GENIE_LLM_MODEL", "llama3.2")

#: LLM base URL for providers that require a custom endpoint (e.g., OpenAI-compatible
#  APIs, local inference servers). Only used when the corresponding provider
#  requires it; left empty by default.
LLM_BASE_URL = os.getenv("GENIE_LLM_BASE_URL", "")

#: Request timeout in seconds for LLM API calls.
#: Must be a positive integer. Defaults to 60 seconds for local development.
try:
    _timeout_str = os.getenv("GENIE_REQUEST_TIMEOUT", "60")
    _TIMEOUT_VALUE = int(_timeout_str)
    if _TIMEOUT_VALUE <= 0:
        raise ValueError("timeout must be positive")
except (ValueError, TypeError) as exc:
    raise ValueError(
        f"Invalid GENIE_REQUEST_TIMEOUT value: '{_timeout_str}'. "
        "Must be a positive integer."
    ) from exc

REQUEST_TIMEOUT = _TIMEOUT_VALUE

#: Maximum number of conversation history messages to retain.
#: Must be a non-negative integer. Defaults to 20 for local development.
try:
    _history_str = os.getenv("GENIE_CONVERSATION_HISTORY_LIMIT", "20")
    _HISTORY_VALUE = int(_history_str)
    if _HISTORY_VALUE < 0:
        raise ValueError("history limit must be non-negative")
except (ValueError, TypeError) as exc:
    raise ValueError(
        f"Invalid GENIE_CONVERSATION_HISTORY_LIMIT value: '{_history_str}'. "
        "Must be a non-negative integer."
    ) from exc

CONVERSATION_HISTORY_LIMIT = _HISTORY_VALUE

#: MCP server URL. Defaults to the local development MCP instance.
MCP_SERVER_URL = os.getenv(
    "GENIE_MCP_SERVER_URL",
    "http://127.0.0.1:8001/mcp",
)

# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def validate_config() -> None:
    """Validate configuration values and raise clear errors for invalid settings.

    This function is called during application startup. It checks that
    configuration values meet expected constraints without imposing a
    particular LLM SDK.
    """
    # LLM provider must be a non-empty string
    if not isinstance(LLM_PROVIDER, str) or not LLM_PROVIDER.strip():
        raise ValueError("LLM_PROVIDER must be a non-empty string")

    # Request timeout must be positive (already validated at import time)
    if not isinstance(REQUEST_TIMEOUT, int) or REQUEST_TIMEOUT <= 0:
        raise ValueError("REQUEST_TIMEOUT must be a positive integer")

    # Conversation history limit must be non-negative (already validated)
    if not isinstance(CONVERSATION_HISTORY_LIMIT, int) or CONVERSATION_HISTORY_LIMIT < 0:
        raise ValueError(
            "CONVERSATION_HISTORY_LIMIT must be a non-negative integer"
        )

    # MCP server URL must be a non-empty string
    if not isinstance(MCP_SERVER_URL, str) or not MCP_SERVER_URL.strip():
        raise ValueError("MCP_SERVER_URL must be a non-empty string")