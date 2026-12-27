import pytest
from fastapi.testclient import TestClient


def test_list_restaurants(db_session, client):
    """Test listing all restaurants."""
    # Seed restaurants inline
    from app.models import Restaurant
    from app.services.auth_service import create_user, login_user

    # Create a user first (needed for authenticated tests but we use unauthenticated client)
    user = create_user(
        db=db_session,
        name="Test User",
        email="test@test.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )

    # Now add restaurants
    restaurants_data = [
        {
            "id": "r1",
            "name": "Spice Garden",
            "city": "Chennai",
            "cuisine": "South Indian",
            "description": "Authentic South Indian cuisine",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "rating": 4.5,
            "open_hours": "12:00 - 23:00",
            "is_open": True,
            "price_band": 3,
        },
        {
            "id": "r2",
            "name": "North Spice",
            "city": "Delhi",
            "cuisine": "North Indian",
            "description": "North Indian dishes",
            "latitude": 28.6139,
            "longitude": 77.2090,
            "rating": 4.2,
            "open_hours": "13:00 - 23:30",
            "is_open": True,
            "price_band": 2,
        },
        {
            "id": "r3",
            "name": "Sushi Palace",
            "city": "Mumbai",
            "cuisine": "Japanese",
            "description": "Japanese sushi and sashimi",
            "latitude": 19.0760,
            "longitude": 72.8777,
            "rating": 4.8,
            "open_hours": "11:00 - 22:00",
            "is_open": False,
            "price_band": 5,
        },
    ]

    for rd in restaurants_data:
        restaurant = Restaurant(
            id=rd["id"],
            name=rd["name"],
            city=rd["city"],
            cuisine=rd["cuisine"],
            description=rd["description"],
            latitude=rd["latitude"],
            longitude=rd["longitude"],
            rating=rd["rating"],
            open_hours=rd["open_hours"],
            is_open=rd["is_open"],
            price_band=rd["price_band"],
        )
        db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_list_restaurants_by_city(db_session, client):
    """Test filtering restaurants by city."""
    restaurants_data = [
        {
            "id": "r1",
            "name": "Spice Garden",
            "city": "Chennai",
            "cuisine": "South Indian",
            "description": "Authentic South Indian cuisine",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "rating": 4.5,
            "open_hours": "12:00 - 23:00",
            "is_open": True,
            "price_band": 3,
        },
    ]
    from app.models import Restaurant

    for rd in restaurants_data:
        restaurant = Restaurant(
            id=rd["id"],
            name=rd["name"],
            city=rd["city"],
            cuisine=rd["cuisine"],
            description=rd["description"],
            latitude=rd["latitude"],
            longitude=rd["longitude"],
            rating=rd["rating"],
            open_hours=rd["open_hours"],
            is_open=rd["is_open"],
            price_band=rd["price_band"],
        )
        db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/?city=Chennai")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for restaurant in data:
        assert restaurant["city"] == "Chennai"


def test_list_restaurants_by_cuisine(db_session, client):
    """Test filtering restaurants by cuisine."""
    restaurants_data = [
        {
            "id": "r1",
            "name": "Spice Garden",
            "city": "Chennai",
            "cuisine": "South Indian",
            "description": "Authentic South Indian cuisine",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "rating": 4.5,
            "open_hours": "12:00 - 23:00",
            "is_open": True,
            "price_band": 3,
        },
    ]
    from app.models import Restaurant

    for rd in restaurants_data:
        restaurant = Restaurant(
            id=rd["id"],
            name=rd["name"],
            city=rd["city"],
            cuisine=rd["cuisine"],
            description=rd["description"],
            latitude=rd["latitude"],
            longitude=rd["longitude"],
            rating=rd["rating"],
            open_hours=rd["open_hours"],
            is_open=rd["is_open"],
            price_band=rd["price_band"],
        )
        db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/?cuisine=South Indian")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for restaurant in data:
        assert restaurant["cuisine"] == "South Indian"


def test_list_restaurants_by_min_rating(db_session, client):
    """Test filtering restaurants by minimum rating."""
    restaurants_data = [
        {
            "id": "r1",
            "name": "Spice Garden",
            "city": "Chennai",
            "cuisine": "South Indian",
            "description": "Authentic South Indian cuisine",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "rating": 4.5,
            "open_hours": "12:00 - 23:00",
            "is_open": True,
            "price_band": 3,
        },
    ]
    from app.models import Restaurant

    for rd in restaurants_data:
        restaurant = Restaurant(
            id=rd["id"],
            name=rd["name"],
            city=rd["city"],
            cuisine=rd["cuisine"],
            description=rd["description"],
            latitude=rd["latitude"],
            longitude=rd["longitude"],
            rating=rd["rating"],
            open_hours=rd["open_hours"],
            is_open=rd["is_open"],
            price_band=rd["price_band"],
        )
        db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/?min_rating=4.0")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for restaurant in data:
        assert restaurant["rating"] >= 4.0


def test_list_restaurants_is_open(db_session, client):
    """Test filtering restaurants by open status."""
    restaurants_data = [
        {
            "id": "r1",
            "name": "Spice Garden",
            "city": "Chennai",
            "cuisine": "South Indian",
            "description": "Authentic South Indian cuisine",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "rating": 4.5,
            "open_hours": "12:00 - 23:00",
            "is_open": True,
            "price_band": 3,
        },
    ]
    from app.models import Restaurant

    for rd in restaurants_data:
        restaurant = Restaurant(
            id=rd["id"],
            name=rd["name"],
            city=rd["city"],
            cuisine=rd["cuisine"],
            description=rd["description"],
            latitude=rd["latitude"],
            longitude=rd["longitude"],
            rating=rd["rating"],
            open_hours=rd["open_hours"],
            is_open=rd["is_open"],
            price_band=rd["price_band"],
        )
        db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/?is_open=true")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for restaurant in data:
        assert restaurant["is_open"] is True


def test_list_restaurants_combined_filters(db_session, client):
    """Test combining multiple filters."""
    restaurants_data = [
        {
            "id": "r1",
            "name": "Spice Garden",
            "city": "Chennai",
            "cuisine": "South Indian",
            "description": "Authentic South Indian cuisine",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "rating": 4.5,
            "open_hours": "12:00 - 23:00",
            "is_open": True,
            "price_band": 3,
        },
    ]
    from app.models import Restaurant

    for rd in restaurants_data:
        restaurant = Restaurant(
            id=rd["id"],
            name=rd["name"],
            city=rd["city"],
            cuisine=rd["cuisine"],
            description=rd["description"],
            latitude=rd["latitude"],
            longitude=rd["longitude"],
            rating=rd["rating"],
            open_hours=rd["open_hours"],
            is_open=rd["is_open"],
            price_band=rd["price_band"],
        )
        db_session.merge(restaurant)
    db_session.commit()

    response = client.get("/api/restaurants/?city=Chennai&is_open=true")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for restaurant in data:
        assert restaurant["city"] == "Chennai"
        assert restaurant["is_open"] is True
