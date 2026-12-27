import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models import User, UserAddress
from app.schemas.address import DefaultAddressResponse, DefaultAddressUpdate
from app.schemas.profile import UserProfileResponse, UserProfileUpdate
from app.services.auth_service import ALLOWED_DIETS


router = APIRouter(
    prefix="/api/users",
    tags=["Users"],
)


def profile_data(user: User) -> dict:
    preferences = user.preferences
    if preferences is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User preferences are not configured.",
        )

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "diet": preferences.diet,
        "allergens": json.loads(preferences.allergens or "[]"),
        "default_budget": preferences.default_budget,
    }


@router.get("/me", response_model=UserProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
):
    return profile_data(current_user)


@router.patch("/me", response_model=UserProfileResponse)
def update_profile(
    request: UserProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    updates = request.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one profile field to update.",
        )
    if any(value is None for value in updates.values()):
        raise HTTPException(
            status_code=422,
            detail="Profile fields cannot be null.",
        )

    preferences = current_user.preferences
    if preferences is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User preferences are not configured.",
        )

    diet = request.diet.lower() if request.diet is not None else None
    if diet is not None and diet not in ALLOWED_DIETS:
        raise HTTPException(
            status_code=422,
            detail="Invalid diet. Choose veg, nonveg, jain or eggetarian.",
        )

    if request.name is not None:
        current_user.name = request.name
    if diet is not None:
        preferences.diet = diet
    if request.allergens is not None:
        preferences.allergens = json.dumps(request.allergens)
    if request.default_budget is not None:
        preferences.default_budget = request.default_budget

    db.commit()
    db.refresh(current_user)
    db.refresh(preferences)
    return profile_data(current_user)


@router.get("/me/default-address", response_model=DefaultAddressResponse)
def get_default_address(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    address = (
        db.query(UserAddress)
        .filter(
            UserAddress.user_id == current_user.id,
            UserAddress.is_default.is_(True),
        )
        .first()
    )
    if address is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No default delivery address is saved.",
        )
    return address


@router.put("/me/default-address", response_model=DefaultAddressResponse)
def save_default_address(
    request: DefaultAddressUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    default_addresses = (
        db.query(UserAddress)
        .filter(
            UserAddress.user_id == current_user.id,
            UserAddress.is_default.is_(True),
        )
        .all()
    )
    address = default_addresses[0] if default_addresses else None

    for previous_default in default_addresses[1:]:
        previous_default.is_default = False

    if address is None:
        address = UserAddress(user_id=current_user.id, is_default=True)
        db.add(address)

    address.address = request.address
    address.city = request.city
    address.latitude = request.latitude
    address.longitude = request.longitude
    address.is_default = True

    db.commit()
    db.refresh(address)
    return address
