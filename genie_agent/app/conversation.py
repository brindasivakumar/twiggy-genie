"""Conversation history management for the Genie Agent.

Stores conversation history per user and conversation ID.
Provides thread-safe access to history buffers with a configurable
length limit.
"""

from typing import Deque, Dict, List
from collections import deque
import asyncio

from genie_agent.app.config import CONVERSATION_HISTORY_LIMIT


# Global lock for history mutations (simple in-process sync).
_history_lock = asyncio.Lock()

# Type alias: conversation_id -> Deque of (role, content) tuples.
_HistoryMap = Dict[str, Deque[tuple[str, str]]]  # conversation_id -> history


# In-memory storage: conversation_id -> history deque.
# In production this would be replaced with Redis or a database.
_conversation_histories: _HistoryMap = {}


def _history_key(user_id: str, conversation_id: str) -> str:
    """Create a unique key for a user's conversation."""
    return f"{user_id}:{conversation_id}"


async def get_history(
    user_id: str,
    conversation_id: str,
    limit: int | None = None,
) -> List[tuple[str, str]]:
    """Retrieve conversation history for a user/conversation.

    Parameters
    ----------
    user_id : str
        The authenticated user identifier.
    conversation_id : str
        The conversation identifier.
    limit : int, optional
        Maximum number of recent messages to return. Defaults to
        ``CONVERSATION_HISTORY_LIMIT`` from config.

    Returns
    -------
    List[tuple[str, str]]
        List of (role, content) tuples, oldest first.
    """
    key = _history_key(user_id, conversation_id)
    async with _history_lock:
        history = _conversation_histories.get(key, deque())
        if limit is None:
            limit = CONVERSATION_HISTORY_LIMIT
        # Return only the most recent `limit` messages
        return list(history)[-limit:]


async def add_message(
    user_id: str,
    conversation_id: str,
    role: str,
    content: str,
) -> None:
    """Add a message to conversation history.

    Parameters
    ----------
    user_id : str
        The authenticated user identifier.
    conversation_id : str
        The conversation identifier.
    role : str
        Either ``"user"`` or ``"assistant"``.
    content : str
        The message text.
    """
    key = _history_key(user_id, conversation_id)
    async with _history_lock:
        if key not in _conversation_histories:
            _conversation_histories[key] = deque(maxlen=CONVERSATION_HISTORY_LIMIT)
        _conversation_histories[key].append((role, content))