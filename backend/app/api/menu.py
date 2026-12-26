
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.dish import DishResponse
from app.services.menu_service import get_restaurant_menu


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Menu"],
)


@router.get("/{restaurant_id}/menu", response_model=list[DishResponse])
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
):
    dishes = get_restaurant_menu(
        db=db,
        restaurant_id=restaurant_id,
    )

    if dishes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Restaurant not found",
        )

    return dishes
