from app.tools.client import BackendClient


async def add_to_cart(
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a dish to the authenticated user's cart.

    Authentication is handled by the MCP server wrapper; the user's
    Bearer token is extracted from the request context and passed
    internally to the backend client.
    """

    if not dish_id or not dish_id.strip():
        raise ValueError("Dish ID is required.")

    if not 1 <= quantity <= 50:
        raise ValueError("Quantity must be between 1 and 50.")

    client = BackendClient()

    return await client.post(
        "/api/cart/items",
        json={
            "dish_id": dish_id.strip(),
            "quantity": quantity,
        },
        authenticated=True,
    )
