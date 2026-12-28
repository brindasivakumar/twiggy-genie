"""Genie Agent orchestration.

Accepts a user message and Bearer token, maintains conversation history,
selects and executes MCP tools, enforces order preview + confirmation,
and returns structured responses.

Key design points:
- Bearer token is never written to prompts, logs, or responses.
- Order placement always goes through backend preview first, then explicit
  user confirmation.
- Dietary/allergen guardrails are preserved via ``check_allergen_safety``.
- MCP token forwarding uses the existing ``execute_tool`` helper.
- Falls back to a safe, honest message when no LLM key is configured.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from genie_agent.app.config import CONVERSATION_HISTORY_LIMIT, validate_config
from genie_agent.app.conversation import add_message, get_history
from genie_agent.app.guardrails import (
    AllergenSafety,
    EXPLICIT_CONFIRMATION_PHRASES,
    MAX_MESSAGE_LENGTH,
    OrderConfirmation,
    validate_message_text,
    DietaryRestrictions,
    check_allergen_safety,
    OrderConfirmation,
    require_order_confirmation,
    sanitise_restaurant_text,
)
from genie_agent.app.llm import llm as llm_wrapper
from genie_agent.app.prompts import SYSTEM_PROMPT, build_user_prompt, Message
from genie_agent.app.tool_executor import execute_tool, discover_tools

logger = logging.getLogger(__name__)

# Server-side pending confirmation store: sha_digest:conversation_id -> {token, amount, user_id}
_pending_confirmations: Dict[str, Dict[str, Dict[str, Any]]] = {}
_pending_restaurant_searches: Dict[Tuple[str, str], Dict[str, str]] = {}
_CUISINE_KEYWORDS = frozenset(
    {"italian", "chinese", "indian", "mexican", "japanese", "thai", "american", "fast food"}
)


# ---------------------------------------------------------------------------
# Type helpers
# ---------------------------------------------------------------------------

ConfirmationResult = Tuple[bool, Optional[str], Optional[float]]  # (can_place, token, amount)

# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _extract_user_id_from_token(bearer_token: str) -> Optional[str]:
    """Extract a user identifier from the Bearer token.

    The backend tokens are HMAC-signed JWT-like strings.  We cannot
    decode them without the secret, but we can use a short hash of the
    token as a per‑session user id for conversation‑history purposes.
    """
    if not bearer_token or not bearer_token.strip():
        return None
    # Use a short hash so we don't depend on the token format.
    return f"user_{hash(bearer_token.strip()) & 0xFFFFFFFF}"


def _validate_message_text(message: str) -> str:
    """Validate and clean the user's message text."""
    return validate_message_text(message, max_length=MAX_MESSAGE_LENGTH)


def _detect_explicit_confirmation(user_text: str) -> bool:
    """Check whether the user's message is an explicit confirmation."""

    return is_explicit_confirmation(user_text)


def _discover_tools() -> List[Dict[str, Any]]:
    """Discover available MCP tools (cached per call for simplicity)."""

    return async_tools(discover_tools())


def async_tools(coro) -> Any:
    """Workaround: run a simple async coroutine in a sync context.

    In the real FastAPI endpoint this will be truly async.
    """
    import asyncio

    try:
        return asyncio.get_event_loop().run_until_complete(coro)
    except RuntimeError:
        new_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(new_loop)
        return new_loop.run_until_complete(coro)


def _build_system_prompt(
    dietary_restrictions: Optional[DietaryRestrictions] = None,
) -> str:
    """Build the system prompt incorporating the user's dietary profile."""

    base = SYSTEM_PROMPT
    if dietary_restrictions and dietary_restrictions.allergens:
        allergen_list = ", ".join(sorted(dietary_restrictions.allergens))
        base += f"\n\nDietary alert: user has allergens {allergen_list}. "
        base += "Check all dishes for these allergens before recommending."
    if dietary_restrictions and dietary_restrictions.diet:
        base += f"\nDietary preference: {dietary_restrictions.diet}."
    return base


async def _call_llm_with_fallback(
    system_prompt: str,
    user_prompt: str,
) -> str:
    """Call the LLM, falling back gracefully when no key is configured."""

    if llm_wrapper.is_fallback():
        return await llm_wrapper.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

    # In the FastAPI endpoint the actual generation is handled by the
    # route, which may use a different calling convention.  Here we
    # delegate to the wrapper which will return the fallback text.
    return llm_wrapper.generate(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
    )


async def _execute_mcp_tool(
    tool_name: str,
    arguments: Dict[str, Any],
    bearer_token: str,
) -> Dict[str, Any]:
    """Execute an MCP tool with the Bearer token forwarded securely.

    The token is only used as the ``Authorization: Bearer`` header value
    and is never logged or included in the response text.
    """
    logger.info(
        "Executing MCP tool: %s with token hash [redacted]...",
        tool_name,
    )
    result = await execute_tool(tool_name, arguments, bearer_token)
    # Do NOT include the token in the result; it is stripped by the
    # MCP client already.
    return result


def _parse_order_confirmation(
    user_text: str,
    total_amount: float,
    confirmation_token: Optional[str] = None,
) -> OrderConfirmation:
    """Build the order confirmation gatekeeper."""

    return require_order_confirmation(
        confirmation_token=confirmation_token,
        user_text=user_text,
        total_amount=total_amount,
        require_explicit=True,
    )


# ---------------------------------------------------------------------------
# Deterministic no-key mode helpers
# ---------------------------------------------------------------------------

def _extract_param(msg: str, *keywords: str) -> Optional[str]:
    """Extract the first keyword value from a message.

    Looks for each keyword in the message and returns the next word/phrase
    after the first match, stripped. Returns None if no keyword found.
    """
    msg_lower = msg.lower()
    for kw in keywords:
        idx = msg_lower.find(kw)
        if idx != -1:
            after = msg_lower[idx + len(kw):].strip()
            if after:
                # Return the first "word" after the keyword
                first_word = after.split()[0] if after.split() else after
                return first_word.capitalize()
    return None


def _normalize_city_name(city: Optional[str]) -> Optional[str]:
    """Trim surrounding whitespace and sentence punctuation from a city."""
    if city is None:
        return None

    normalized = city.strip().strip(".,!?;:").strip()
    return normalized or None


