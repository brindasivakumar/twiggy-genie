
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.restaurant import RestaurantResponse
from app.services.restaurant_service import search_restaurants


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"],
)


@router.get("/", response_model=list[RestaurantResponse])
def get_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    is_open: bool | None = None,
    db: Session = Depends(get_db),
):
    return search_restaurants(
        db=db,
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        is_open=is_open,
    )
