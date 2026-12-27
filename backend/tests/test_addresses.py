import pytest

from app.models import User, UserAddress
from app.services.auth_service import create_user


DEFAULT_ADDRESS_URL = "/api/users/me/default-address"


def authenticated_user(db_session):
    return db_session.query(User).filter_by(email="auth@example.com").one()


def remove_user_addresses(db_session, user_id):
    db_session.query(UserAddress).filter_by(user_id=user_id).delete()
    db_session.commit()


def test_get_default_address_requires_authentication(client):
    response = client.get(DEFAULT_ADDRESS_URL)
    assert response.status_code == 401


def test_put_default_address_requires_authentication(client):
    response = client.put(DEFAULT_ADDRESS_URL, json={
        "address": "Unauthorized Address",
        "city": "Chennai",
        "latitude": 13.0,
        "longitude": 80.2,
    })
    assert response.status_code == 401


def test_get_default_address_returns_saved_address(authenticated_client):
    response = authenticated_client.get(DEFAULT_ADDRESS_URL)

    assert response.status_code == 200
    assert response.json()["address"] == "123 Test St"
    assert response.json()["city"] == "Chennai"
    assert response.json()["is_default"] is True


def test_get_default_address_returns_not_found_when_missing(authenticated_client, db_session):
    user = authenticated_user(db_session)
    remove_user_addresses(db_session, user.id)

    response = authenticated_client.get(DEFAULT_ADDRESS_URL)

    assert response.status_code == 404
    assert response.json()["detail"] == "No default delivery address is saved."


def test_put_default_address_creates_address_when_missing(authenticated_client, db_session):
    user = authenticated_user(db_session)
    remove_user_addresses(db_session, user.id)
    payload = {
        "address": "45 Garden Road",
        "city": "Pune",
        "latitude": 18.5204,
        "longitude": 73.8567,
    }

    response = authenticated_client.put(DEFAULT_ADDRESS_URL, json=payload)

    assert response.status_code == 200
    assert response.json()["address"] == payload["address"]
    assert response.json()["city"] == payload["city"]
    assert response.json()["latitude"] == payload["latitude"]
    assert response.json()["longitude"] == payload["longitude"]
    assert response.json()["is_default"] is True
    assert db_session.query(UserAddress).filter_by(user_id=user.id).count() == 1


def test_put_default_address_updates_existing_address(authenticated_client, db_session):
    user = authenticated_user(db_session)
    existing = db_session.query(UserAddress).filter_by(user_id=user.id, is_default=True).one()
    payload = {
        "address": "Updated Test Street",
        "city": "Bengaluru",
        "latitude": 12.9716,
        "longitude": 77.5946,
    }

    response = authenticated_client.put(DEFAULT_ADDRESS_URL, json=payload)

    assert response.status_code == 200
    assert response.json()["id"] == existing.id
    assert response.json()["address"] == payload["address"]
    assert response.json()["city"] == payload["city"]
    assert db_session.query(UserAddress).filter_by(user_id=user.id).count() == 1


def test_put_default_address_clears_other_default_flags(authenticated_client, db_session):
    user = authenticated_user(db_session)
    previous_default_ids = {
        address.id
        for address in db_session.query(UserAddress).filter_by(user_id=user.id, is_default=True).all()
    }
    extra_default = UserAddress(
        user_id=user.id,
        address="Old Secondary Address",
        city="Chennai",
        latitude=13.0,
        longitude=80.2,
        is_default=True,
    )
    db_session.add(extra_default)
    db_session.commit()

    response = authenticated_client.put(DEFAULT_ADDRESS_URL, json={
        "address": "Current Default",
        "city": "Chennai",
        "latitude": 13.05,
        "longitude": 80.25,
    })

    assert response.status_code == 200
    db_session.expire_all()
    addresses = db_session.query(UserAddress).filter_by(user_id=user.id).all()
    assert sum(address.is_default for address in addresses) == 1
    cleared_ids = previous_default_ids | {extra_default.id}
    cleared_ids.discard(response.json()["id"])
    assert all(
        not address.is_default
        for address in addresses
        if address.id in cleared_ids
    )


def test_put_default_address_does_not_modify_another_users_address(authenticated_client, db_session):
    other_user = create_user(
        db=db_session,
        name="Other User",
        email="other-address@example.com",
        password="password123",
        diet="nonveg",
    )
    other_address = UserAddress(
        user_id=other_user.id,
        address="Other User Address",
        city="Delhi",
        latitude=28.6139,
        longitude=77.2090,
        is_default=True,
    )
    db_session.add(other_address)
    db_session.commit()

    response = authenticated_client.put(DEFAULT_ADDRESS_URL, json={
        "address": "Authenticated User Address",
        "city": "Pune",
        "latitude": 18.5204,
        "longitude": 73.8567,
    })

    assert response.status_code == 200
    assert response.json()["address"] == "Authenticated User Address"
    db_session.expire_all()
    saved_other_address = db_session.query(UserAddress).filter_by(user_id=other_user.id).one()
    assert saved_other_address.address == "Other User Address"
    assert saved_other_address.is_default is True


@pytest.mark.parametrize(
    "latitude,longitude",
    [
        (90.01, 0),
        (-90.01, 0),
        (0, 180.01),
        (0, -180.01),
    ],
)
def test_put_default_address_rejects_invalid_coordinates(
    authenticated_client,
    latitude,
    longitude,
):
    response = authenticated_client.put(DEFAULT_ADDRESS_URL, json={
        "address": "Invalid Coordinate Address",
        "city": "Chennai",
        "latitude": latitude,
        "longitude": longitude,
    })

    assert response.status_code == 422


def test_order_preview_uses_saved_default_address(authenticated_client):
    authenticated_client.post("/api/cart/items", json={"dish_id": "d1", "quantity": 1})

    response = authenticated_client.post("/api/orders/preview")

    assert response.status_code == 200
    assert response.json()["delivery_address"] == "123 Test St"
    assert response.json()["delivery_city"] == "Chennai"