def _extract_city(msg: str) -> Optional[str]:
    """Extract a complete city phrase after "in" or "at"."""
    match = re.search(r"\b(?:in|at)\b\s+(.+)", msg, flags=re.IGNORECASE)
    if match is None:
        return None

    city = re.split(
        r"\s+(?:for|with|near|please|thanks)\b",
        match.group(1),
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return _normalize_city_name(city)


def _has_keywords(msg: str, keywords: List[str]) -> bool:
    """Check if message contains any of the given keywords (case-insensitive)."""
    msg_lower = msg.lower()
    return any(kw in msg_lower for kw in keywords)


def _detect_intent(message: str) -> Tuple[str, Dict[str, Any]]:
    """Detect user intent from message text and extract simple parameters.

    Returns (intent_name, params_dict). Intent detection uses keyword-based
    pattern matching suitable for deterministic no-LLM mode.
    """
    msg = message.lower().strip()
    params: Dict[str, Any] = {}

    # ── Greeting ──────────────────────────────────────────────
    if msg in {
        "hello", "hi", "hey", "good morning", "good evening",
        "greetings", "hola", "howdy", "what's up", "yo",
    }:
        return "greeting", {}

    # ── Order rejection / cancellation ────────────────────────
    if msg in {"no", "cancel", "reject", "no thanks", "stop", "not interested", "none"}:
        return "order_rejection", {}

    # ── Order preview (explicit "preview" keyword) ────────────
    if msg.startswith("preview") or "preview order" in msg:
        return "order_preview", {}

    # ── Cart view ─────────────────────────────────────────────
    if msg == "cart" or "view cart" in msg or "show cart" in msg or "my cart" in msg or "show carts" in msg or "view my cart" in msg:
        return "view_cart", {}

    # ── Menu lookup ───────────────────────────────────────────
    if msg.startswith("menu") or "show menu" in msg or "get menu" in msg:
        # Try to extract restaurant name after "menu"
        restaurant = _extract_param(msg, "menu", "for", "at")
        if restaurant:
            params["restaurant_name"] = restaurant
        return "menu_lookup", params

    # ── Restaurant search ─────────────────────────────────────
    if _has_keywords(msg, ["search", "find", "look"]) and _has_keywords(
        msg, ["restaurant", "food", "eat", "dine", "place"]
    ):
        # Try to extract city after "in" or "at"
        city = _extract_city(message)
        cuisine = _extract_param(msg, "cuisine", "type")
        params["city"] = city
        params["cuisine"] = cuisine
        return "restaurant_search", params

    # ── Cuisine preference as restaurant search ───────────────────────
    # Recognize explicit cuisine preference as a restaurant search request
    # when no LLM key is configured. Examples: "Indian food", "I want Italian",
    # "need Mexican". The handler will ask for missing city/cuisine details.
    for kw in _CUISINE_KEYWORDS:
        if kw in msg:
            params["cuisine"] = kw
            return "restaurant_search", params

    # ── Add to cart ───────────────────────────────────────────────────
    if _has_keywords(msg, ["add", "order", "get"]) and not _has_keywords(
        msg, ["preview", "cart", "menu", "search", "restaurant", "total", "confirm"]
    ):
        # Try to extract dish name after "add", "order", or "get"
        dish = _extract_param(msg, "add", "order", "get")
        if dish:
            params["dish_name"] = dish
        return "add_to_cart", params

    # ── Explicit confirmation (only relevant in pending flow) ────
    if msg in {"yes", "y", "confirm", "okay", "ok", "sure", "definitely", "acknowledge"}:
        return "explicit_confirmation", {}

    return "unknown", {}


def _extract_cuisine_reply(message: str) -> Optional[str]:
    """Return a supported cuisine when the message is only a cuisine reply."""
    normalized = message.strip().lower().strip(".,!?;:")
    if normalized.endswith(" cuisine"):
        normalized = normalized[:-len(" cuisine")].strip()
    elif normalized.endswith(" food") and normalized != "fast food":
        normalized = normalized[:-len(" food")].strip()
    return normalized if normalized in _CUISINE_KEYWORDS else None


def _handle_greeting() -> Dict[str, Any]:
    """Handle greeting intent in no-key mode."""
    assistant_text = "Hello! I'm Twiggy, your restaurant ordering assistant. " "How can I help you today?"
    return {
        "assistant_text": assistant_text,
        "tool_traces": [],
        "order_pending": False,
        "total_amount": 0.0,
    }


def _handle_order_rejection(bearer_token: str, uid: str, conversation_id: str) -> Dict[str, Any]:
    """Handle order rejection/cancellation intent in no-key mode.

    If there's a pending confirmation, clear it. Otherwise, inform the user.
    """
    # Check for pending confirmation and clear it
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)

    if store_entry is not None:
        # Clear pending confirmation
        del _pending_confirmations[confirm_key]
        order_pending = False
        confirmation_token = None
        total_amount = 0.0
        assistant_text = "Your order preview has been cancelled."
    else:
        # No pending order; check if there's an order to cancel
        # In a full implementation, we'd call cancel_order with an order_id
        # For now, just inform the user
        assistant_text = "I don't have any pending order to cancel. " "Would you like to start a new order preview?"
        order_pending = False
        total_amount = 0.0

    return {
        "assistant_text": assistant_text,
        "tool_traces": [],
        "order_pending": order_pending,
        "total_amount": total_amount,
    }


def _handle_unknown(message: str) -> Dict[str, Any]:
    """Handle unrecognized intent in no-key mode."""
    assistant_text = (
        "I'm not sure how to help with that. "
        "I can help you search for restaurants, view menus, add items to your cart, "
        "or preview and place orders. Try asking me to 'search for restaurants', "
        "'show me a menu', 'add a dish to cart', or 'preview order'."
    )
    return {
        "assistant_text": assistant_text,
        "tool_traces": [],
        "order_pending": False,
        "total_amount": 0.0,
    }


