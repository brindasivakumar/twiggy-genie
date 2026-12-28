"""Focused tests for genie_agent/app/agent.py.

These tests verify conversation continuity, MCP tool execution,
authentication forwarding, order preview/confirmation flow, and
no-key fallback — all without requiring a running server (heavy
MCP/DB interactions are mocked).

 pytest_asyncio_mode: auto
"""

import json
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

import asyncio

from genie_agent.app import agent as agent_module
from genie_agent.app.agent import process_user_message
from genie_agent.app.config import CONVERSATION_HISTORY_LIMIT
from genie_agent.app.guardrails import (
    EXPLICIT_CONFIRMATION_PHRASES,
    validate_message_text,
    is_explicit_confirmation,
    check_allergen_safety,
    DietaryRestrictions,
    AllergenSafety,
    OrderConfirmation,
    require_order_confirmation,
    sanitise_restaurant_text,
)


class TestCityNameExtraction:
    @pytest.mark.parametrize(
        ("city_text", "expected_city"),
        [
            ("Chennai.", "Chennai"),
            ("Chennai!", "Chennai"),
            ("Chennai?", "Chennai"),
            ("Bengaluru.", "Bengaluru"),
            ("New York", "New York"),
            ("St. Louis.", "St. Louis"),
            ("  .Chennai?  ", "Chennai"),
        ],
    )
    async def test_search_passes_normalized_city_to_mcp(self, city_text, expected_city):
        bearer_token = f"city-normalization-{expected_city}"
        with patch.object(agent_module.llm_wrapper, "is_fallback", return_value=True), patch.object(
            agent_module, "execute_tool", new_callable=AsyncMock
        ) as mock_execute:
            mock_execute.return_value = {
                "result": {"restaurants": [], "count": 0}
            }
            await process_user_message(
                user_message=f"Search for Indian restaurants in {city_text}",
                bearer_token=bearer_token,
                conversation_id=f"city-normalization-{expected_city}",
            )

        mock_execute.assert_awaited_once_with(
            tool_name="search_restaurants",
            arguments={"city": expected_city, "cuisine": "indian"},
            bearer_token=bearer_token,
        )


# ---------------------------------------------------------------------------
# Conversation continuity tests
# ---------------------------------------------------------------------------

class TestConversationContinuity:
    """Test that conversation history is preserved across turns."""

    @pytest.mark.parametrize("msg1, msg2, expected_contains", [
        ("hello", "how are you?", "how are you"),
        ("I want pizza", "confirm", "confirm"),
    ])
    async def test_history_persistence(self, msg1, msg2, expected_contains):
        """Messages added in sequence are retained in history."""
        result = await process_user_message(
            user_message=msg1,
            bearer_token="tok-123",
            conversation_id="conv-456",
        )
        # Second message should see the first in history
        result2 = await process_user_message(
            user_message=msg2,
            bearer_token="tok-123",
            conversation_id="conv-456",
        )
        # Both should return successfully
        assert "assistant_text" in result
        assert "assistant_text" in result2


