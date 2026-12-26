
import math


def calculate_distance_km(
    restaurant_latitude: float,
    restaurant_longitude: float,
    customer_latitude: float,
    customer_longitude: float,
) -> float:
    """Calculate straight-line distance using the Haversine formula."""

    earth_radius_km = 6371.0

    lat1 = math.radians(restaurant_latitude)
    lat2 = math.radians(customer_latitude)

    delta_lat = math.radians(customer_latitude - restaurant_latitude)
    delta_lon = math.radians(customer_longitude - restaurant_longitude)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return round(earth_radius_km * c, 2)


def calculate_delivery_details(
    restaurant_latitude: float,
    restaurant_longitude: float,
    customer_latitude: float,
    customer_longitude: float,
    preparation_minutes: int,
):
    """Calculate estimated delivery time and delivery fee."""

    distance_km = calculate_distance_km(
        restaurant_latitude,
        restaurant_longitude,
        customer_latitude,
        customer_longitude,
    )

    if distance_km > 15:
      raise ValueError(
        "Restaurant is outside the delivery service area"
    )

    # Assume average delivery speed of 20 km/hour.
    travel_minutes = math.ceil((distance_km / 20) * 60)

    delivery_eta_minutes = preparation_minutes + travel_minutes

    # Simple distance-based delivery fee.
    delivery_fee = round(30 + distance_km * 5, 2)

    return {
        "distance_km": distance_km,
        "preparation_minutes": preparation_minutes,
        "travel_minutes": travel_minutes,
        "delivery_eta_minutes": delivery_eta_minutes,
        "delivery_fee": delivery_fee,
    }
