"""Minimal conftest - provides db_session and authenticated_client fixtures."""
import os
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.main import app
from app.db.database import Base, get_db
from app.models import Restaurant, Dish, Confirmation, Cart, CartItem, Order, OrderItem, UserAddress
from app.services.auth_service import create_user, login_user


_TEST_DB_PATH = os.path.join(
    __import__("tempfile").gettempdir(), "twiggy_test.db"
)


@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(
        f"sqlite:///{_TEST_DB_PATH}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session(db_engine):
    connection = db_engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, class_=Session)()
    yield session
    session.close()
    transaction.rollback()
    connection.close()


def _seed_base_restaurants_and_dishes(db_session):
    """Seed base restaurants and dishes for tests."""
    # Clear existing data
    db_session.query(Confirmation).delete()
    db_session.query(CartItem).delete()
    db_session.query(Cart).delete()
    db_session.query(OrderItem).delete()
    db_session.query(Order).delete()
    db_session.query(UserAddress).delete()
    db_session.query(Dish).delete()
    db_session.query(Restaurant).delete()
    db_session.commit()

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

    # Dish for r3 (closed restaurant)
    dish_d6 = {
        "id": "d6",
        "restaurant_id": "r3",
        "name": "Salmon Sashimi",
        "veg_type": "nonveg",
        "jain_friendly": False,
        "spice_level": 1,
        "allergens": ["fish"],
        "price": 350,
        "prep_minutes": 25,
        "rating": 4.9,
    }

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

    # Add d6 (closed restaurant dish) separately
    dish_d6 = Dish(
        id=dish_d6["id"],
        restaurant_id=dish_d6["restaurant_id"],
        name=dish_d6["name"],
        veg_type=dish_d6["veg_type"],
        jain_friendly=dish_d6["jain_friendly"],
        spice_level=dish_d6["spice_level"],
        allergens=json.dumps(dish_d6["allergens"]),
        price=dish_d6["price"],
        prep_minutes=dish_d6["prep_minutes"],
        rating=dish_d6["rating"],
    )
    db_session.merge(dish_d6)

    db_session.commit()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def authenticated_client(db_session, client):
    """Authenticated TestClient with a test user logged in and base data seeded."""
    # Seed base restaurants and dishes
    _seed_base_restaurants_and_dishes(db_session)

    # Create a test user
    user = create_user(
        db=db_session,
        name="Auth Test User",
        email="auth@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="auth@example.com", password="password123")
    token = login_result["access_token"]

    # Add default delivery address for the user
    session = db_session
    session.add(UserAddress(
        user_id=user.id, address="123 Test St", city="Chennai",
        latitude=13.0827, longitude=80.2707, is_default=True,
    ))
    session.commit()

    client.headers = {"Authorization": f"Bearer {token}"}
    return client
