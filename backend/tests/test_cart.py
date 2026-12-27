import json
import pytest
from fastapi.testclient import TestClient


def seed_restaurants_and_dishes(db_session):
    """Seed restaurants and dishes for cart tests."""
    from app.models import Restaurant, Dish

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

    # Dishes for r1
    dishes_r1 = [
        {"id": "d1", "restaurant_id": "r1", "name": "Dosa", "veg_type": "veg", "jain_friendly": False, "spice_level": 2, "allergens": ["gluten"], "price": 120, "prep_minutes": 20, "rating": 4.5},
        {"id": "d2", "restaurant_id": "r1", "name": "Idli", "veg_type": "veg", "jain_friendly": False, "spice_level": 1, "allergens": [], "price": 80, "prep_minutes": 15, "rating": 4.3},
        {"id": "d3", "restaurant_id": "r1", "name": "Chicken Curry", "veg_type": "nonveg", "jain_friendly": False, "spice_level": 3, "allergens": ["peanut"], "price": 250, "prep_minutes": 40, "rating": 4.7},
    ]

    # Dishes for r2
    dishes_r2 = [
        {"id": "d4", "restaurant_id": "r2", "name": "Butter Chicken", "veg_type": "nonveg", "jain_friendly": False, "spice_level": 3, "allergens": ["milk"], "price": 300, "prep_minutes": 45, "rating": 4.3},
        {"id": "d5", "restaurant_id": "r2", "name": "Dal Makhani", "veg_type": "veg", "jain_friendly": True, "spice_level": 2, "allergens": [], "price": 180, "prep_minutes": 30, "rating": 4.5},
    ]

    for dd in dishes_r1 + dishes_r2:
        dish = Dish(
            id=dd["id"],
            restaurant_id=dd["restaurant_id"],
            name=dd["name"],
            veg_type=dd["veg_type"],
            jain_friendly=dd["jain_friendly"],
            spice_level=dd["spice_level"],
            allergens=json.dumps(dd["allergens"]),
            price=dd["price"],
            prep_minutes=dd["prep_minutes"],
            rating=dd["rating"],
        )
        db_session.merge(dish)

    db_session.commit()


def test_add_item_to_cart(db_session, client):
    """Test adding a single item to cart."""
    from app.services.auth_service import create_user, login_user

    seed_restaurants_and_dishes(db_session)

    # Create a user and login
    user = create_user(
        db=db_session,
        name="Test User",
        email="carttest@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="carttest@example.com", password="password123")
    token = login_result["access_token"]

    # Set client headers with token
    client.headers = {"Authorization": f"Bearer {token}"}

    response = client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})
    assert response.status_code == 200
    data = response.json()
    assert data["item_count"] == 1


def test_add_multiple_quantity(db_session, client):
    """Test adding multiple quantity of the same item."""
    from app.services.auth_service import create_user, login_user

    seed_restaurants_and_dishes(db_session)

    # Create a user and login
    user = create_user(
        db=db_session,
        name="Test User",
        email="carttest2@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="carttest2@example.com", password="password123")
    token = login_result["access_token"]

    # Set client headers with token
    client.headers = {"Authorization": f"Bearer {token}"}

    # Add first time
    client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})
    # Add again
    response = client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 2})
    assert response.status_code == 200
    data = response.json()
    assert data["item_count"] == 3  # 1 + 2


