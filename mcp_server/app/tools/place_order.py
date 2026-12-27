from app.tools.client import BackendClient


async def place_order(
    confirmation_token: str,
    confirm_high_value: bool = False,
) -> dict:
    """Place an order using a valid backend-issued preview token.

    Authentication is handled by the MCP server wrapper; the user's
    Bearer token is extracted from the request context and passed
    internally to the backend client.  The confirmation token and
    high-value flag are supplied explicitly by the user after the
    order preview.
    """

    if not confirmation_token or not confirmation_token.strip():
        raise ValueError(
            "A valid order preview confirmation token is required."
        )

    client = BackendClient()

    return await client.post(
        "/api/orders/place",
        json={
            "confirmation_token": confirmation_token,
            "confirm_high_value": confirm_high_value,
        },
        authenticated=True,
    )
