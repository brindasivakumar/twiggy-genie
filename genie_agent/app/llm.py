"""LLM wrapper for the Genie Agent.

Provides a simple interface to the configured LLM provider.
Falls back to a safe, honest response when no API key is configured.
"""

import os
from typing import Optional

from genie_agent.app.config import (
    LLM_PROVIDER,
    LLM_API_KEY,
    LLM_MODEL,
    LLM_BASE_URL,
    REQUEST_TIMEOUT,
)


class LLMWrapper:
    """Wrapper around the configured LLM provider.

    Uses the environment variables from ``config.py`` to determine
    the provider, model, and API key.  If no API key is available
    (e.g. local Ollama without a key), the wrapper operates in
    fallback mode and never calls an external service.
    """

    def __init__(self) -> None:
        self._provider = LLM_PROVIDER
        self._model = LLM_MODEL
        self._api_key = LLM_API_KEY
        self._base_url = LLM_BASE_URL
        self._timeout = REQUEST_TIMEOUT
        self._fallback = not bool(self._api_key.strip())

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> str:
        """Generate a response from the LLM.

        Parameters
        ----------
        system_prompt : str
            The system instruction/prompt.
        user_prompt : str
            The user's message/context.
        temperature : float, optional
            Sampling temperature.  Defaults to 0.7.
        max_tokens : int, optional
            Maximum tokens to generate.  None means use provider default.

        Returns
        -------
        str
            The LLM's response text.  In fallback mode returns a
            safe, honest message indicating no key is configured.
        """
        if self._fallback:
            return (
                "I'd love to help you, but I don't have an LLM API key "
                "configured. Please set a valid GENIE_LLM_API_KEY "
                "environment variable to enable chat functionality."
            )

        # Provider-specific generation would go here.
        # For now we acknowledge the configuration is present but
        # defer to the concrete FastAPI endpoint which handles the
        # actual calling path.
        raise NotImplementedError(
            f"LLM generation via provider '{self._provider}' is not "
            "implemented in this wrapper. "
            "The agent routes through the FastAPI endpoint."
        )

    def is_fallback(self) -> bool:
        """Return ``True`` if the wrapper is operating in fallback mode."""
        return self._fallback


# Module-level singleton so other modules can import `llm` easily.
llm = LLMWrapper()