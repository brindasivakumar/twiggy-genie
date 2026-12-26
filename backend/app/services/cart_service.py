
import json

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, timezone
from app.models import Confirmation

from app.models import Cart, CartItem, Dish, Restaurant, User


def get_or_create_cart(db: Session, user_id: int):
    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == user_id,
            Cart.status == "ACTIVE",
        )
        .first()
    )

    if cart is None:
        cart = Cart(user_id=user_id, status="ACTIVE")
        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


def validate_dish_for_user(dish: Dish, user: User):
    preferences = user.preferences

    if preferences is None:
        raise HTTPException(status_code=400, detail="User preferences not found")

    diet = preferences.diet.lower()

    if diet == "veg" and dish.veg_type != "veg":
        raise HTTPException(status_code=400, detail="This dish does not match your vegetarian preference")

    if diet == "jain" and not dish.jain_friendly:
        raise HTTPException(status_code=400, detail="This dish is not Jain-friendly")

    if diet == "eggetarian" and dish.veg_type == "nonveg":
        raise HTTPException(status_code=400, detail="This dish does not match your eggetarian preference")

    if diet == "nonveg" and dish.veg_type not in {"veg", "egg", "nonveg"}:
        raise HTTPException(status_code=400, detail="Invalid dish type")

    user_allergens = set(json.loads(preferences.allergens or "[]"))
    dish_allergens = set(json.loads(dish.allergens or "[]"))

    conflicts = user_allergens.intersection(dish_allergens)

    if conflicts:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "This dish contains allergens in your profile",
                "conflicting_allergens": sorted(conflicts),
            },
        )


def add_item_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int,
):
    dish = db.query(Dish).filter(Dish.id == dish_id).first()

    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    validate_dish_for_user(dish, user)

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    if not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is currently closed")

    cart = get_or_create_cart(db, user.id)

    # A cart can contain dishes from only one restaurant.
    existing_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )

    if existing_items:
        existing_restaurant_ids = {
            item_dish.restaurant_id
            for item in existing_items
            if (item_dish := db.query(Dish).filter(Dish.id == item.dish_id).first())
        }

        if existing_restaurant_ids and dish.restaurant_id not in existing_restaurant_ids:
            raise HTTPException(
                status_code=400,
                detail="Your cart contains items from another restaurant. Clear it before adding dishes from a different restaurant.",
            )

    cart_item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id,
        )
        .first()
    )

    if cart_item:
        cart_item.quantity += quantity
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish_id,
            quantity=quantity,
        )
        db.add(cart_item)

    cart.updated_at = datetime.now(timezone.utc)
    invalidate_cart_confirmations(db, cart.id)

    db.commit()
    return get_cart(db, user.id)


def get_cart(db: Session, user_id: int):
    cart = (
        db.query(Cart)
        .options(joinedload(Cart.items))
        .filter(
            Cart.user_id == user_id,
            Cart.status == "ACTIVE",
        )
        .first()
    )

    if cart is None:
        return {
            "cart_id": None,
            "user_id": user_id,
            "status": "ACTIVE",
            "items": [],
            "total_amount": 0,
            "item_count": 0,
        }

    items = []
    total_amount = 0
    item_count = 0

    for cart_item in cart.items:
        dish = db.query(Dish).filter(Dish.id == cart_item.dish_id).first()
        if dish is None:
            continue

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        subtotal = dish.price * cart_item.quantity
        total_amount += subtotal
        item_count += cart_item.quantity

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": restaurant.id if restaurant else dish.restaurant_id,
            "restaurant_name": restaurant.name if restaurant else "Unknown",
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": round(subtotal, 2),
        })

    return {
        "cart_id": cart.id,
        "user_id": user_id,
        "status": cart.status,
        "items": items,
        "total_amount": round(total_amount, 2),
        "item_count": item_count,
    }


def update_cart_item(
    db: Session,
    user_id: int,
    dish_id: str,
    quantity: int,
):
    cart = get_or_create_cart(db, user_id)

    item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id,
        )
        .first()
    )

    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")

    item.quantity = quantity
    db.commit()

    return get_cart(db, user_id)


def remove_cart_item(db: Session, user_id: int, dish_id: str):
    cart = get_or_create_cart(db, user_id)

    item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id,
        )
        .first()
    )

    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")

    db.delete(item)
    cart.updated_at = datetime.now(timezone.utc)
    invalidate_cart_confirmations(db, cart.id)
    db.commit()

    return get_cart(db, user_id)

def invalidate_cart_confirmations(db: Session, cart_id: int):
    confirmations = (
        db.query(Confirmation)
        .filter(
            Confirmation.cart_id == cart_id,
            Confirmation.used_at.is_(None),
        )
        .all()
    )

    now = datetime.now(timezone.utc)

    for confirmation in confirmations:
        confirmation.used_at = now
