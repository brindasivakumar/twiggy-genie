
from sqlalchemy.orm import Session

from app.models import User, UserPreference
from app.core.security import hash_password, verify_password, create_access_token


ALLOWED_DIETS = {"veg", "nonveg", "jain", "eggetarian"}


def create_user(
    db: Session,
    name: str,
    email: str,
    password: str,
    diet: str = "nonveg",
    allergens: list[str] | None = None,
    default_budget: int = 500,
):
    """Register a new user with their preferences."""

    diet = diet.lower()

    if diet not in ALLOWED_DIETS:
        raise ValueError("Invalid diet. Choose veg, nonveg, jain or eggetarian.")

    existing_user = db.query(User).filter(
        User.email == email.lower()
    ).first()

    if existing_user:
        raise ValueError("Email already registered")

    user = User(
        name=name,
        email=email.lower(),
        password_hash=hash_password(password),
    )

    db.add(user)
    db.flush()

    preferences = UserPreference(
        user_id=user.id,
        diet=diet,
        allergens=__import__("json").dumps(allergens or []),
        default_budget=default_budget,
    )

    db.add(preferences)
    db.commit()
    db.refresh(user)

    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
):
    """Validate credentials and return an access token."""

    user = db.query(User).filter(
        User.email == email.lower()
    ).first()

    if user is None or not verify_password(password, user.password_hash):
        return None

    return user


def login_user(db: Session, email: str, password: str):
    """Authenticate a user and create a bearer token."""

    user = authenticate_user(db, email, password)

    if user is None:
        return None

    token = create_access_token(user.id)

    return {
        "user": user,
        "access_token": token,
        "token_type": "bearer",
    }
