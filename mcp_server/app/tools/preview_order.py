from app.tools.client import BackendClient


async def preview_order() -> dict:
    """Preview the authenticated user's cart before ordering.

    Authentication is handled by the MCP server wrapper; the user's
    Bearer token is extracted from the request context and passed
    internally to the backend client.
    """

    client = BackendClient()

    return await client.post(
        "/api/orders/preview",
        authenticated=True,
    )
