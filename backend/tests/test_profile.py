import pytest


def test_get_profile_requires_authentication(client):
    response = client.get("/api/users/me")
    assert response.status_code == 401


def test_patch_profile_requires_authentication(client):
    response = client.patch("/api/users/me", json={"name": "Updated Name"})
    assert response.status_code == 401


def test_get_profile_returns_user_and_preferences_without_password(authenticated_client):
    response = authenticated_client.get("/api/users/me")

    assert response.status_code == 200
    profile = response.json()
    assert profile["id"] > 0
    assert profile["name"] == "Auth Test User"
    assert profile["email"] == "auth@example.com"
    assert profile["diet"] == "nonveg"
    assert profile["allergens"] == []
    assert profile["default_budget"] == 500
    assert set(profile) == {"id", "name", "email", "diet", "allergens", "default_budget"}


def test_patch_profile_persists_supported_fields(authenticated_client):
    payload = {
        "name": "Updated User",
        "diet": "veg",
        "allergens": ["peanut", "dairy"],
        "default_budget": 850,
    }

    response = authenticated_client.patch("/api/users/me", json=payload)

    assert response.status_code == 200
    assert response.json()["name"] == "Updated User"
    assert response.json()["diet"] == "veg"
    assert response.json()["allergens"] == ["peanut", "dairy"]
    assert response.json()["default_budget"] == 850
    assert "password_hash" not in response.json()

    refreshed = authenticated_client.get("/api/users/me")
    assert refreshed.json() == response.json()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "A"},
        {"diet": "omnivore"},
        {"diet": None},
        {"default_budget": 0},
        {"email": "other@example.com"},
        {"phone": "1234567890"},
        {"user_id": 999},
    ],
)
def test_patch_profile_rejects_invalid_or_unsupported_fields(authenticated_client, payload):
    response = authenticated_client.patch("/api/users/me", json=payload)

    assert response.status_code == 422