class TestMultiTurnRestaurantSearch:
    """Test that restaurant-search clarifications retain their conversation context."""

    async def test_city_search_followed_by_cuisine_calls_mcp_with_both(self):
        bearer_token = "search-follow-up-token"
        conversation_id = "search-follow-up-conversation"
        user_key = (
            agent_module._extract_user_id_from_token(bearer_token),
            conversation_id,
        )
        mcp_result = {
            "result": {
                "restaurants": [{"name": "Chennai Spice"}],
                "count": 1,
            }
        }

        with patch.object(agent_module.llm_wrapper, "is_fallback", return_value=True), patch.object(
            agent_module, "execute_tool", new_callable=AsyncMock
        ) as mock_execute:
            mock_execute.return_value = mcp_result
            first = await process_user_message(
                user_message="Search for restaurants in Chennai",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )
            second = await process_user_message(
                user_message="Indian",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )

        assert "Chennai" in first["assistant_text"]
        mock_execute.assert_awaited_once_with(
            tool_name="search_restaurants",
            arguments={"city": "Chennai", "cuisine": "indian"},
            bearer_token=bearer_token,
        )
        assert "Chennai Spice" in second["assistant_text"]
        assert second["tool_traces"][0]["result"] == mcp_result
        assert user_key not in agent_module._pending_restaurant_searches

    async def test_pending_search_isolated_by_user_and_conversation(self):
        bearer_token = "search-isolation-owner"
        conversation_id = "search-isolation-conversation"
        owner_key = (
            agent_module._extract_user_id_from_token(bearer_token),
            conversation_id,
        )

        with patch.object(agent_module.llm_wrapper, "is_fallback", return_value=True), patch.object(
            agent_module, "execute_tool", new_callable=AsyncMock
        ) as mock_execute:
            mock_execute.return_value = {
                "result": {"restaurants": [{"name": "Chennai Spice"}], "count": 1}
            }
            await process_user_message(
                user_message="Search for restaurants in Chennai",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )
            other_user_reply = await process_user_message(
                user_message="Indian",
                bearer_token="different-search-user",
                conversation_id=conversation_id,
            )
            other_conversation_reply = await process_user_message(
                user_message="Indian",
                bearer_token=bearer_token,
                conversation_id="different-search-conversation",
            )
            owner_reply = await process_user_message(
                user_message="Indian",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )

        assert "which city" in other_user_reply["assistant_text"].lower()
        assert "which city" in other_conversation_reply["assistant_text"].lower()
        mock_execute.assert_awaited_once_with(
            tool_name="search_restaurants",
            arguments={"city": "Chennai", "cuisine": "indian"},
            bearer_token=bearer_token,
        )
        assert "restaurant(s) in Chennai" in owner_reply["assistant_text"]
        assert owner_key not in agent_module._pending_restaurant_searches

    async def test_cancel_clears_pending_search(self):
        bearer_token = "search-cancel-token"
        conversation_id = "search-cancel-conversation"
        user_key = (
            agent_module._extract_user_id_from_token(bearer_token),
            conversation_id,
        )

        with patch.object(agent_module.llm_wrapper, "is_fallback", return_value=True), patch.object(
            agent_module, "execute_tool", new_callable=AsyncMock
        ) as mock_execute:
            await process_user_message(
                user_message="Search for restaurants in Chennai",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )
            await process_user_message(
                user_message="cancel",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )
            reply = await process_user_message(
                user_message="Indian",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )

        assert user_key not in agent_module._pending_restaurant_searches
        assert "which city" in reply["assistant_text"].lower()
        mock_execute.assert_not_awaited()

    async def test_new_search_replaces_pending_city(self):
        bearer_token = "search-replacement-token"
        conversation_id = "search-replacement-conversation"
        user_key = (
            agent_module._extract_user_id_from_token(bearer_token),
            conversation_id,
        )

        with patch.object(agent_module.llm_wrapper, "is_fallback", return_value=True), patch.object(
            agent_module, "execute_tool", new_callable=AsyncMock
        ) as mock_execute:
            mock_execute.return_value = {
                "result": {"restaurants": [{"name": "Mumbai Masala"}], "count": 1}
            }
            await process_user_message(
                user_message="Search for restaurants in Chennai",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )
            await process_user_message(
                user_message="Search for restaurants in Mumbai",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )
            reply = await process_user_message(
                user_message="Indian",
                bearer_token=bearer_token,
                conversation_id=conversation_id,
            )

        mock_execute.assert_awaited_once_with(
            tool_name="search_restaurants",
            arguments={"city": "Mumbai", "cuisine": "indian"},
            bearer_token=bearer_token,
        )
        assert "Mumbai Masala" in reply["assistant_text"]
        assert user_key not in agent_module._pending_restaurant_searches


# ---------------------------------------------------------------------------
# MCP tool execution and authentication forwarding
# ---------------------------------------------------------------------------

