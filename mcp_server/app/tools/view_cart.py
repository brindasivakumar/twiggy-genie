from app.tools.client import BackendClient


async def view_cart() -> dict:
    """View the authenticated user's current cart.

    Authentication is handled by the MCP server wrapper; the user's
    Bearer token is extracted from the request context and passed
    internally to the backend client.
    """

    client = BackendClient()

    return await client.get(
        "/api/cart/",
        authenticated=True,
    )
