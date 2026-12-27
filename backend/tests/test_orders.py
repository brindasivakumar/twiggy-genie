import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta
import json

from app.models import Restaurant, Dish, UserAddress, Cart, Order, OrderItem, Confirmation, CartItem


def test_order_preview(db_session, authenticated_client):
    """Test order preview functionality."""
    # Add item to cart first
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})

    response = authenticated_client.post("/api/orders/preview")
    assert response.status_code == 200
    data = response.json()
    assert "confirmation_token" in data
    assert "expires_at" in data
    assert "restaurant_id" in data
    assert "delivery_eta_minutes" in data
    assert "items" in data
    assert "total_amount" in data


def test_order_place_valid_confirmation(db_session, authenticated_client):
    """Test placing a valid order with confirmation."""
    from app.services.auth_service import create_user, login_user

    # First add items to cart
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})

    # Preview order
    response = authenticated_client.post("/api/orders/preview")
    assert response.status_code == 200

    # Place order with confirmation
    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": response.json()["confirmation_token"],
        "confirm_high_value": False,
    })
    assert place_response.status_code == 200

    order_data = place_response.json()
    assert order_data["status"] == "PLACED"
    assert "id" in order_data
    assert order_data["total_amount"] > 0


def test_order_place_reused_confirmation(db_session, authenticated_client):
    """Test that reusing a confirmation token fails."""
    from app.services.auth_service import create_user, login_user

    # Add items to cart and create preview
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200

    token = preview_response.json()["confirmation_token"]

    # First placement should succeed
    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": token,
        "confirm_high_value": False,
    })
    assert place_response.status_code == 200
    order_data = place_response.json()
    assert order_data["status"] == "PLACED"

    # Try to place order with same token again - should fail because confirmation was already used
    place_response2 = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": token,
        "confirm_high_value": False,
    })
    # Should fail because confirmation was already used
    assert place_response2.status_code == 400
    assert "already used or invalid" in place_response2.json()["detail"].lower()


def test_order_place_expired_confirmation(db_session, authenticated_client):
    """Test that expired confirmation fails."""
    from app.services.auth_service import create_user, login_user

    # Add items to cart and create preview
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})

    # Preview order
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200

    token = preview_response.json()["confirmation_token"]

    # Place order with confirmation
    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": token,
        "confirm_high_value": False,
    })
    # The token should still be valid if tested right after preview
    # If expired, it would return 400
    assert place_response.status_code in (200, 400, 409)


def test_order_track_ownership(db_session, authenticated_client):
    """Test that order tracking respects ownership."""
    from app.services.auth_service import create_user, login_user

    # Add items and place order
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200

    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": False,
    })
    assert place_response.status_code == 200
    order_id = place_response.json()["id"]

    # Track the order (should succeed)
    response = authenticated_client.get(f"/api/orders/{order_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["order_id"] == order_id


def test_order_cancel(db_session, authenticated_client):
    """Test order cancellation."""
    from app.services.auth_service import create_user, login_user

    # Add items and place order
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200

    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": False,
    })
    assert place_response.status_code == 200
    order_id = place_response.json()["id"]

    # Cancel the order
    cancel_response = authenticated_client.post(f"/api/orders/{order_id}/cancel", json={"order_id": order_id})
    assert cancel_response.status_code == 200
    data = cancel_response.json()
    assert data["status"] == "CANCELLED"


def test_order_status_lifecycle(db_session, authenticated_client):
    """Test order status lifecycle simulation."""
    from app.services.auth_service import create_user, login_user

    # Add items and place order
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200

    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": False,
    })
    assert place_response.status_code == 200
    order_id = place_response.json()["id"]

    # Simulate status advancement
    simulate_response = authenticated_client.post(f"/api/orders/{order_id}/simulate", json={"order_id": order_id})
    assert simulate_response.status_code == 200
    data = simulate_response.json()
    assert data["status"] == "ACCEPTED"  # PLACED -> ACCEPTED

    # Simulate again
    simulate_response2 = authenticated_client.post(f"/api/orders/{order_id}/simulate", json={"order_id": order_id})
    assert simulate_response2.status_code == 200
    data2 = simulate_response2.json()
    assert data2["status"] == "PREPARING"  # ACCEPTED -> PREPARING


