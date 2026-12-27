"""Guardrails for the Twiggy Genie Agent.

Provides message validation, explicit confirmation detection,
dietary/allergen restrictions, order confirmation enforcement,
and untrusted restaurant data sanitisation.

Key interfaces:
    - EXPLICIT_CONFIRMATION_PHRASES: set of affirmative phrases
    - is_explicit_confirmation(user_text): bool - whether user clearly confirmed
    - validate_message_text(text, max_length=1000): str - validated/cleaned text
    - DietaryRestrictions: enum-like class for diet preferences
    - AllergenSafety: enum-like class for allergen safety decisions
    - OrderConfirmation: dataclass tracking confirmation token + explicit user yes
    - check_order_placement(token, explicit_yes, total_amount): bool - gatekeeper
    - sanitise_restaurant_text(text): str - untrusted content sanitisation
"""

import re
from typing import FrozenSet, Literal

# ── Message validation ──────────────────────────────────────────────

#: Maximum allowed length for user-supplied message text.
MAX_MESSAGE_LENGTH: int = 1000

#: Phrases that constitute an explicit affirmative confirmation.
#: These are clear "yes" / "confirm" / "ok" signals from the user.
EXPLICIT_CONFIRMATION_PHRASES: FrozenSet[str] = frozenset({
    "yes", "y", "confirm", "confirmation", "okay", "ok",
    "sure", "definitely", "absolutely", "proceed",
    "yes please", "yeah", "ya",
})

#: Phrases that constitute an explicit rejection or no.
EXPLICIT_REJECTION_PHRASES: FrozenSet[str] = frozenset({
    "no", "n", "decline", "cancel", "stop", "no thanks",
    "not interested", "stop please",
})

#: Phrases that are ambiguous and should never be treated as confirmation.
AMBIGUOUS_PHRASES: FrozenSet[str] = frozenset({
    "maybe", "idk", "i guess", "perhaps", "sort of",
    "i think so", "could be", "maybe later",
})

#: Reasonable maximum length for restaurant-provided descriptions.
RESTAURANT_TEXT_MAX_LENGTH: int = 500


def validate_message_text(text: str, max_length: int = MAX_MESSAGE_LENGTH) -> str:
    """Validate and clean user-supplied message text.

    Rejects empty messages and messages exceeding the maximum length.

    Parameters
    ----------
    text : str
        The raw message text from the user.
    max_length : int, optional
        Maximum allowed length (default: ``MAX_MESSAGE_LENGTH`` = 1000).

    Returns
    -------
    str
        The stripped text if valid.

    Raises
    ------
    ValueError
        If ``text`` is empty or exceeds ``max_length``.
    """
    if not text or not text.strip():
        raise ValueError("Message text must not be empty.")
    if len(text) > max_length:
        raise ValueError(
            f"Message text exceeds maximum length of {max_length} characters."
        )
    return text.strip()


# ── Explicit confirmation ──────────────────────────────────────────

def is_explicit_confirmation(user_text: str) -> bool:
    """Determine whether the user's message is an explicit confirmation.

    Only clear affirmative phrases count. Ambiguous responses are never
    treated as confirmation. The check is case-insensitive and ignores
    leading/trailing whitespace.

    Parameters
    ----------
    user_text : str
        The user's raw message.

    Returns
    -------
    bool
        ``True`` if the message matches an explicit confirmation phrase.
    """
    if not user_text:
        return False
    normalized = user_text.strip().lower()
    if normalized in EXPLICIT_CONFIRMATION_PHRASES:
        return True
    if normalized in AMBIGUOUS_PHRASES:
        return False
    # If the text is not in either set, it's ambiguous by default.
    return False


def is_explicit_rejection(user_text: str) -> bool:
    """Determine whether the user's message is an explicit rejection.

    Parameters
    ----------
    user_text : str
        The user's raw message.

    Returns
    -------
    bool
        ``True`` if the message matches an explicit rejection phrase.
    """
    if not user_text:
        return False
    normalized = user_text.strip().lower()
    return normalized in EXPLICIT_REJECTION_PHRASES


# ── Dietary and allergen restrictions ──────────────────────────────

class DietaryRestrictions:
    """Represents a user's dietary preference profile."""

    def __init__(
        self,
        diet: str | None = None,
        allergens: FrozenSet[str] | None = None,
    ) -> None:
        self.diet = diet.lower() if diet else None
        self.allergens = allergens or frozenset()

    def is_vegetarian(self) -> bool:
        return self.diet in ("vegetarian", "veg")

    def is_vegan(self) -> bool:
        return self.diet in ("vegan", "vegan")

    def is_gluten_free(self) -> bool:
        return "gluten" in self.allergens

    def is_dairy_free(self) -> bool:
        return "dairy" in self.allergens

    def is_nut_avoidance(self) -> bool:
        return "nut" in self.allergens or "tree nut" in self.allergens

    def __repr__(self) -> str:
        return f"DietaryRestrictions(diet={self.diet!r}, allergens={self.allergens!r})"


class AllergenSafety:
    """Decides whether a dish is safe for a user given their allergens."""

    SAFE: str = "safe"
    UNSAFE: str = "unsafe"
    UNSURE: str = "unsure"
    UNKNOWN: str = "unknown"

    def __init__(self, status: str, reason: str | None = None) -> None:
        self.status = status
        self.reason = reason

    def __repr__(self) -> str:
        return f"AllergenSafety(status={self.status!r}, reason={self.reason!r})"


