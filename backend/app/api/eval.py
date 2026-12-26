
import json
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import User, UserPreference, UserAddress
from app.schemas.auth import EvalTokenRequest
from app.core.security import hash_password, create_access_token


router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"],
)


# Approximate city-centre coordinates for the supplied dataset cities.
CITY_COORDINATES = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

ALLOWED_DIETS = {"veg", "nonveg", "jain", "eggetarian"}


@router.post("/token")
def create_evaluation_token(
    request: EvalTokenRequest,
    db: Session = Depends(get_db),
):
    diet = request.diet.lower()
    city = request.city.strip().title()

    if diet not in ALLOWED_DIETS:
        raise HTTPException(
            status_code=422,
            detail="Invalid diet",
        )

    coordinates = CITY_COORDINATES.get(city.lower())

    if not city or coordinates is None:
        raise HTTPException(
            status_code=422,
            detail="Unsupported city",
        )

    latitude, longitude = coordinates

    try:
        # Create a fresh user for every evaluation request.
        unique_id = uuid.uuid4().hex

        user = User(
            name="Evaluation User",
            email=f"eval_{unique_id}@twiggy.local",
            password_hash=hash_password(secrets.token_urlsafe(32)),
        )

        db.add(user)
        db.flush()

        preferences = UserPreference(
            user_id=user.id,
            diet=diet,
            allergens=json.dumps(request.allergens),
            default_budget=request.budget,
        )

        address = UserAddress(
            user_id=user.id,
            address=f"Evaluation address, {city}",
            city=city,
            latitude=latitude,
            longitude=longitude,
            is_default=True,
        )

        db.add_all([preferences, address])
        db.commit()

        token = create_access_token(user.id)

        return {"token": token}

    except Exception:
        db.rollback()
        raise