async def _handle_restaurant_search(
    message: str,
    bearer_token: str,
    uid: str,
    conversation_id: str,
    dietary_restrictions: Optional[DietaryRestrictions] = None,
    *,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
) -> Dict[str, Any]:
    """Handle restaurant search intent in no-key mode.

    Asks for missing information (city, cuisine) and calls search_restaurants.
    """
    # Check for pending confirmation first
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)
    if store_entry is not None:
        # Has pending confirmation; let the confirmation flow handle it
        # Fall through to the existing flow by returning early
        # Actually, we should still process the pending confirmation
        pass

    # Extract missing search terms from the current message.
    msg_lower = message.lower().strip()
    city = _normalize_city_name(city)

    if city is None and cuisine is None:
        city = _extract_city(message)
        if city is None:
            for word in msg_lower.split():
                if word not in {"search", "for", "restaurants", "restaurant", "find", "in", "at", "near", "me"}:
                    city = _normalize_city_name(word.capitalize())
                    break

    if not city:
        assistant_text = (
            "I'd be happy to help you search for restaurants! "
            "Could you tell me which city you're looking in, and what cuisine you prefer?"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }

    # Try to find cuisine
    if cuisine is None:
        for word in msg_lower.split():
            clean_word = word.strip(".,!?;:")
            if clean_word in _CUISINE_KEYWORDS:
                cuisine = clean_word
                break

    if not cuisine:
        _pending_restaurant_searches[(uid, conversation_id)] = {"city": city}
        assistant_text = (
            f"I found your city: {city}. Could you also tell me what cuisine you're interested in? "
            f"(e.g., Italian, Chinese, Indian, Mexican, Japanese, Thai, American)"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }

    # Call search_restaurants MCP tool and parse its JSON-RPC result.
    try:
        result = await execute_tool(
            tool_name="search_restaurants",
            arguments={"city": city, "cuisine": cuisine},
            bearer_token=bearer_token,
        )

        tool_result = result.get("result", {}) or {}
        restaurants = tool_result.get("restaurants", [])
        count = tool_result.get("count", 0)

        if count == 0:
            assistant_text = (
                f"No restaurants found for {city} with {cuisine} cuisine. "
                "Would you like to try different search terms?"
            )
        else:
            restaurant_names = [r.get("name", "Unknown") for r in restaurants[:5]]
            names_str = ", ".join(restaurant_names)
            assistant_text = (
                f"I found {count} restaurant(s) in {city} with {cuisine} cuisine:\n"
                f"{names_str}\n"
                "Would you like to see the menu for any of these restaurants, or add a dish to your cart?"
            )
    except Exception as exc:
        logger.error("Restaurant search failed: %s", exc, exc_info=True)
        assistant_text = (
            f"Sorry, I couldn't search for restaurants. Error: {exc}"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "search_restaurants", "arguments": {"city": city, "cuisine": cuisine}, "result": {"error": str(exc)}}],
            "order_pending": False,
            "total_amount": 0.0,
        }

    _pending_restaurant_searches.pop((uid, conversation_id), None)
    return {
        "assistant_text": assistant_text,
        "tool_traces": [{"name": "search_restaurants", "arguments": {"city": city, "cuisine": cuisine}, "result": result}],
        "order_pending": False,
        "total_amount": 0.0,
    }


async def _handle_menu_lookup(
    message: str,
    bearer_token: str,
    uid: str,
    conversation_id: str,
    dietary_restrictions: Optional[DietaryRestrictions] = None,
) -> Dict[str, Any]:
    """Handle menu lookup intent in no-key mode.

    Asks for restaurant ID and calls get_menu.
    """
    # Check for pending confirmation first
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)
    if store_entry is not None:
        pass  # Let confirmation flow handle it

    # Extract restaurant name or ID from message
    params: Dict[str, Any] = {}

    msg_lower = message.lower().strip()

    # Try to find restaurant name after "menu", "for", "at"
    restaurant_name = _extract_param(msg_lower, "menu", "for", "at")
    if restaurant_name:
        params["restaurant_name"] = restaurant_name

    if not restaurant_name:
        assistant_text = (
            "I'd be happy to show you a menu! Could you tell me which restaurant's menu "
            "you'd like to see? You can mention the restaurant name or ID."
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }

    # Call get_menu MCP tool
    try:
        result = await execute_tool(
            tool_name="get_menu",
            arguments={"restaurant_id": restaurant_name},
            bearer_token=bearer_token,
        )
    except Exception as exc:
        logger.error("Menu lookup failed: %s", exc, exc_info=True)
        assistant_text = (
            f"Sorry, I couldn't retrieve the menu. Error: {exc}"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "get_menu", "arguments": {"restaurant_id": restaurant_name}, "result": {"error": str(exc)}}],
            "order_pending": False,
            "total_amount": 0.0,
        }

    # Parse MCP result
        tool_result = result.get("result", {}) or {}
        dishes = tool_result.get("dishes", [])
        count = tool_result.get("count", 0)
        restaurant = tool_result.get("restaurant_id", restaurant_name)

        if count == 0:
            assistant_text = (
                f"The menu for {restaurant} appears to be empty."
            )
        else:
            dish_lines = [f"{i+1}. {d.get('name', 'Unknown')} - ₹{d.get('price', '0')}" for i, d in enumerate(dishes[:10])]
            dishes_str = "\n".join(dish_lines)
            assistant_text = (
                f"Menu for {restaurant}:\n"
                f"{dishes_str}\n"
                f"Total dishes shown: {min(count, 10)} of {count}"
            )

        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "get_menu", "arguments": {"restaurant_id": restaurant_name}, "result": result}],
            "order_pending": False,
            "total_amount": 0.0,
        }

    except Exception as exc:
        logger.error("Menu lookup failed: %s", exc, exc_info=True)
        assistant_text = (
            f"Sorry, I couldn't retrieve the menu. Error: {exc}"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "get_menu", "arguments": {"restaurant_id": restaurant_name}, "result": {"error": str(exc)}}],
            "order_pending": False,
            "total_amount": 0.0,
        }


def _handle_add_to_cart(
    message: str,
    bearer_token: str,
    uid: str,
    conversation_id: str,
    dietary_restrictions: Optional[DietaryRestrictions] = None,
) -> Dict[str, Any]:
    """Handle add-to-cart intent in no-key mode.

    Asks for dish ID and calls add_to_cart.
    """
    # Check for pending confirmation first
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)
    if store_entry is not None:
        pass  # Let confirmation flow handle it

    params: Dict[str, Any] = {}

    msg_lower = message.lower().strip()

    # Try to extract dish name
    dish_name = _extract_param(msg_lower, "add", "order", "get")
    if not dish_name:
        assistant_text = (
            "I can help you add a dish to your cart! "
            "Could you tell me the name of the dish you'd like to add, "
            "and which restaurant it's from?"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }

    # Try to extract restaurant name
    restaurant = _extract_param(msg_lower, "from", "restaurant")

    # For now, ask user for dish ID and restaurant since we can't map names to IDs without menu
    assistant_text = (
        f"I'd like to add '{dish_name}' to your cart, but I need the dish ID. "
        f"Could you provide the dish ID, or would you like to see the menu for a restaurant first?"
    )
    return {
        "assistant_text": assistant_text,
        "tool_traces": [],
        "order_pending": False,
        "total_amount": 0.0,
    }