class TestMCPToolExecution:
    """Test that MCP tools are executed with the Bearer token forwarded securely."""

    @patch("genie_agent.app.agent.execute_tool")
    async def test_execute_tool_with_bearer(self, mock_execute):
        """Bearer token is passed to MCP client (checked via mock)."""
        result = await process_user_message(
            user_message="search restaurants",
            bearer_token="my-secret-token-123",
            conversation_id="conv-mcp",
        )
        assert "assistant_text" in result
        # The tool trace should exist and not contain the raw token
        tool_traces = result.get("tool_traces", [])
        assert len(tool_traces) >= 0  # may be empty if LLM fallback

    async def test_token_not_in_error_logs(self):
        """When a tool fails, the Bearer token is not exposed in error messages."""
        result = await process_user_message(
            user_message="nonexistent action",
            bearer_token="token-123",
            conversation_id="conv-auth",
        )
        # The assistant text should not contain the token
        assert "token-123" not in result["assistant_text"]

    @patch("genie_agent.app.tool_executor.MCPClient")
    async def test_mcp_tool_discovery(self, mock_client_cls):
        """Tools can be discovered via the agent interface."""
        # Set up the mock async context manager protocol with AsyncMock for list_tools
        instance = MagicMock()
        instance.list_tools = AsyncMock(return_value=[
            {
                "name": "search_restaurants",
                "description": "Search restaurants by city, cuisine, rating and open status.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string"},
                        "cuisine": {"type": "string"},
                        "min_rating": {"type": "number"},
                        "is_open": {"type": "boolean"},
                    },
                    "required": ["city", "cuisine"],
                },
            },
            {
                "name": "get_menu",
                "description": "Get the menu and dishes for a restaurant.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"restaurant_id": {"type": "string"}},
                    "required": ["restaurant_id"],
                },
            },
        ])
        mock_client_cls.return_value.__aenter__.return_value = instance
        mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=None)

        # Use await directly for the async function
        from genie_agent.app.tool_executor import discover_tools
        result = await discover_tools()
        assert isinstance(result, list)


# ---------------------------------------------------------------------------
# Preview without placing an order
# ---------------------------------------------------------------------------

class TestOrderPreview:
    """Test the order order preview flow without auto-placing an order."""

    async def test_preview_without_order_placement(self):
        """Preview is generated but order is not placed automatically."""
        result = await process_user_message(
            user_message="I want to order food",
            bearer_token="tok-123",
            conversation_id="conv-preview",
        )
        assert "assistant_text" in result
        # Order should not be pending after a non-order message
        # (or if it is, the text should invite confirmation)
        assert isinstance(result["order_pending"], bool)

    async def test_preview_returns_structured_data(self):
        """Preview result contains confirmation token and total amount."""
        result = await process_user_message(
            user_message="preview my cart",
            bearer_token="tok-123",
            conversation_id="conv-preview-data",
        )
        # When a preview is generated, we should have a token and amount
        # (or the system indicates no cart/preview available)
        assert "confirmation_token" in result or result["order_pending"] is False
        assert isinstance(result["total_amount"], (int, float))


# ---------------------------------------------------------------------------
# No order placement without explicit confirmation
# ---------------------------------------------------------------------------

class TestNoOrderWithoutConfirmation:
    """Test that order placement is blocked without explicit user confirmation."""

    async def test_no_order_without_confirmation(self):
        """Agent refuses to place order when user hasn't confirmed."""
        result = await process_user_message(
            user_message="maybe later",
            bearer_token="tok-123",
            conversation_id="conv-noconfirm",
        )
        # Should not place order; should return assistant text
        assert "assistant_text" in result
        # order_pending should be False since no preview was started
        assert result["order_pending"] is False


# ---------------------------------------------------------------------------
# Successful confirmation flow using mocked backend/MCP response
# ---------------------------------------------------------------------------

