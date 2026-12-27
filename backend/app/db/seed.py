import json
from pathlib import Path

from app.db.database import Base, engine, SessionLocal
from app.models import Restaurant, Dish


# Locate the dataset directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATASET_DIR = PROJECT_ROOT / "dataset" / "twiggy_genie_v1"


def load_json(filename):
    """Read and return JSON data from a dataset file."""
    file_path = DATASET_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_restaurants(db, restaurants):
    """Insert or update restaurant records."""

    for item in restaurants:
        restaurant = Restaurant(
            id=item["id"],
            name=item["name"],
            city=item["city"],
            cuisine=item["cuisine"],
            description=item["description"],
            latitude=item["lat"],
            longitude=item["lng"],
            rating=item["rating"],
            open_hours=item["open_hours"],
            is_open=item["is_open"],
            price_band=item["price_band"],
        )

        db.merge(restaurant)

    print(f"Processed {len(restaurants)} restaurants.")


def seed_dishes(db, dishes):
    """Insert or update dish records."""

    for item in dishes:
        dish = Dish(
            id=item["id"],
            restaurant_id=item["restaurant_id"],
            name=item["name"],
            veg_type=item["veg_type"],
            jain_friendly=item["jain_friendly"],
            spice_level=item["spice_level"],
            allergens=json.dumps(item["allergens"]),
            price=item["price"],
            prep_minutes=item["prep_minutes"],
            rating=item["rating"],
        )

        db.merge(dish)

    print(f"Processed {len(dishes)} dishes.")


def seed_database():
    """Load restaurant and dish data into the configured database."""

    Base.metadata.create_all(bind=engine)

    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    db = SessionLocal()

    try:
        seed_restaurants(db, restaurants)
        seed_dishes(db, dishes)

        db.commit()

        print("\nDatabase seeding completed successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()