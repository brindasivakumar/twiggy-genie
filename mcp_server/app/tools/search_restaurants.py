from app.tools.client import BackendClient


async def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    is_open: bool | None = None,
) -> dict:
    """Search restaurants using available filters."""

    client = BackendClient()

    params = {
        key: value
        for key, value in {
            "city": city,
            "cuisine": cuisine,
            "min_rating": min_rating,
            "is_open": is_open,
        }.items()
        if value is not None
    }

    restaurants = await client.get(
        "/api/restaurants/",
        params=params,
    )

    return {
        "count": len(restaurants),
        "restaurants": restaurants,
    }
