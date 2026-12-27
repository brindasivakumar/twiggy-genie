from mcp.server.fastmcp import FastMCP, Context

from app.config import MCP_SERVER_NAME, MCP_HOST, MCP_PORT
from app.auth import get_bearer_token
from app.tools.client import BackendClient

from app.tools.search_restaurants import search_restaurants as search_impl
from app.tools.get_menu import get_menu as menu_impl
from app.tools.add_to_cart import add_to_cart as add_impl
from app.tools.view_cart import view_cart as cart_impl
from app.tools.preview_order import preview_order as preview_impl
from app.tools.place_order import place_order as place_impl
from app.tools.track_order import track_order as track_impl
from app.tools.cancel_order import cancel_order as cancel_impl


mcp = FastMCP(
    name=MCP_SERVER_NAME,
    host=MCP_HOST,
    port=MCP_PORT,
    streamable_http_path="/mcp",
    stateless_http=True,
)


@mcp.tool()
async def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    is_open: bool | None = None,
) -> dict:
    """Search restaurants by city, cuisine, rating and open status."""
    return await search_impl(
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        is_open=is_open,
    )


@mcp.tool()
async def get_menu(restaurant_id: str) -> dict:
    """Get the menu and dishes for a restaurant."""
    return await menu_impl(restaurant_id)


@mcp.tool()
async def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    ctx: Context = None,
) -> dict:
    """Add a dish to the authenticated user's cart."""
    token = get_bearer_token(ctx)
    return await add_impl(BackendClient.with_token(token), dish_id, quantity)


@mcp.tool()
async def view_cart(ctx: Context = None) -> dict:
    """View the authenticated user's current cart."""
    token = get_bearer_token(ctx)
    return await cart_impl(BackendClient.with_token(token))


@mcp.tool()
async def preview_order(ctx: Context = None) -> dict:
    """Preview the cart and calculate the order total before confirmation."""
    token = get_bearer_token(ctx)
    return await preview_impl(BackendClient.with_token(token))


@mcp.tool()
async def place_order(
    confirmation_token: str,
    confirm_high_value: bool = False,
    ctx: Context = None,
) -> dict:
    """Place an order using a valid, unexpired backend-issued preview token."""
    token = get_bearer_token(ctx)
    return await place_impl(BackendClient.with_token(token), confirmation_token, confirm_high_value)


@mcp.tool()
async def track_order(
    order_id: int,
    ctx: Context = None,
) -> dict:
    """Track an order belonging to the authenticated user."""
    token = get_bearer_token(ctx)
    return await track_impl(BackendClient.with_token(token), order_id)


@mcp.tool()
async def cancel_order(
    order_id: int,
    ctx: Context = None,
) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""
    token = get_bearer_token(ctx)
    return await cancel_impl(BackendClient.with_token(token), order_id)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