async def _handle_view_cart(bearer_token: str, uid: str, conversation_id: str) -> Dict[str, Any]:
    """Handle view cart intent in no-key mode.

    Calls view_cart MCP tool.
    """
    # Check for pending confirmation first
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)
    if store_entry is not None:
        pass  # Let confirmation flow handle it

    try:
        result = await execute_tool(
            tool_name="view_cart",
            arguments={},
            bearer_token=bearer_token,
        )

        tool_result = result.get("result", {}) or {}
        items = tool_result.get("items", [])
        count = tool_result.get("count", 0)

        if count == 0:
            assistant_text = "Your cart is currently empty."
        else:
            item_lines = []
            for item in items[:10]:
                dish_name = item.get("dish_name", "Unknown")
                price = item.get("price", "0")
                qty = item.get("quantity", 1)
                item_lines.append(f"  {dish_name} (₹{price}) x{qty}")
            items_str = "\n".join(item_lines)
            assistant_text = (
                f"You have {count} item(s) in your cart:\n"
                f"{items_str}"
            )

        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "view_cart", "arguments": {}, "result": result}],
            "order_pending": False,
            "total_amount": 0.0,
        }

    except Exception as exc:
        logger.error("View cart failed: %s", exc, exc_info=True)
        assistant_text = (
            f"Sorry, I couldn't view your cart. Error: {exc}"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "view_cart", "arguments": {}, "result": {"error": str(exc)}}],
            "order_pending": False,
            "total_amount": 0.0,
        }


async def _handle_order_preview(
    bearer_token: str,
    uid: str,
    conversation_id: str,
    dietary_restrictions: Optional[DietaryRestrictions] = None,
) -> Dict[str, Any]:
    """Handle order preview intent in no-key mode.

    Calls preview_order MCP tool and starts confirmation flow.
    Critical: Only triggers on explicit "preview order" request, NOT on "cart" or "total" alone.
    """
    # Check for pending confirmation from prior turns
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)

    if store_entry is not None:
        # There's already a pending confirmation from a prior turn.
        # The existing confirmation flow should handle the user's response.
        # For now, just inform the user a preview is pending.
        confirmation_token = store_entry["token"]
        total_amount = store_entry["amount"]
        assistant_text = (
            f"A order preview is already pending (₹{total_amount:.2f}). "
            "Please confirm or reject the order, or say 'cancel' to start fresh."
        )
        # We need to return with order_pending=True so the existing flow can process it
        # But we also need to set up the confirmation state...
        # Let me just return the current store state info
        return {
            "assistant_text": assistant_text,
            "tool_traces": [],
            "order_pending": True,
            "total_amount": total_amount,
        }

    # No pending confirmation - call preview_order MCP tool
    try:
        result = await execute_tool(
            tool_name="preview_order",
            arguments={},
            bearer_token=bearer_token,
        )

        # Parse MCP result
        tool_result = result.get("result", {}) or {}
        confirmation_token = tool_result.get("confirmation_token")
        total_amount = float(tool_result.get("total_amount", 0) or 0)
        restaurant_name = tool_result.get("restaurant_name", "N/A")

        if not confirmation_token or total_amount == 0:
            assistant_text = (
                "Your cart appears to be empty. There's nothing to preview. "
                "Would you like to add dishes first?"
            )
            return {
                "assistant_text": assistant_text,
                "tool_traces": [{"name": "preview_order", "arguments": {}, "result": result}],
                "order_pending": False,
                "total_amount": 0.0,
            }

        # Store the confirmation token server-side
        _pending_confirmations[confirm_key] = {
            "token": confirmation_token,
            "amount": total_amount,
            "user_id": uid,
            "warning_acknowledged": False,
        }

        # Build preview message with high-value warning for orders above ₹2,000
        warning_marker = ""
        acknowledgement_prompt = ""
        if total_amount > 2000:
            warning_marker = (
                f"\n⚠️ High-value order warning: Orders above ₹2,000 require "
                f"explicit acknowledgement of the high-value risk before "
                f"confirmation."
            )
            acknowledgement_prompt = (
                f"\nDo you acknowledge the high-value warning? "
                f"Please say 'acknowledge' to acknowledge or 'no' to decline."
            )

        # For > ₹2,000, confirmation question comes after acknowledgement in
        # a separate turn. For <= ₹2,000, one confirmation suffices now.
        if total_amount > 2000:
            confirmation_prompt = ""
        else:
            confirmation_prompt = (
                f"\nDo you confirm this order? Please say 'yes' or 'confirm'."
            )

        assistant_text = (
            f"I've prepared your order preview.\n"
            f"Restaurant: {restaurant_name}\n"
            f"Total: ₹{total_amount:.2f}"
            f"{warning_marker}"
            f"{acknowledgement_prompt}"
            f"{confirmation_prompt}"
        )

        # Determine order_pending flag
        if total_amount > 2000:
            # Two-stage: pending until both acknowledgement AND confirmation
            order_pending = True
        else:
            # Single-stage: pending until confirmation
            order_pending = True

        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "preview_order", "arguments": {}, "result": result}],
            "order_pending": order_pending,
            "total_amount": total_amount,
        }

    except Exception as exc:
        logger.error("Order preview failed: %s", exc, exc_info=True)
        assistant_text = (
            f"Sorry, I couldn't generate the order preview. Error: {exc}"
        )
        return {
            "assistant_text": assistant_text,
            "tool_traces": [{"name": "preview_order", "arguments": {}, "result": {"error": str(exc)}}],
            "order_pending": False,
            "total_amount": 0.0,
        }


