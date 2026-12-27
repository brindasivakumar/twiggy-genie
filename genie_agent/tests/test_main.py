"""Focused tests for the Genie Agent HTTP request contract."""

from unittest.mock import AsyncMock, patch

import pytest

from genie_agent.app.main import ChatRequest, chat_endpoint


@pytest.mark.parametrize(
    ("body_conversation_id", "query_conversation_id", "expected_conversation_id"),
    [
        ("body-conversation", "query-conversation", "body-conversation"),
        (None, "query-conversation", "query-conversation"),
        (None, "default", "default"),
    ],
)
async def test_chat_prefers_body_conversation_id_with_query_fallback(
    body_conversation_id,
    query_conversation_id,
    expected_conversation_id,
):
    request = ChatRequest(
        message="hello",
        conversation_id=body_conversation_id,
    )
    result = {
        "assistant_text": "Hello.",
        "tool_traces": [],
        "order_pending": False,
        "total_amount": 0.0,
    }

    with patch(
        "genie_agent.app.main.process_user_message",
        new_callable=AsyncMock,
        return_value=result,
    ) as mock_process:
        await chat_endpoint(
            request,
            authorization="Bearer test-token",
            conversation_id=query_conversation_id,
        )

    assert mock_process.await_args.kwargs["conversation_id"] == expected_conversation_id
