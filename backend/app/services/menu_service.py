
import json

from sqlalchemy.orm import Session

from app.models import Dish, Restaurant


def get_restaurant_menu(db: Session, restaurant_id: str):
    """
    Return all dishes belonging to a restaurant.
    """

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if restaurant is None:
        return None

    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == restaurant_id)
        .order_by(Dish.name.asc())
        .all()
    )

    # Convert allergens from JSON text into Python lists.
    for dish in dishes:
        dish.allergens = json.loads(dish.allergens or "[]")

    return dishes