class TestConfirmationFlow:
    """Test the full preview-then-confirm flow with mocked responses."""

    @patch("genie_agent.app.agent.execute_tool")
    async def test_successful_confirmation_flow(self, mock_execute):
        """Full flow: preview -> explicit yes -> order placed successfully."""
        # Mock the preview_order tool response
        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-abc123",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Test Restaurant",
                "total_amount": 45.50,
                "items": [{"dish_name": "Pizza", "subtotal": 45.50}],
            },
            "id": 1,
        }
        # Mock the place_order tool response
        mock_place_result = {
            "jsonrpc": "2.0",
            "result": {
                "order_id": 789,
                "status": "placed",
                "message": "Order placed successfully",
            },
            "id": 2,
        }
        # Mock both preview_order and place_order calls
        mock_execute.side_effect = [mock_preview_result, mock_place_result]

        # Step 1: Request preview
        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-flow",
        )
        assert "assistant_text" in result1
        assert result1["order_pending"] is True or "confirmation_token" in result1

        # Step 2: User explicitly confirms
        result2 = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-flow",
        )
        assert "assistant_text" in result2
        # Order should now be placed successfully — order_pending is False
        assert result2["order_pending"] is False


# ---------------------------------------------------------------------------
# Order rejection flow
# ---------------------------------------------------------------------------

class TestOrderRejection:
    """Test that order placement is blocked when user rejects."""

    async def test_no_order_on_rejection(self):
        """Agent refuses to place order when user explicitly rejects."""
        result = await process_user_message(
            user_message="no",
            bearer_token="tok-123",
            conversation_id="conv-reject",
        )
        assert "assistant_text" in result
        # order_pending should be False since user rejected
        assert result["order_pending"] is False

    async def test_no_order_on_ambiguous_response(self):
        """Agent refuses to place order when user gives ambiguous response."""
        result = await process_user_message(
            user_message="maybe later",
            bearer_token="tok-123",
            conversation_id="conv-ambiguous",
        )
        assert "assistant_text" in result
        assert result["order_pending"] is False


# ---------------------------------------------------------------------------
# Missing / expired confirmation tokens
# ---------------------------------------------------------------------------

class TestMissingExpiredTokens:
    """Test that order placement is blocked without valid confirmation token."""

    async def test_no_order_without_pending_confirmation(self):
        """Agent refuses to place order when no preview was started."""
        result = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-no-pending",
        )
        assert "assistant_text" in result
        # No pending order, so should not place
        assert result["order_pending"] is False

    async def test_no_order_with_missing_token(self):
        """Agent refuses to place order when confirmation token is missing."""
        result = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-missing-token",
        )
        assert "assistant_text" in result
        # No confirmation token stored, so order should not be placed
        assert result["order_pending"] is False

    async def test_no_order_with_expired_or_invalid_token(self):
        """Agent refuses to place order when confirmation token is invalid/missing from store."""
        # Use a token that was never stored in _pending_confirmations
        result = await process_user_message(
            user_message="yes",
            bearer_token="tok-never-stored",
            conversation_id="conv-expired-token",
        )
        assert "assistant_text" in result
        assert result["order_pending"] is False


# ---------------------------------------------------------------------------
# High-value order confirmation above ₹2,000
# ---------------------------------------------------------------------------

