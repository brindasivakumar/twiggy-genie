from app.tools.client import BackendClient


async def track_order(
    order_id: int,
) -> dict:
    """Track an order belonging to the authenticated user.

    Authentication is handled by the MCP server wrapper; the user's
    Bearer token is extracted from the request context and passed
    internally to the backend client.
    """

    if order_id <= 0:
        raise ValueError("A valid order ID is required.")

    client = BackendClient()

    return await client.get(
        f"/api/orders/{order_id}",
        authenticated=True,
    )
