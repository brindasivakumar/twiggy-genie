from app.tools.client import BackendClient


async def get_menu(restaurant_id: str) -> dict:
    """Retrieve the menu for a restaurant."""

    if not restaurant_id or not restaurant_id.strip():
        raise ValueError("Restaurant ID is required.")

    client = BackendClient()

    dishes = await client.get(
        f"/api/restaurants/{restaurant_id.strip()}/menu"
    )

    return {
        "restaurant_id": restaurant_id,
        "count": len(dishes),
        "dishes": dishes,
    }
