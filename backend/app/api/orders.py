from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import User
from app.core.dependencies import get_current_user

from app.schemas.order import (
    OrderPreviewResponse,
    PlaceOrderRequest,
    OrderResponse,
    OrderStatusResponse,
)

from app.services.order_service import (
    preview_order,
    place_order,
    get_order,
    cancel_order,
    simulate_order_status,
)


router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("/preview", response_model=OrderPreviewResponse)
def create_order_preview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return preview_order(db=db, user_id=current_user.id)


@router.post("/place", response_model=OrderResponse)
def create_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return place_order(
        db=db,
        user=current_user,
        confirmation_token=request.confirmation_token,
        confirm_high_value=request.confirm_high_value,
    )


@router.get("/{order_id}", response_model=OrderStatusResponse)
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_order(db, current_user.id, order_id)


@router.post("/{order_id}/cancel", response_model=OrderStatusResponse)
def cancel_customer_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return cancel_order(db, current_user.id, order_id)


@router.post("/{order_id}/simulate", response_model=OrderStatusResponse)
def advance_order_status(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return simulate_order_status(db, current_user.id, order_id)