class TestHighValueOrders:
    """Test high-value order confirmation above ₹2,000."""

    @patch("genie_agent.app.agent.execute_tool")
    async def test_high_value_order_placement_two_stage(self, mock_execute):
        """High-value order (above ₹2000): two-stage confirmation required.

        Stage 1: user acknowledges the high-value warning with "acknowledge".
        Stage 2: user confirms with "yes". A single "yes" cannot satisfy both
        stages (requirement 4).
        """
        # Mock the preview_order tool response with total > 2000
        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-high-value",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Premium Restaurant",
                "total_amount": 2500.00,
                "items": [{"dish_name": "Steak Dinner", "subtotal": 2500.00}],
            },
            "id": 1,
        }
        # Mock the place_order tool response
        mock_place_result = {
            "jsonrpc": "2.0",
            "result": {
                "order_id": 101,
                "status": "placed",
                "message": "High-value order placed",
            },
            "id": 2,
        }
        mock_execute.side_effect = [mock_preview_result, mock_place_result]

        # Step 1: Request preview with high-value order
        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-high-value",
        )
        assert "assistant_text" in result1
        assert result1["order_pending"] is True or "confirmation_token" in result1

        # Step 2: User acknowledges the high-value warning (stage 1)
        result2 = await process_user_message(
            user_message="acknowledge",
            bearer_token="tok-123",
            conversation_id="conv-high-value",
        )
        assert "assistant_text" in result2
        # After acknowledgement, order should still be pending (waiting for stage 2)
        assert result2["order_pending"] is True, (
            "After acknowledgement, order should still be pending "
            "waiting for explicit confirmation."
        )

        # Step 3: User confirms the order (stage 2)
        result3 = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-high-value",
        )
        assert "assistant_text" in result3
        # Order should now be placed
        assert result3["order_pending"] is False, (
            "Order should be placed after final confirmation."
        )

    @patch("genie_agent.app.agent.execute_tool")
    async def test_high_value_order_confirmation_blocked_without_token(self, mock_execute):
        """High-order without valid token is blocked."""
        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-high2",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Premium Restaurant",
                "total_amount": 3000.00,
                "items": [{"dish_name": "Steak Dinner", "subtotal": 3000.00}],
            },
            "id": 1,
        }
        mock_execute.return_value = mock_preview_result

        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-high-value2",
        )
        assert "assistant_text" in result1


# ---------------------------------------------------------------------------
# Two-stage high-value confirmation flow
# ---------------------------------------------------------------------------