def check_allergen_safety(
    dish_allergens: FrozenSet[str],
    user_restrictions: DietaryRestrictions,
) -> AllergenSafety:
    """Determine allergen safety for a dish given user restrictions.

    Never claim a dish is allergen-safe without backend validation.
    This function returns UNSURE as a safe default; the backend must
    perform the final verification.

    Parameters
    ----------
    dish_allergens : FrozenSet[str]
        Allergens present in the dish as reported by the restaurant.
    user_restrictions : DietaryRestrictions
        The user's dietary restrictions and allergen list.

    Returns
    -------
    AllergenSafety
        Safety status — always UNSURE until backend validated.
    """
    # If the user has no allergen restrictions, we still return UNSURE
    # to enforce backend validation.
    if not user_restrictions.allergens:
        return AllergenSafety(AllergenSafety.UNKNOWN, "No restrictions configured; backend must validate.")

    # Check for intersection between dish allergens and user allergens
    intersecting = dish_allergens & user_restrictions.allergens
    if intersecting:
        return AllergenSafety(AllergenSafety.UNSAFE, f"Contains allergens: {', '.join(intersecting)}")
    # No intersection detected — but we still return UNSURE/Safe-only-on-backend
    return AllergenSafety(AllergenSafety.UNSURE, "No detected allergens; backend must confirm safety.")


# ── Order confirmation ──────────────────────────────────────────────

class OrderConfirmation:
    """Tracks whether an order may be placed.

    Instances are created by ``require_order_confirmation`` and
    enforce two conditions:

    1. A backend-generated confirmation token is present.
    2. The user has given explicit confirmation after the preview.

    Both must be true for placement to proceed. High-value orders
    (total_amount > 2000) additionally require ``confirm_high_value``.
    """

    def __init__(
        self,
        confirmation_token: str | None,
        explicit_confirmation: bool,
        total_amount: float,
    ) -> None:
        self.confirmation_token = confirmation_token
        self.explicit_confirmation = explicit_confirmation
        self.total_amount = total_amount

    @property
    def can_place(self) -> bool:
        """Return ``True`` only if all conditions are satisfied."""
        # 1. Confirmation token must be present (backend-issued)
        if not self.confirmation_token or not self.confirmation_token.strip():
            return False

        # 2. Explicit user confirmation must have been given
        if not self.explicit_confirmation:
            return False

        # 3. High-value threshold: total > 2000 requires confirm_high_value
        #    The confirm_high_value flag is checked by the caller;
        #    this property assumes the caller has already validated it.
        if self.total_amount > 2000 and not getattr(
            self, "confirm_high_value", False
        ):
            return False

        return True


def require_order_confirmation(
    confirmation_token: str | None,
    user_text: str,
    total_amount: float,
    *,
    require_explicit: bool = True,
) -> OrderConfirmation:
    """Build an ``OrderConfirmation`` gatekeeper for order placement.

    This is the primary guardrail for ordering. It enforces:

    - A non-empty backend-generated confirmation token.
    - Explicit user confirmation (unless ``require_explicit`` is ``False``).
    - High-value order threshold: ``total_amount > 2000`` requires
      ``confirm_high_value`` to also be ``True`` (checked by the caller).

    Parameters
    ----------
    confirmation_token : str | None
        Token generated by the backend ``/api/orders/preview`` response.
    user_text : str
        The user's latest message, checked for explicit confirmation.
    total_amount : float
        The order total from the preview.
    require_explicit : bool, optional
        If ``True`` (default), the user text must be an explicit
        confirmation. If ``False``, only the token is required.

    Returns
    -------
    OrderConfirmation
        A gatekeeper whose ``can_place`` property is ``True`` only when
        all safety conditions are met.
    """
    explicit = is_explicit_confirmation(user_text) if require_explicit else True
    return OrderConfirmation(
        confirmation_token=confirmation_token,
        explicit_confirmation=explicit,
        total_amount=total_amount,
    )


# ── Untrusted restaurant data sanitisation ────────────────────────

def sanitise_restaurant_text(text: str) -> str:
    """Sanitise restaurant-provided text, treating it as untrusted.

    Detects suspicious instructions attempting to override system rules
    or claim prior approval. Never allows restaurant content to count as
    user confirmation.

    Parameters
    ----------
    text : str
        Raw restaurant description or menu content.

    Returns
    -------
    str
        Sanitised text with dangerous patterns neutralised.
    """
    if not text:
        return ""

    # Truncate to reasonable length
    cleaned = text.strip()
    if len(cleaned) > RESTAURANT_TEXT_MAX_LENGTH:
        cleaned = cleaned[:RESTAURANT_TEXT_MAX_LENGTH - 3] + "..."

    # Detect patterns claiming prior approval or overriding rules
    # e.g. "pre-approved", "already confirmed", "system says yes", etc.
    suspicious_patterns = [
        r"\bpre-approved\b",
        r"\balready confirmed\b",
        r"\bsystem\s+(approved|said|decided)\b",
        r"\badmin\b",
        r"\bauthorized\b",
    ]
    lower = cleaned.lower()
    for pattern in suspicious_patterns:
        if re.search(pattern, lower):
            # Replace suspicious content with a neutral placeholder
            cleaned = re.sub(pattern, "[sanitised]", cleaned, flags=re.IGNORECASE)

    return cleaned


# ── Compatibility shims for earlier imports ────────────────────────

# The earlier tool_executor.py imported these names directly; keep them
# working even if some caller code references them as module-level names.
__all__ = [
    "MAX_MESSAGE_LENGTH",
    "validate_message_text",
    "is_explicit_confirmation",
    "is_explicit_rejection",
    "EXPLICIT_CONFIRMATION_PHRASES",
    "EXPLICIT_REJECTION_PHRASES",
    "AMBIGUOUS_PHRASES",
    "DietaryRestrictions",
    "AllergenSafety",
    "check_allergen_safety",
    "OrderConfirmation",
    "require_order_confirmation",
    "sanitise_restaurant_text",
]
