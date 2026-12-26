
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import User
from app.core.dependencies import get_current_user
from app.schemas.cart import (
    AddCartItemRequest,
    UpdateCartItemRequest,
    CartResponse,
)
from app.services.cart_service import (
    add_item_to_cart,
    get_cart,
    update_cart_item,
    remove_cart_item,
)


router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"],
)


@router.post("/items", response_model=CartResponse, status_code=status.HTTP_200_OK)
def add_cart_item(
    request: AddCartItemRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return add_item_to_cart(
        db=db,
        user=current_user,
        dish_id=request.dish_id,
        quantity=request.quantity,
    )


@router.get("/", response_model=CartResponse)
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_cart(db=db, user_id=current_user.id)


@router.put("/items/{dish_id}", response_model=CartResponse)
def change_cart_item_quantity(
    dish_id: str,
    request: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_cart_item(
        db=db,
        user_id=current_user.id,
        dish_id=dish_id,
        quantity=request.quantity,
    )


@router.delete("/items/{dish_id}", response_model=CartResponse)
def delete_cart_item(
    dish_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return remove_cart_item(
        db=db,
        user_id=current_user.id,
        dish_id=dish_id,
    )
