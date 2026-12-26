
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import (
    Cart,
    CartItem,
    Confirmation,
    Dish,
    Restaurant,
    UserAddress,
    User,
    Order,
    OrderItem,
)

from app.services.delivery_service import calculate_delivery_details
from app.services.cart_service import validate_dish_for_user


def preview_order(db: Session, user_id: int):
    # 1. Find the user's active cart.
    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == user_id,
            Cart.status == "ACTIVE",
        )
        .first()
    )

    if cart is None:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    cart_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )

    if not cart_items:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    # 2. Get the user's default delivery address.
    address = (
        db.query(UserAddress)
        .filter(
            UserAddress.user_id == user_id,
            UserAddress.is_default.is_(True),
        )
        .first()
    )

    if address is None:
        raise HTTPException(
            status_code=400,
            detail="Please add a default delivery address",
        )

    # 3. Validate cart dishes and restaurant.
    first_dish = db.query(Dish).filter(
        Dish.id == cart_items[0].dish_id
    ).first()

    if first_dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == first_dish.restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed",
        )

    items = []
    subtotal = 0
    total_quantity = 0
    preparation_minutes = 0

    for cart_item in cart_items:
        dish = db.query(Dish).filter(
            Dish.id == cart_item.dish_id
        ).first()

        if dish is None or dish.restaurant_id != restaurant.id:
            raise HTTPException(
                status_code=400,
                detail="Invalid cart item or mixed restaurant cart",
            )

        item_subtotal = round(dish.price * cart_item.quantity, 2)
        subtotal += item_subtotal
        total_quantity += cart_item.quantity

        preparation_minutes = max(
            preparation_minutes,
            dish.prep_minutes,
        )

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": item_subtotal,
        })

    # 4. Calculate delivery ETA and fee.
    try:
        delivery = calculate_delivery_details(
            restaurant_latitude=restaurant.latitude,
            restaurant_longitude=restaurant.longitude,
            customer_latitude=address.latitude,
            customer_longitude=address.longitude,
            preparation_minutes=preparation_minutes,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    # 5. Generate a confirmation token valid for five minutes.
    confirmation_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    confirmation = Confirmation(
        user_id=user_id,
        cart_id=cart.id,
        confirmation_token=confirmation_token,
        expires_at=expires_at,
    )

    db.add(confirmation)
    db.commit()

    # 6. Return preview. No order is created here.
    return {
        "confirmation_token": confirmation_token,
        "expires_at": expires_at,
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "delivery_address": address.address,
        "delivery_city": address.city,
        "delivery_eta_minutes": delivery["delivery_eta_minutes"],
        "items": items,
        "item_count": total_quantity,
        "subtotal": round(subtotal, 2),
        "delivery_fee": delivery["delivery_fee"],
        "total_amount": round(subtotal + delivery["delivery_fee"], 2),
    }

  
ORDER_STATUSES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]


def make_utc_aware(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def place_order(
    db: Session,
    user: User,
    confirmation_token: str,
    confirm_high_value: bool = False,
):
    confirmation = (
        db.query(Confirmation)
        .filter(
            Confirmation.confirmation_token == confirmation_token,
            Confirmation.user_id == user.id,
        )
        .first()
    )

    if confirmation is None:
        raise HTTPException(status_code=400, detail="Invalid confirmation token")

    if confirmation.used_at is not None:
        raise HTTPException(status_code=400, detail="Confirmation already used or invalidated")

    if make_utc_aware(confirmation.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Confirmation expired. Preview again.")

    cart = (
        db.query(Cart)
        .filter(
            Cart.id == confirmation.cart_id,
            Cart.user_id == user.id,
            Cart.status == "ACTIVE",
        )
        .first()
    )

    if cart is None:
        raise HTTPException(status_code=400, detail="Confirmed cart is no longer active")

    cart_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )

    if not cart_items:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    address = (
        db.query(UserAddress)
        .filter(
            UserAddress.user_id == user.id,
            UserAddress.is_default.is_(True),
        )
        .first()
    )

    if address is None:
        raise HTTPException(status_code=400, detail="Default address not found")

    first_dish = db.query(Dish).filter(
        Dish.id == cart_items[0].dish_id
    ).first()

    if first_dish is None:
        raise HTTPException(status_code=400, detail="Dish not found")

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == first_dish.restaurant_id
    ).first()

    if restaurant is None or not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant unavailable")

    subtotal = 0
    preparation_minutes = 0
    order_items = []

    for cart_item in cart_items:
        dish = db.query(Dish).filter(
            Dish.id == cart_item.dish_id
        ).first()

        if dish is None or dish.restaurant_id != restaurant.id:
            raise HTTPException(status_code=400, detail="Invalid or mixed restaurant cart")

        validate_dish_for_user(dish, user)

        item_subtotal = round(dish.price * cart_item.quantity, 2)
        subtotal += item_subtotal
        preparation_minutes = max(preparation_minutes, dish.prep_minutes)

        order_items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": item_subtotal,
        })

    try:
        delivery = calculate_delivery_details(
            restaurant_latitude=restaurant.latitude,
            restaurant_longitude=restaurant.longitude,
            customer_latitude=address.latitude,
            customer_longitude=address.longitude,
            preparation_minutes=preparation_minutes,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    total_amount = round(subtotal + delivery["delivery_fee"], 2)

    if total_amount > 2000 and not confirm_high_value:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Additional confirmation required for orders above ₹2,000",
                "total_amount": total_amount,
                "requires_additional_confirmation": True,
            },
        )

    try:
        order = Order(
            user_id=user.id,
            address_id=address.id,
            status="PLACED",
            total_amount=total_amount,
        )

        db.add(order)
        db.flush()

        for item in order_items:
            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=item["dish_id"],
                    dish_name=item["dish_name"],
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                    subtotal=item["subtotal"],
                )
            )

        confirmation.used_at = datetime.now(timezone.utc)
        cart.status = "ORDERED"

        db.commit()
        db.refresh(order)

        return {
            "id": order.id,
            "status": order.status,
            "total_amount": order.total_amount,
            "items": order_items,
            "created_at": order.created_at,
        }

    except Exception:
        db.rollback()
        raise


def get_order(db: Session, user_id: int, order_id: int):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user_id,
    ).first()

    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "created_at": order.created_at,
    }


def cancel_order(db: Session, user_id: int, order_id: int):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user_id,
    ).first()

    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel order in {order.status} status",
        )

    order.status = "CANCELLED"
    db.commit()
    db.refresh(order)

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "created_at": order.created_at,
    }


def simulate_order_status(db: Session, user_id: int, order_id: int):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user_id,
    ).first()

    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status in {"DELIVERED", "CANCELLED"}:
        raise HTTPException(
            status_code=400,
            detail=f"Order is already {order.status}",
        )

    current_index = ORDER_STATUSES.index(order.status)
    order.status = ORDER_STATUSES[current_index + 1]

    db.commit()
    db.refresh(order)

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "created_at": order.created_at,
    }

