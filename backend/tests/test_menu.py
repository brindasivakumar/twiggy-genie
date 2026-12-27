import pytest
from fastapi.testclient import TestClient


def test_get_menu_valid_restaurant(db_session, client):
    """Test getting menu for a valid restaurant."""
    from app.models import Restaurant

    # Add a restaurant
    restaurant = Restaurant(
        id="r1",
        name="Spice Garden",
        city="Chennai",
        cuisine="South Indian",
        description="Authentic South Indian cuisine",
        latitude=13.0827,
        longitude=80.2707,
        rating=4.5,
        open_hours="12:00 - 23:00",
        is_open=True,
        price_band=3,
    )
    db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/r1/menu")
    assert response.status_code == 200
    dishes = response.json()
    assert isinstance(dishes, list)


def test_get_menu_invalid_restaurant(db_session, client):
    """Test getting menu for a non-existent restaurant returns 404."""
    response = client.get("/api/restaurants/nonexistent-id/menu")
    assert response.status_code == 404
    assert "Restaurant not found" in response.json()["detail"]


def test_get_menu_restaurant_closed(db_session, client):
    """Test getting menu for a closed restaurant."""
    from app.models import Restaurant

    # Add a closed restaurant
    restaurant = Restaurant(
        id="r3",
        name="Sushi Palace",
        city="Mumbai",
        cuisine="Japanese",
        description="Japanese sushi and sashimi",
        latitude=19.0760,
        longitude=72.8777,
        rating=4.8,
        open_hours="11:00 - 22:00",
        is_open=False,
        price_band=5,
    )
    db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/r3/menu")
    # May return 404 or 200 with empty list depending on implementation
    assert response.status_code in (200, 404)