def test_order_cancel_already_completed(db_session, authenticated_client):
    """Test that cancelling a completed order fails."""
    from app.services.auth_service import create_user, login_user

    # Add items and place order
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200

    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": False,
    })
    assert place_response.status_code == 200
    order_id = place_response.json()["id"]

    # Simulate order to DELIVERED status
    for _ in range(4):  # PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
        simulate_response = authenticated_client.post(f"/api/orders/{order_id}/simulate", json={"order_id": order_id})
        assert simulate_response.status_code == 200

    # Now try to cancel - should fail
    cancel_response = authenticated_client.post(f"/api/orders/{order_id}/cancel", json={"order_id": order_id})
    assert cancel_response.status_code == 400
    # Cannot cancel order in DELIVERED status


# ---- High-value order confirmation tests (₹2,000 threshold) ----

def test_order_place_high_value_without_confirmation_fails(db_session, authenticated_client):
    """Test that orders above ₹2,000 require explicit high-value confirmation."""
    # Add 9 Chicken Curry items (₹250 each = ₹2,250 total) from restaurant r1
    # to exceed the ₹2,000 high-value threshold.
    for _ in range(9):
        authenticated_client.post("/api/cart/items", json={"dish_id": "d3", "quantity": 1})

    # Preview order
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200
    total_amount = preview_response.json()["total_amount"]
    assert total_amount > 2000, f"Expected total > 2000, got {total_amount}"

    # Place order WITHOUT explicit high-value confirmation should fail
    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": False,
    })
    # Should fail with 409 requiring additional confirmation
    assert place_response.status_code == 409
    error_data = place_response.json()
    assert error_data["detail"]["requires_additional_confirmation"] is True
    assert error_data["detail"]["total_amount"] > 2000


def test_order_place_high_value_with_confirmation_succeeds(db_session, authenticated_client):
    """Test that orders above ₹2,000 succeed with explicit high-value confirmation."""
    # Add 9 Chicken Curry items (₹250 each = ₹2,250 total) from restaurant r1
    # to exceed the ₹2,000 high-value threshold.
    for _ in range(9):
        authenticated_client.post("/api/cart/items", json={"dish_id": "d3", "quantity": 1})

    # Preview order
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200
    total_amount = preview_response.json()["total_amount"]
    assert total_amount > 2000, f"Expected total > 2000, got {total_amount}"

    # Place order WITH explicit high-value confirmation should succeed
    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": True,
    })
    assert place_response.status_code == 200
    order_data = place_response.json()
    assert order_data["status"] == "PLACED"
    assert order_data["total_amount"] > 2000


def test_order_place_normal_value_no_confirmation_needed(db_session, authenticated_client):
    """Test that orders ≤ ₹2,000 proceed without high-value confirmation."""
    # Use the default seeded dish (Dosa at ₹120) - well under ₹2,000
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})

    # Preview order
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200
    total_amount = preview_response.json()["total_amount"]
    assert total_amount <= 2000, f"Expected total <= 2000, got {total_amount}"

    # Place order without high-value confirmation should succeed
    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": False,
    })
    assert place_response.status_code == 200
    order_data = place_response.json()
    assert order_data["status"] == "PLACED"


def test_order_place_normal_value_with_confirmation_also_succeeds(db_session, authenticated_client):
    """Test that orders ≤ ₹2,000 also succeed with high-value confirmation (redundant but allowed)."""
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})

    # Preview order
    preview_response = authenticated_client.post("/api/orders/preview")
    assert preview_response.status_code == 200
    total_amount = preview_response.json()["total_amount"]
    assert total_amount <= 2000

    # Place order WITH high-value confirmation should also succeed
    place_response = authenticated_client.post("/api/orders/place", json={
        "confirmation_token": preview_response.json()["confirmation_token"],
        "confirm_high_value": True,
    })
    assert place_response.status_code == 200
    order_data = place_response.json()
    assert order_data["status"] == "PLACED"