def test_view_cart(db_session, client):
    """Test viewing the cart."""
    from app.services.auth_service import create_user, login_user

    seed_restaurants_and_dishes(db_session)

    # Create a user and login
    user = create_user(
        db=db_session,
        name="Test User",
        email="carttest3@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="carttest3@example.com", password="password123")
    token = login_result["access_token"]

    # Set client headers with token
    client.headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/cart/")
    assert response.status_code == 200
    data = response.json()
    assert data["item_count"] >= 0


def test_add_item_invalid_dish(db_session, client):
    """Test adding a non-existent dish returns 404."""
    from app.services.auth_service import create_user, login_user

    seed_restaurants_and_dishes(db_session)

    # Create a user and login
    user = create_user(
        db=db_session,
        name="Test User",
        email="carttest4@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="carttest4@example.com", password="password123")
    token = login_result["access_token"]

    # Set client headers with token
    client.headers = {"Authorization": f"Bearer {token}"}

    response = client.post("/api/cart/items", json={"dish_id": "nonexistent", "quantity": 1})
    assert response.status_code == 404


def test_mixed_restaurants_in_cart(db_session, client):
    """Test that cart cannot contain items from different restaurants."""
    from app.services.auth_service import create_user, login_user

    seed_restaurants_and_dishes(db_session)

    # Create a user and login
    user = create_user(
        db=db_session,
        name="Test User",
        email="carttest5@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="carttest5@example.com", password="password123")
    token = login_result["access_token"]

    # Set client headers with token
    client.headers = {"Authorization": f"Bearer {token}"}

    # Add item from r1 (Spice Garden)
    client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})

    # Try to add item from r2 (North Spice) - should fail
    response = client.post("/api/cart/items", json={"dish_id": "d4", "quantity": 1})
    assert response.status_code == 400
    assert "another restaurant" in response.json()["detail"]


def test_diet_violation_veg(db_session, client):
    """Test that vegetarian user cannot add non-veg dish."""
    from app.services.auth_service import create_user, login_user
    import json

    seed_restaurants_and_dishes(db_session)

    # Create a vegetarian user
    user = create_user(
        db=db_session,
        name="Veg User",
        email="veguser@example.com",
        password="password123",
        diet="veg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="veguser@example.com", password="password123")
    token = login_result["access_token"]

    # Set client headers with token
    client.headers = {"Authorization": f"Bearer {token}"}

    # Try to add non-veg dish (Chicken Curry - d3) - should fail for veg user
    response = client.post("/api/cart/items", json={"dish_id": "d3", "quantity": 1})
    assert response.status_code == 400


def test_allergen_conflict(db_session, client):
    """Test that user with allergen conflict cannot add dish."""
    from app.services.auth_service import create_user, login_user
    import json

    seed_restaurants_and_dishes(db_session)

    # Create a user with peanut allergy
    user = create_user(
        db=db_session,
        name="Allergic User",
        email="allergic@example.com",
        password="password123",
        diet="nonveg",
        allergens=["peanut"],  # User is allergic to peanut
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="allergic@example.com", password="password123")
    token = login_result["access_token"]

    # Set client headers with token
    client.headers = {"Authorization": f"Bearer {token}"}

    # Chicken Curry has peanut allergen - should fail
    response = client.post("/api/cart/items", json={"dish_id": "d3", "quantity": 1})
    assert response.status_code == 400
    assert "allergens" in response.json()["detail"]["message"]


def test_closed_restaurant_cannot_add(db_session, client):
    """Test that items cannot be added from a closed restaurant."""
    from app.services.auth_service import create_user, login_user

    # Add restaurants with one closed
    from app.models import Restaurant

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

    # Add dish d6 from closed restaurant
    from app.models import Dish
    dish = Dish(
        id="d6",
        restaurant_id="r3",
        name="Salmon Sashimi",
        veg_type="nonveg",
        jain_friendly=False,
        spice_level=1,
        allergens=json.dumps(["fish"]),
        price=350,
        prep_minutes=25,
        rating=4.9,
    )
    db_session.merge(dish)
    db_session.commit()

    # Create user and login
    user = create_user(
        db=db_session,
        name="Test User",
        email="closedtest@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="closedtest@example.com", password="password123")
    token = login_result["access_token"]

    client.headers = {"Authorization": f"Bearer {token}"}

    # Try to add from closed restaurant
    response = client.post("/api/cart/items", json={"dish_id": "d6", "quantity": 1})
    assert response.status_code == 400