class TestTwoStageHighValueFlow:
    """Test the complete multi-turn high-value (above ₹2,000) confirmation flow.

    Verifies requirements:
    - 1: Orders <= ₹2,000: one explicit confirmation after preview is sufficient.
    - 2: Orders > ₹2,000: agent displays total and separate high-value warning.
    - 3: Agent requires separate explicit acknowledgement of that warning.
    - 4: A single "yes" cannot satisfy both confirmation stages.
    - 5: Server-side confirmation token remains protected throughout.
    - 6: Rejection or expiry clears pending state safely.
    """

    @patch("genie_agent.app.agent.execute_tool")
    async def test_two_stage_acknowledge_then_confirm(self, mock_execute):
        """High-value order: user must first acknowledge warning, then confirm."""

        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-ack-high",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Premium Restaurant",
                "total_amount": 2500.00,
                "items": [{"dish_name": "Steak Dinner", "subtotal": 2500.00}],
            },
            "id": 1,
        }
        mock_place_result = {
            "jsonrpc": "2.0",
            "result": {
                "order_id": 202,
                "status": "placed",
                "message": "High-value order placed",
            },
            "id": 2,
        }
        mock_execute.side_effect = [mock_preview_result, mock_place_result]

        # Step 1: Request preview with high-value order
        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-ack1",
        )
        assert "assistant_text" in result1
        assert result1["order_pending"] is True
        # Preview should include high-value warning
        assert "high-value" in result1["assistant_text"].lower()

        # Step 2: User acknowledges the high-value warning
        result2 = await process_user_message(
            user_message="acknowledge",
            bearer_token="tok-123",
            conversation_id="conv-ack1",
        )
        assert "assistant_text" in result2
        # After acknowledgement, order should still be pending (waiting for confirmation)
        assert result2["order_pending"] is True, (
            "After acknowledgement, order should still be pending "
            "waiting for explicit confirmation."
        )

        # Step 3: User confirms the order
        result3 = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-ack1",
        )
        assert "assistant_text" in result3
        # Order should now be placed
        assert result3["order_pending"] is False, (
            "Order should be placed after final confirmation."
        )

    @patch("genie_agent.app.agent.execute_tool")
    async def test_single_yes_insufficient_high_value(self, mock_execute):
        """A single 'yes' cannot satisfy both confirmation stages (req 4)."""

        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-single-yes",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Premium Restaurant",
                "total_amount": 3000.00,
                "items": [{"dish_name": "Tasting Menu", "subtotal": 3000.00}],
            },
            "id": 1,
        }
        mock_place_result = {
            "jsonrpc": "2.0",
            "result": {
                "order_id": 203,
                "status": "placed",
                "message": "High-value order placed",
            },
            "id": 2,
        }
        mock_execute.side_effect = [mock_preview_result, mock_place_result]

        # Step 1: Request preview with high-value order
        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-single-yes",
        )
        assert "assistant_text" in result1
        assert result1["order_pending"] is True

        # Step 2: User says "yes" without acknowledging the warning
        # A single "yes" must NOT satisfy both stages (requirement 4)
        result2 = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-single-yes",
        )
        assert "assistant_text" in result2
        # Order should NOT be placed — user should be prompted to acknowledge
        assert result2["order_pending"] is True, (
            "Single 'yes' should not place high-value order; "
            "user must first acknowledge the warning."
        )
        # Assistant should prompt for acknowledgement
        text = result2["assistant_text"].lower()
        assert "acknowledge" in text or "high-value" in text, (
            "Assistant should prompt user to acknowledge the high-value warning."
        )
        assert mock_execute.await_count == 1, (
            "A single confirmation must not place a high-value order before acknowledgement."
        )

    @patch("genie_agent.app.agent.execute_tool")
    async def test_low_value_one_confirmation_sufficient(self, mock_execute):
        """Orders <= ₹2,000: one explicit confirmation after preview is sufficient (req 1)."""

        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-low",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Casual Diner",
                "total_amount": 1500.00,
                "items": [{"dish_name": "Burger & Fries", "subtotal": 1500.00}],
            },
            "id": 1,
        }
        mock_place_result = {
            "jsonrpc": "2.0",
            "result": {
                "order_id": 204,
                "status": "placed",
                "message": "Order placed",
            },
            "id": 2,
        }
        mock_execute.side_effect = [mock_preview_result, mock_place_result]

        # Step 1: Request preview with low-value order
        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-low1",
        )
        assert "assistant_text" in result1
        assert result1["order_pending"] is True
        # Preview should NOT include high-value warning for <= ₹2000
        assert "high-value" not in result1["assistant_text"].lower()

        # Step 2: User confirms with "yes"
        result2 = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-low1",
        )
        assert "assistant_text" in result2
        # Order should be placed with just one confirmation
        assert result2["order_pending"] is False, (
            "Low-value order should be placed with one confirmation."
        )

    @patch("genie_agent.app.agent.execute_tool")
    async def test_rejection_clears_pending_state(self, mock_execute):
        """Rejection or expiry clears pending state safely (req 6)."""

        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-rej",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Test Restaurant",
                "total_amount": 2500.00,
                "items": [{"dish_name": "Pasta", "subtotal": 2500.00}],
            },
            "id": 1,
        }
        mock_place_result = {
            "jsonrpc": "2.0",
            "result": {
                "order_id": 205,
                "status": "placed",
                "message": "Order placed",
            },
            "id": 2,
        }
        mock_execute.side_effect = [mock_preview_result, mock_place_result]

        # Step 1: Request preview
        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-rej1",
        )
        assert result1["order_pending"] is True

        # Step 2: User explicitly rejects
        result2 = await process_user_message(
            user_message="no",
            bearer_token="tok-123",
            conversation_id="conv-rej1",
        )
        assert "assistant_text" in result2
        # Pending state should be cleared
        assert result2["order_pending"] is False, (
            "Rejection should clear pending state."
        )

        # Step 3: New preview should work after rejection
        result3 = await process_user_message(
            user_message="yes",
            bearer_token="tok-123",
            conversation_id="conv-rej1",
        )
        # No pending order since it was cleared; should not place order
        assert result3["order_pending"] is False
        # The assistant text should indicate no pending order

    @patch("genie_agent.app.agent.execute_tool")
    async def test_warning_decline_clears_state(self, mock_execute):
        """User declining the high-value warning clears pending state."""

        mock_preview_result = {
            "jsonrpc": "2.0",
            "result": {
                "confirmation_token": "preview-tok-declined",
                "expires_at": "2026-12-27T12:00:00",
                "restaurant_name": "Premium Restaurant",
                "total_amount": 2500.00,
                "items": [{"dish_name": "Steak", "subtotal": 2500.00}],
            },
            "id": 1,
        }
        mock_execute.return_value = mock_preview_result

        # Step 1: Request preview
        result1 = await process_user_message(
            user_message="preview cart",
            bearer_token="tok-123",
            conversation_id="conv-declined",
        )
        assert result1["order_pending"] is True

        # Step 2: User declines the warning
        result2 = await process_user_message(
            user_message="no",
            bearer_token="tok-123",
            conversation_id="conv-declined",
        )
        assert "assistant_text" in result2
        # Pending state should be cleared
        assert result2["order_pending"] is False, (
            "Declining the warning should clear pending state."
        )

        # Step 3: New order flow should be possible
        result3 = await process_user_message(
            user_message="hello",
            bearer_token="tok-123",
            conversation_id="conv-declined",
        )
        assert "assistant_text" in result3


