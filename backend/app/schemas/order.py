from datetime import datetime

from pydantic import BaseModel, Field


class OrderItemPreview(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    subtotal: float


class OrderPreviewResponse(BaseModel):
    confirmation_token: str
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    delivery_city: str
    delivery_eta_minutes: int
    items: list[OrderItemPreview]
    item_count: int
    subtotal: float
    delivery_fee: float
    total_amount: float


class PlaceOrderRequest(BaseModel):
    confirmation_token: str = Field(min_length=1)
    confirm_high_value: bool = False


class OrderItemResponse(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    subtotal: float


class OrderResponse(BaseModel):
    id: int
    status: str
    total_amount: float
    items: list[OrderItemResponse]
    created_at: datetime


class OrderStatusResponse(BaseModel):
    order_id: int
    status: str
    total_amount: float
    created_at: datetime