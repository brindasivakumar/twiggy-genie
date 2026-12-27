import pytest
from fastapi.testclient import TestClient
from app.schemas.auth import SignupRequest, LoginRequest


def test_signup_valid(db_session, client):
    """Test that a valid signup returns an access token."""
    request = SignupRequest(
        name="Test User",
        email="testvalid@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    response = client.post("/api/auth/signup", json=request.model_dump())
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_signup_duplicate_email(db_session, client):
    """Test that signup with duplicate email returns 409."""
    # First signup
    signup1 = SignupRequest(
        name="User One",
        email="duplicate@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    client.post("/api/auth/signup", json=signup1.model_dump())

    # Second signup with same email
    signup2 = SignupRequest(
        name="User Two",
        email="duplicate@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    response = client.post("/api/auth/signup", json=signup2.model_dump())
    assert response.status_code == 409


def test_login_valid(db_session, client):
    """Test that valid login returns an access token."""
    # First create a user via signup
    signup = SignupRequest(
        name="Login Test User",
        email="test@example.com",
        password="testpassword",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    response = client.post("/api/auth/signup", json=signup.model_dump())
    assert response.status_code == 201

    # Now test valid login
    request = LoginRequest(
        email="test@example.com",
        password="testpassword",
    )
    response = client.post("/api/auth/login", json=request.model_dump())
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_invalid(db_session, client):
    """Test that invalid credentials return 401."""
    request = LoginRequest(
        email="nonexistent@example.com",
        password="wrongpassword",
    )
    response = client.post("/api/auth/login", json=request.model_dump())
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


def test_protected_endpoint_without_token(client):
    """Test that accessing protected endpoint without token returns 401."""
    response = client.get("/api/cart/")
    assert response.status_code == 401


def test_protected_endpoint_with_token(db_session, client):
    """Test that accessing protected endpoint with valid token works."""
    from app.services.auth_service import create_user, login_user

    user = create_user(
        db=db_session,
        name="Protected User",
        email="protected@example.com",
        password="password123",
        diet="nonveg",
        allergens=[],
        default_budget=500,
    )
    login_result = login_user(db=db_session, email="protected@example.com", password="password123")
    token = login_result["access_token"]

    # Use the client with the token header set
    client.headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/cart/")
    assert response.status_code == 200