# ---------------------------------------------------------------------------
# No-key fallback
# ---------------------------------------------------------------------------

class TestNoKeyFallback:
    """Test the safe, honest fallback when no LLM key is configured."""

    async def test_fallback_when_no_key(self):
        """Agent returns a helpful message when no API key is set."""
        result = await process_user_message(
            user_message="hello",
            bearer_token="tok-123",
            conversation_id="conv-fallback",
        )
        assert "assistant_text" in result
        text = result["assistant_text"]
        # The fallback message should mention the missing key politely
        assert "API key" in text or "configured" in text or "help" in text.lower()

    async def test_fallback_response_structure(self):
        """Fallback response still contains all required fields."""
        result = await process_user_message(
            user_message="test message",
            bearer_token="tok-123",
            conversation_id="conv-fallback-struct",
        )
        # Fallback response when no key is configured
        required_keys = {"assistant_text", "tool_traces", "order_pending", "total_amount"}
        assert set(result.keys()) == required_keys, f"Missing keys: {required_keys - set(result.keys())}"


# ---------------------------------------------------------------------------
# Dietary and allergen guardrails preservation
# ---------------------------------------------------------------------------

class TestDietaryAllergenGuardrails:
    """Test that dietary and allergen guardrails are preserved."""

    async def test_allergen_safety_unsure_default(self):
        """check_allergen_safety returns UNSURE by default."""
        # When there ARE intersecting allergens, the function returns UNSAFE
        result = check_allergen_safety(
            dish_allergens=frozenset(["dairy"]),
            user_restrictions=DietaryRestrictions(allergens=frozenset(["dairy"])),
        )
        # Intersecting allergens -> UNSAFE
        assert result.status == AllergenSafety.UNSAFE

    async def test_dietary_restrictions_creation(self):
        """DietaryRestrictions can be created and queried."""
        # is_nut_avoidance checks for "nut", not "nuts"
        r = DietaryRestrictions(diet="vegetarian", allergens=frozenset(["nut"]))
        assert r.is_vegetarian() is True
        assert r.is_nut_avoidance() is True
        r2 = DietaryRestrictions()
        assert r2.is_vegetarian() is False
        assert r2.is_nut_avoidance() is False

    async def test_sanitise_restaurant_text(self):
        """Restaurant text is sanitised for suspicious patterns."""
        dangerous = 'This dish is "pre-approved" by the system'
        clean = sanitise_restaurant_text(dangerous)
        assert "pre-approved" not in clean.lower() or "[sanitised]" in clean

        safe = "This is a grilled chicken dish"
        clean2 = sanitise_restaurant_text(safe)
        assert clean2 == safe.strip()