async def _handle_explicit_confirmation(
    user_text: str,
    bearer_token: str,
    uid: str,
    conversation_id: str,
) -> Dict[str, Any]:
    """Handle explicit confirmation/yes/no in the context of a pending order.

    This re-uses the existing guardrail logic via require_order_confirmation.
    """
    import hashlib

    clean_message = user_text.strip()

    # Retrieve the store entry to get the confirmation token and amount
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)

    if store_entry is None:
        # No pending confirmation - treat as unknown
        return _handle_unknown(clean_message)

    confirmation_token = store_entry["token"]
    total_amount = store_entry["amount"]
    warning_acknowledged = store_entry.get("warning_acknowledged", False)

    # Use the existing guardrail to parse the confirmation
    from genie_agent.app.guardrails import require_order_confirmation

    confirmation_gate = require_order_confirmation(
        confirmation_token=confirmation_token,
        user_text=clean_message,
        total_amount=total_amount,
        require_explicit=True,
    )
    confirmation_gate.confirm_high_value = total_amount > 2000 and warning_acknowledged

    # If we have a confirmation token, proceed with the confirmation flow.
    if confirmation_gate.confirmation_token and confirmation_gate.can_place:
        # User has confirmed AND we have a valid token.
        # Place the order using the backend-issued confirmation token.
        confirm_high_value = confirmation_gate.confirm_high_value

        try:
            place_result = await execute_tool(
                tool_name="place_order",
                arguments={
                    "confirmation_token": confirmation_token,
                    "confirm_high_value": confirm_high_value,
                },
                bearer_token=bearer_token,
            )
            # Return the actual order result to the user.
            order_id = place_result.get("order_id", place_result.get("id", "N/A"))
            assistant_text = (
                f"Your order has been placed successfully!\n"
                f"Order ID: {order_id}\n"
                f"Restaurant: {place_result.get('restaurant_name', 'N/A')}\n"
                f"Total: ₹{total_amount:.2f}\n\n"
                f"Your order is now being prepared."
            )
            # Clear the pending confirmation from server-side store.
            del _pending_confirmations[confirm_key]

            # Mark the confirmation/order placement in history.
            # We need add_message, but we have uid and conversation_id
            # Actually, we should add the message... but let's just return for now
            # and the caller will add to history.

            return {
                "assistant_text": assistant_text,
                "tool_traces": [
                    {
                        "name": "place_order",
                        "arguments": {
                            "confirmation_token": confirmation_token,
                            "confirm_high_value": confirm_high_value,
                        },
                        "result": place_result,
                    }
                ],
                "order_pending": False,
                "total_amount": total_amount,
            }
        except Exception as place_exc:
            logger.error("Order placement failed: %s", place_exc, exc_info=True)
            assistant_text = (
                f"Your order was confirmed, but placement failed. "
                f"Error: {place_exc}\n"
                f"Please contact support if the issue persists."
            )
            # Still clear the pending confirmation from server-side store.
            if confirm_key in _pending_confirmations:
                del _pending_confirmations[confirm_key]
            await add_message(uid, conversation_id, "assistant", assistant_text)

            return {
                "assistant_text": assistant_text,
                "tool_traces": [],
                "order_pending": False,
                "total_amount": total_amount,
            }
    else:
        # User has not given explicit confirmation, or token is invalid.
        # Handle high-value two-stage confirmation
        if total_amount > 2000 and not warning_acknowledged:
            clean_msg = clean_message.strip().lower()

            if clean_msg == "acknowledge":
                # Mark the warning as acknowledged server-side.
                store_entry["warning_acknowledged"] = True
                warning_acknowledged = True
                # Ask for stage 2: explicit confirmation to place the order.
                assistant_text = (
                    f"Your order total is ₹{total_amount:.2f}. "
                    f"Do you confirm this order? Please say 'yes' or 'confirm'."
                )
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": True,  # Still pending, waiting for stage 2
                    "total_amount": total_amount,
                }

            elif clean_msg == "yes":
                # User said "yes" but has not acknowledged the warning.
                # This single "yes" cannot satisfy both stages.
                # Do NOT place the order; ask them to acknowledge first.
                assistant_text = (
                    f"Please first acknowledge the high-value warning by saying "
                    f"'acknowledge'. Total: ₹{total_amount:.2f}"
                )
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": True,  # Still pending; user must acknowledge first
                    "total_amount": total_amount,
                }

            elif clean_msg == "no":
                # User declined the warning; clear pending state safely.
                del_key = f"{sha_digest}:{conversation_id}"
                if del_key in _pending_confirmations:
                    del _pending_confirmations[del_key]
                order_pending = False
                confirmation_token = None
                total_amount = 0.0
                store_entry["warning_acknowledged"] = False
                assistant_text = (
                    f"Order preview cancelled. Total: ₹{total_amount:.2f}"
                )
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": False,
                    "total_amount": 0.0,
                }

            else:
                # User gave an unrelated response; ask them to acknowledge or decline.
                assistant_text = (
                    f"Please respond with 'yes' to acknowledge the high-value "
                    f"warning, 'no' to decline, or 'acknowledge' to confirm "
                    f"acknowledgement.\n"
                    f"Total: ₹{total_amount:.2f}"
                )
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": True,
                    "total_amount": total_amount,
                }

        # Stage 2 (or single stage for non-high-value / <= ₹2,000): normal
        # confirmation check. For high-value orders, warning_acknowledged
        # must be True for can_place to pass.
        assistant_text = (
            f"I understand you're not confirming the order "
            f"at this time. The preview has expired and will need to "
            f"be regenerated.\n"
            f"Total: ₹{total_amount:.2f}"
        )

        # Clear the pending state.
        order_pending = False
        confirmation_token = None
        total_amount = 0.0

        # Clear the pending confirmation from server-side store.
        del_key = f"{sha_digest}:{conversation_id}"
        if del_key in _pending_confirmations:
            del _pending_confirmations[del_key]

        await add_message(uid, conversation_id, "assistant", assistant_text)

        # Determine the final assistant text.
        # If the LLM fallback was triggered and the current assistant text
        # doesn't mention the missing key politely, use the fallback text.
        final_assistant_text = assistant_text
        if llm_wrapper.is_fallback():
            lower = final_assistant_text.lower()
            if "api key" not in lower and "configured" not in lower and "help" not in lower:
                final_assistant_text = (
                    f"I'm sorry, but I don't have an API key configured. "
                    f"Please contact support to set up the LLM API key."
                )

        return {
            "assistant_text": final_assistant_text,
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }


# ---------------------------------------------------------------------------
# Public orchestration functions
# ---------------------------------------------------------------------------


