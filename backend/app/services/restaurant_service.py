
from sqlalchemy.orm import Session

from app.models import Restaurant


def search_restaurants(
    db: Session,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    is_open: bool | None = None,
):
    """
    Search restaurants using optional filters.
    """

    query = db.query(Restaurant)

    if city:
        query = query.filter(Restaurant.city.ilike(f"%{city}%"))

    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    if is_open is not None:
        query = query.filter(Restaurant.is_open == is_open)

    return query.order_by(Restaurant.rating.desc()).all()