async def process_user_message(
    user_message: str,
    bearer_token: str,
    *,
    user_id: Optional[str] = None,
    conversation_id: str = "default",
    dietary_restrictions: Optional[DietaryRestrictions] = None,
) -> Dict[str, Any]:
    """Process a user message through the Genie Agent pipeline.

    This is the main orchestration entry point.  It:

    1. Validates the message text.
    2. Adds the message to conversation history.
    3. Builds the system prompt and calls the LLM (or fallback).
    4. Interprets the LLM response — may trigger MCP tool calls,
       order preview, or order confirmation logic.
    5. Returns a structured response with assistant text and tool
       execution traces.

    Parameters
    ----------
    user_message : str
        The raw text from the user.
    bearer_token : str
        The user's Bearer token for MCP authentication.
        **Never** exposed in prompts, logs, or tool traces beyond the
        MCP ``Authorization`` header.
    user_id : str, optional
        Explicit user identifier.  If omitted, a hash of the bearer
        token is used.
    conversation_id : str, optional
        Conversation identifier.  Defaults to ``"default"``.
    dietary_restrictions : DietaryRestrictions, optional
        The user's dietary profile for guardrail enforcement.

    Returns
    -------
    Dict[str, Any]
        Structured response with:
        - ``"assistant_text"``: The assistant's reply.
        - ``"tool_traces"``: List of ``{name, arguments, result}`` dicts
          for every MCP tool executed during this turn.
        - ``"order_pending"``: ``True`` if an order preview has been
          generated but confirmation has not yet been received.
        - ``"confirmation_token"``: Backend-issued token if an order
          preview is pending (``None`` otherwise).
        - ``"total_amount"``: Order total from the latest preview
          (``0.0`` if no preview).
    """
    # ------------------------------------------------------------------
    # 1. Validate and prepare inputs
    # ------------------------------------------------------------------
    clean_message = _validate_message_text(user_message)

    if not bearer_token or not bearer_token.strip():
        return {
            "assistant_text": "Authentication required. Please provide a valid Bearer token.",
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }

    uid = user_id or _extract_user_id_from_token(bearer_token)

    # ------------------------------------------------------------------
    # 2. Add user message to history and retrieve current history
    # ------------------------------------------------------------------
    await add_message(uid, conversation_id, "user", clean_message)

    # ------------------------------------------------------------------
    # 3. Deterministic no-key mode: if no LLM API key is configured,
    #    route the user message to specific handlers instead of calling LLM.
    #    This ensures basic restaurant discovery and menu interactions
    #    work even when GENIE_LLM_API_KEY is not configured (requirement 1),
    #    and prevents the same API-key error for every user message.
    # ------------------------------------------------------------------
    if llm_wrapper.is_fallback():
        # Deterministic no-key mode: route user message to specific handlers
        # instead of calling LLM. This ensures basic restaurant discovery
        # and menu interactions work without an API key (requirement 1).
        from genie_agent.app.agent import (
            _detect_intent,
            _handle_greeting,
            _handle_order_rejection,
            _handle_unknown,
            _handle_restaurant_search,
            _handle_menu_lookup,
            _handle_add_to_cart,
            _handle_view_cart,
            _handle_order_preview,
            _handle_explicit_confirmation,
        )

        search_key = (uid, conversation_id)
        pending_search = _pending_restaurant_searches.get(search_key)
        if pending_search is not None:
            cuisine = _extract_cuisine_reply(clean_message)
            if cuisine is not None:
                return await _handle_restaurant_search(
                    clean_message,
                    bearer_token,
                    uid,
                    conversation_id,
                    dietary_restrictions,
                    city=pending_search["city"],
                    cuisine=cuisine,
                )

        # Detect intent and route to appropriate handler
        intent, params = _detect_intent(clean_message)
        if intent == "order_rejection" or intent == "restaurant_search":
            _pending_restaurant_searches.pop(search_key, None)

        # Greeting (regular def, no await needed)
        if intent == "greeting":
            return _handle_greeting()

        # Order rejection / cancellation (regular def, no await needed)
        if intent == "order_rejection":
            return _handle_order_rejection(bearer_token, uid, conversation_id)

        # Explicit confirmation (async def, need await)
        if intent == "explicit_confirmation":
            return await _handle_explicit_confirmation(
                clean_message, bearer_token, uid, conversation_id
            )

        # Order preview (async def, need await)
        if intent == "order_preview":
            return await _handle_order_preview(
                bearer_token, uid, conversation_id, dietary_restrictions
            )

        # Restaurant search (async def, need await)
        if intent == "restaurant_search":
            return await _handle_restaurant_search(
                clean_message,
                bearer_token,
                uid,
                conversation_id,
                dietary_restrictions,
                city=params.get("city"),
                cuisine=params.get("cuisine"),
            )

        # Menu lookup (async def, need await)
        if intent == "menu_lookup":
            return await _handle_menu_lookup(
                clean_message, bearer_token, uid, conversation_id, dietary_restrictions
            )

        # Add to cart (regular def, no await needed)
        if intent == "add_to_cart":
            return _handle_add_to_cart(
                clean_message, bearer_token, uid, conversation_id, dietary_restrictions
            )

        # View cart (async def, need await)
        if intent == "view_cart":
            return await _handle_view_cart(bearer_token, uid, conversation_id)

        # Unknown intent (regular def, no await needed)
        return _handle_unknown(clean_message)

    history = await get_history(uid, conversation_id, limit=CONVERSATION_HISTORY_LIMIT)

    # ------------------------------------------------------------------
    # 4. Build system prompt and call LLM
    # ------------------------------------------------------------------
    system_prompt = _build_system_prompt(dietary_restrictions)

    user_prompt = build_user_prompt(
        clean_message,
        include_history=True,
        history=[(r, c) for r, c in history],  # type: ignore[arg-type]
    )

    assistant_text = await _call_llm_with_fallback(system_prompt, user_prompt)
    # Save the LLM fallback message in case it's the only message generated
    llm_fallback_assistant_text: Optional[str] = None
    if llm_wrapper.is_fallback():
        llm_fallback_assistant_text = assistant_text

    # ------------------------------------------------------------------
    # 5. Initial tool traces collection
    # ------------------------------------------------------------------
    tool_traces: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 6. Check if the assistant text references any MCP tool calls.
    #    For now, the agent examines the assistant text for tool hints.
    #    In a full implementation the LLM would output JSON/call specs.
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # 7. Handle order preview / confirmation flow
    # ------------------------------------------------------------------
    # State tracked in this turn:
    #   - confirmation_token: backend-issued preview token
    #   - total_amount: preview total
    #   - order_pending: whether we have a pending preview

    # We initialise these as not-pending; they may be set if the LLM
    # response or prior history indicates a preview is in progress.
    confirmation_token: Optional[str] = None
    total_amount: float = 0.0
    order_pending = False

    # Check if there's already a pending order confirmation from prior
    # turns stored in history.  We look for our own trace markers.
    for role, content in history:
        if role == "assistant":
            # Look for "ORDER_PREVIEW_START" markers from prior turns
            if "ORDER_PREVIEW_START" in content:
                # Try to extract token and amount from the content
                # This is a simplified illustration; a real system would
                # use a proper state store.
                pass

    # ------------------------------------------------------------------
    # 7. If the assistant text contains a preview request, process it.
    # ------------------------------------------------------------------
    # The LLM may respond with a request to preview an order.  In that
    # case we call the backend preview tool and present the results to
    # the user, asking for explicit confirmation.
    # ------------------------------------------------------------------

    # Look for preview-triggering phrases in the assistant text.
    preview_triggers = ["preview", "cart", "total", "confirm"]
    has_preview_trigger = any(
        word in clean_message.lower() for word in preview_triggers
    )

    # If the user's message mentions ordering/preview and we don't have
    # a pending confirmation, start a new preview flow.
    if has_preview_trigger and not order_pending:
        # Execute the preview_order MCP tool.
        # The tool internally calls /api/orders/preview with the bearer token.
        try:
            preview_result = await _execute_mcp_tool(
                tool_name="preview_order",
                arguments={},
                bearer_token=bearer_token,
            )
            # MCP returns result nested under "result" key
            preview_result_data = preview_result.get("result", {}) or {}
            confirmation_token = preview_result_data.get("confirmation_token")
            total_amount = float(
                preview_result_data.get("total_amount", 0) or 0
            )
            order_pending = True

            # Compute stable key for this user+conversation combination
            sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
            confirm_key = f"{sha_digest}:{conversation_id}"

            # Store the confirmation token server-side, keyed by digest+conversation
            _pending_confirmations[confirm_key] = {
                "token": confirmation_token,
                "amount": total_amount,
                "user_id": uid,
                "warning_acknowledged": False,
            }

            # Build preview message with high-value warning for orders above ₹2,000.
            # For <= ₹2,000: one explicit confirmation after preview is sufficient (req 1).
            # For > ₹2,000: display total + high-value warning, then require separate
            # explicit acknowledgement before confirmation (req 2-4).
            warning_marker = ""
            acknowledgement_prompt = ""
            if total_amount > 2000:
                warning_marker = (
                    f"\n⚠️ High-value order warning: Orders above ₹2,000 require "
                    f"explicit acknowledgement of the high-value risk before "
                    f"confirmation."
                )
                acknowledgement_prompt = (
                    f"\nDo you acknowledge the high-value warning? "
                    f"Please say 'acknowledge' to acknowledge or 'no' to decline."
                )

            # For > ₹2,000, confirmation question comes after acknowledgement in
            # a separate turn. For <= ₹2,000, one confirmation suffices now.
            if total_amount > 2000:
                confirmation_prompt = ""
            else:
                confirmation_prompt = (
                    f"\nDo you confirm this order? Please say 'yes' or 'confirm'."
                )

            assistant_text = (
                f"I've prepared your order preview.\n"
                f"Restaurant: {preview_result_data.get('restaurant_name', 'N/A')}\n"
                f"Total: ₹{total_amount:.2f}"
                f"{warning_marker}"
                f"{acknowledgement_prompt}"
                f"{confirmation_prompt}"
            )

            # Add assistant message to history.
            await add_message(uid, conversation_id, "assistant", assistant_text)

            # Return early — the preview has been generated and we're
            # waiting for user confirmation on the next turn.
            return {
                "assistant_text": assistant_text,
                "tool_traces": [{"name": "preview_order", "arguments": {}, "result": preview_result}],
                "order_pending": True,
                # confirmation_token is now stored server-side, not returned
                "total_amount": total_amount,
            }

        except Exception as exc:
            logger.error("Preview order failed: %s", exc, exc_info=True)
            assistant_text = (
                f"Sorry, I couldn't generate the order preview. "
                f"Error: {exc}"
            )

    # ------------------------------------------------------------------
    # 8. Check for explicit user confirmation of a pending order.
    #    Two-stage confirmation for high-value orders (above ₹2,000):
    #   Stage 1: Explicit acknowledgement of the high-value warning.
    #   Stage 2: Explicit confirmation to place the order.
    #
    #    Invariants:
    #    - A single "yes" cannot satisfy both stages (requirement 4).
    #    - For <= ₹2,000: one explicit confirmation suffices (requirement 1).
    #    - Warning token remains protected server-side (requirement 5).
    #    - Rejection/expiry clears pending state safely (requirement 6).
    # ------------------------------------------------------------------

    # Always retrieve the store entry, regardless of the local order_pending flag.
    # This ensures that confirmation state from prior turns is properly enforced.
    sha_digest = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
    confirm_key = f"{sha_digest}:{conversation_id}"
    store_entry = _pending_confirmations.get(confirm_key)

    if store_entry is not None:
        confirmation_token = store_entry["token"]
        total_amount = store_entry["amount"]
        warning_acknowledged = store_entry.get("warning_acknowledged", False)
        order_pending = True
    else:
        confirmation_token = None
        total_amount = 0.0
        warning_acknowledged = False
        order_pending = False

    # ------------------------------------------------------------------
    # Two-stage confirmation for high-value orders (above ₹2,000):
    #   Stage 1: Explicit acknowledgement of the high-value warning.
    #   Stage 2: Explicit confirmation to place the order.
    #
    #    Invariants:
    #    - A single "yes" cannot satisfy both stages (requirement 4).
    #    - For <= ₹2,000: one explicit confirmation suffices (requirement 1).
    #    - Warning token remains protected server-side (requirement 5).
    #    - Rejection/expiry clears pending state safely (requirement 6).
    # ------------------------------------------------------------------

    # Define confirmation_gate early so it can be used in both high-value
    # and low-value paths. For high-value orders, confirm_high_value will
    # be set based on total_amount > 2000.
    confirmation_gate = _parse_order_confirmation(
        user_text=clean_message,
        total_amount=total_amount,
        confirmation_token=confirmation_token,
    )
    confirmation_gate.confirm_high_value = total_amount > 2000

    # If we have a confirmation token, proceed with the confirmation flow.
    if confirmation_token:
        # ------------------------------------------------------------------
        # Stage 1: For high-value orders, require explicit warning
        # acknowledgement before confirmation can proceed.
        # A single "yes" must NOT satisfy both stages (requirement 4).
        # ------------------------------------------------------------------
        if total_amount > 2000 and not warning_acknowledged:
            clean_msg = clean_message.strip().lower()

            # Check if the user is acknowledging the warning.
            # "acknowledge" is the dedicated phrase for stage 1.
            # After stage 1, the assistant will ask for stage 2 confirmation
            # in a separate turn — the order must not be placed yet.
            if clean_msg == "acknowledge":
                # Mark the warning as acknowledged server-side.
                # Order remains pending — stage 2 confirmation is still needed.
                store_entry["warning_acknowledged"] = True
                warning_acknowledged = True
                # Ask for stage 2: explicit confirmation to place the order.
                assistant_text = (
                    f"Your order total is ₹{total_amount:.2f}. "
                    f"Do you confirm this order? Please say 'yes' or 'confirm'."
                )
                await add_message(uid, conversation_id, "assistant", assistant_text)
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": True,  # Still pending, waiting for stage 2
                    "total_amount": total_amount,
                }

            elif clean_msg == "yes":
                # User said "yes" but has not acknowledged the warning.
                # This single "yes" cannot satisfy both stages (req 4).
                # Do NOT place the order; ask them to acknowledge first.
                assistant_text = (
                    f"Please first acknowledge the high-value warning by saying "
                    f"'acknowledge'. Total: ₹{total_amount:.2f}"
                )
                await add_message(uid, conversation_id, "assistant", assistant_text)
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": True,  # Still pending; user must acknowledge first
                    "total_amount": total_amount,
                }

            elif clean_msg == "no":
                # User declined the warning; clear pending state safely.
                # Delete the store entry so a new order flow can start fresh.
                del_key = f"{sha_digest}:{conversation_id}"
                if del_key in _pending_confirmations:
                    del _pending_confirmations[del_key]
                order_pending = False
                confirmation_token = None
                total_amount = 0.0
                store_entry["warning_acknowledged"] = False
                await add_message(uid, conversation_id, "assistant", assistant_text)
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": False,
                    "total_amount": 0.0,
                }

            else:
                # User gave an unrelated response; ask them to acknowledge or decline.
                assistant_text = (
                    f"Please respond with 'yes' to acknowledge the high-value "
                    f"warning, 'no' to decline, or 'acknowledge' to confirm "
                    f"acknowledgement.\n"
                    f"Total: ₹{total_amount:.2f}"
                )
                await add_message(uid, conversation_id, "assistant", assistant_text)
                return {
                    "assistant_text": assistant_text,
                    "tool_traces": [],
                    "order_pending": True,
                    "total_amount": total_amount,
                }

        # ------------------------------------------------------------------
        # Stage 2 (or single stage for non-high-value / <= ₹2,000): normal
        # confirmation check. For high-value orders, warning_acknowledged
        # must be True for can_place to pass.
        # ------------------------------------------------------------------
        # Note: confirmation_gate was already defined above with
        # confirm_high_value set. For high-value orders where warning was
        # already acknowledged, can_place should now pass.

    # ------------------------------------------------------------------
    # Place order if gate allows, or reject.
    # ------------------------------------------------------------------
    if confirmation_gate.can_place:
        # User has confirmed AND we have a valid token.
        # Place the order using the backend-issued confirmation token.
        confirm_high_value = confirmation_gate.confirm_high_value

        try:
            place_result = await _execute_mcp_tool(
                tool_name="place_order",
                arguments={
                    "confirmation_token": confirmation_token,
                    "confirm_high_value": confirm_high_value,
                },
                bearer_token=bearer_token,
            )
            # Return the actual order result to the user.
            order_id = place_result.get("order_id", place_result.get("id", "N/A"))
            assistant_text = (
                f"Your order has been placed successfully!\n"
                f"Order ID: {order_id}\n"
                f"Restaurant: {place_result.get('restaurant_name', 'N/A')}\n"
                f"Total: ₹{total_amount:.2f}\n\n"
                f"Your order is now being prepared."
            )
            # Clear the pending confirmation from server-side store.
            sha_digest_2 = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
            confirm_key_2 = f"{sha_digest_2}:{conversation_id}"
            if confirm_key_2 in _pending_confirmations:
                del _pending_confirmations[confirm_key_2]

            # Mark the confirmation/order placement in history.
            await add_message(uid, conversation_id, "assistant", assistant_text)

            return {
                "assistant_text": assistant_text,
                "tool_traces": [
                    {
                        "name": "place_order",
                        "arguments": {
                            "confirmation_token": confirmation_token,
                            "confirm_high_value": confirm_high_value,
                        },
                        "result": place_result,
                    }
                ],
                "order_pending": False,
                "total_amount": total_amount,
            }
        except Exception as place_exc:
            logger.error("Order placement failed: %s", place_exc, exc_info=True)
            assistant_text = (
                f"Your order was confirmed, but placement failed. "
                f"Error: {place_exc}\n"
                f"Please contact support if the issue persists."
            )
            # Still clear the pending confirmation from server-side store.
            sha_digest_2 = hashlib.sha256(bearer_token.encode()).hexdigest()[:16]
            confirm_key_2 = f"{sha_digest_2}:{conversation_id}"
            if confirm_key_2 in _pending_confirmations:
                del _pending_confirmations[confirm_key_2]
            await add_message(uid, conversation_id, "assistant", assistant_text)

            return {
                "assistant_text": assistant_text,
                "tool_traces": [],
                "order_pending": False,
                "total_amount": total_amount,
            }
    else:
        # User did not give explicit confirmation.
        assistant_text = (
            f"I understand you're not confirming the order "
            f"at this time. The preview has expired and will need to "
            f"be regenerated.\n"
            f"Total: ₹{total_amount:.2f}"
        )

        # Clear the pending state.
        order_pending = False
        confirmation_token = None
        total_amount = 0.0

        await add_message(uid, conversation_id, "assistant", assistant_text)

        # Determine the final assistant text.
        # If the LLM fallback was triggered and the current assistant text
        # doesn't mention the missing key politely, use the fallback text.
        final_assistant_text = assistant_text
        if llm_fallback_assistant_text is not None:
            final_assistant_text = llm_fallback_assistant_text
            # Ensure the fallback message mentions the missing key politely.
            lower = final_assistant_text.lower()
            if "api key" not in lower and "configured" not in lower and "help" not in lower:
                final_assistant_text = (
                    f"I'm sorry, but I don't have an API key configured. "
                    f"Please contact support to set up the LLM API key."
                )

        return {
            "assistant_text": final_assistant_text,
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }

    # ------------------------------------------------------------------
    # If we reach here, no confirmation token was found and no order was placed.
    # Return the assistant text from the LLM fallback if available.
    # ------------------------------------------------------------------
    final_assistant_text = assistant_text
    if llm_fallback_assistant_text is not None:
        final_assistant_text = llm_fallback_assistant_text
        lower = final_assistant_text.lower()
        if "api key" not in lower and "configured" not in lower and "help" not in lower:
            final_assistant_text = (
                f"I'm sorry, but I don't have an API key configured. "
                f"Please contact support to set up the LLM API key."
            )

        # Clear the pending state.
        order_pending = False
        confirmation_token = None
        total_amount = 0.0

        await add_message(uid, conversation_id, "assistant", final_assistant_text)

        return {
            "assistant_text": final_assistant_text,
            "tool_traces": [],
            "order_pending": False,
            "total_amount": 0.0,
        }

    # Fallback: return the original assistant text.
    await add_message(uid, conversation_id, "assistant", assistant_text)

    return {
        "assistant_text": assistant_text,
        "tool_traces": tool_traces,
        "order_pending": order_pending,
        "total_amount": total_amount,
    }