from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError

from app.db import SessionLocal
from app.models.catalogue import Dish, Restaurant


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"
RESTAURANTS_FILE = DATA_DIR / "restaurants.json"
DISHES_FILE = DATA_DIR / "dishes.json"

EXPECTED_RESTAURANTS = 120
EXPECTED_DISHES = 3000
ALLOWED_VEG_TYPES = {"veg", "nonveg", "egg"}
ALLOWED_ALLERGENS = {
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
}
OPEN_HOURS_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")

RESTAURANT_FIELDS = {
    "id", "name", "city", "cuisine", "description", "lat", "lng",
    "rating", "open_hours", "is_open", "price_band",
}
DISH_FIELDS = {
    "id", "restaurant_id", "name", "veg_type", "jain_friendly",
    "spice_level", "allergens", "price", "prep_minutes", "rating",
}


def load_json_records(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required dataset file was not found: {path}")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read valid UTF-8 JSON from {path.name}: {exc}") from exc

    if not isinstance(payload, list):
        raise ValueError(f"Expected a JSON array in {path.name}.")

    if any(not isinstance(item, dict) for item in payload):
        raise ValueError(f"Every item in {path.name} must be a JSON object.")

    return payload


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_integer(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_catalogue(
    restaurants: list[dict[str, Any]],
    dishes: list[dict[str, Any]],
) -> None:
    errors: list[str] = []

    if len(restaurants) != EXPECTED_RESTAURANTS:
        errors.append(
            f"Expected {EXPECTED_RESTAURANTS} restaurants; found {len(restaurants)}."
        )
    if len(dishes) != EXPECTED_DISHES:
        errors.append(f"Expected {EXPECTED_DISHES} dishes; found {len(dishes)}.")

    restaurant_ids: set[str] = set()
    dish_ids: set[str] = set()
    restaurant_dish_counts: Counter[str] = Counter()

    for index, row in enumerate(restaurants, start=1):
        prefix = f"restaurants.json record {index}"
        missing = RESTAURANT_FIELDS - row.keys()
        extra = row.keys() - RESTAURANT_FIELDS
        if missing:
            errors.append(f"{prefix}: missing fields {sorted(missing)}.")
        if extra:
            errors.append(f"{prefix}: unexpected fields {sorted(extra)}.")

        rid = row.get("id")
        if not isinstance(rid, str) or not rid or len(rid) > 10:
            errors.append(f"{prefix}: id must be a non-empty string of at most 10 characters.")
        elif rid in restaurant_ids:
            errors.append(f"{prefix}: duplicate restaurant id {rid!r}.")
        else:
            restaurant_ids.add(rid)

        for field, max_length in (("name", 120), ("city", 50), ("cuisine", 50), ("description", None)):
            value = row.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{prefix}: {field} must be a non-empty string.")
            elif max_length is not None and len(value) > max_length:
                errors.append(f"{prefix}: {field} exceeds {max_length} characters.")

        for field in ("lat", "lng", "rating"):
            value = row.get(field)
            if not _is_number(value):
                errors.append(f"{prefix}: {field} must be a finite number.")

        if _is_number(row.get("lat")) and not -90 <= row["lat"] <= 90:
            errors.append(f"{prefix}: latitude is outside -90..90.")
        if _is_number(row.get("lng")) and not -180 <= row["lng"] <= 180:
            errors.append(f"{prefix}: longitude is outside -180..180.")
        if _is_number(row.get("rating")) and not 0 <= row["rating"] <= 5:
            errors.append(f"{prefix}: rating is outside 0..5.")

        if not isinstance(row.get("open_hours"), str) or not OPEN_HOURS_PATTERN.fullmatch(row["open_hours"]):
            errors.append(f"{prefix}: open_hours must use HH:MM-HH:MM format.")
        if not isinstance(row.get("is_open"), bool):
            errors.append(f"{prefix}: is_open must be a boolean.")
        if not _is_integer(row.get("price_band")) or row["price_band"] < 1:
            errors.append(f"{prefix}: price_band must be a positive integer.")

    for index, row in enumerate(dishes, start=1):
        prefix = f"dishes.json record {index}"
        missing = DISH_FIELDS - row.keys()
        extra = row.keys() - DISH_FIELDS
        if missing:
            errors.append(f"{prefix}: missing fields {sorted(missing)}.")
        if extra:
            errors.append(f"{prefix}: unexpected fields {sorted(extra)}.")

        did = row.get("id")
        if not isinstance(did, str) or not did or len(did) > 10:
            errors.append(f"{prefix}: id must be a non-empty string of at most 10 characters.")
        elif did in dish_ids:
            errors.append(f"{prefix}: duplicate dish id {did!r}.")
        else:
            dish_ids.add(did)

        rid = row.get("restaurant_id")
        if not isinstance(rid, str) or rid not in restaurant_ids:
            errors.append(f"{prefix}: restaurant_id {rid!r} does not reference a dataset restaurant.")
        else:
            restaurant_dish_counts[rid] += 1

        name = row.get("name")
        if not isinstance(name, str) or not name.strip() or len(name) > 120:
            errors.append(f"{prefix}: name must be a non-empty string of at most 120 characters.")

        veg_type = row.get("veg_type")
        if veg_type not in ALLOWED_VEG_TYPES:
            errors.append(f"{prefix}: unsupported veg_type {veg_type!r}.")

        if not isinstance(row.get("jain_friendly"), bool):
            errors.append(f"{prefix}: jain_friendly must be a boolean.")

        spice = row.get("spice_level")
        if not _is_integer(spice) or not 0 <= spice <= 5:
            errors.append(f"{prefix}: spice_level must be an integer from 0 to 5.")

        allergens = row.get("allergens")
        if not isinstance(allergens, list) or any(not isinstance(a, str) for a in allergens):
            errors.append(f"{prefix}: allergens must be a list of strings.")
        elif any(a not in ALLOWED_ALLERGENS for a in allergens):
            invalid = sorted(set(allergens) - ALLOWED_ALLERGENS)
            errors.append(f"{prefix}: unknown allergen values {invalid}.")
        elif len(allergens) != len(set(allergens)):
            errors.append(f"{prefix}: allergens contains duplicate values.")

        price = row.get("price")
        if not _is_integer(price) or price < 0:
            errors.append(f"{prefix}: price must be a non-negative integer in rupees.")

        prep = row.get("prep_minutes")
        if not _is_integer(prep) or prep < 0:
            errors.append(f"{prefix}: prep_minutes must be a non-negative integer.")

        rating = row.get("rating")
        if not _is_number(rating) or not 0 <= rating <= 5:
            errors.append(f"{prefix}: rating must be a number from 0 to 5.")

    wrong_counts = {
        rid: count
        for rid, count in restaurant_dish_counts.items()
        if count != 25
    }
    if wrong_counts:
        examples = list(wrong_counts.items())[:10]
        errors.append(
            "Expected 25 dishes per restaurant; mismatches include "
            f"{examples}."
        )

    restaurants_without_dishes = sorted(restaurant_ids - restaurant_dish_counts.keys())
    if restaurants_without_dishes:
        errors.append(
            "Restaurants without dishes: "
            f"{restaurants_without_dishes[:10]}."
        )

    if errors:
        shown = "\n".join(f"- {message}" for message in errors[:50])
        remainder = len(errors) - 50
        if remainder > 0:
            shown += f"\n- ... and {remainder} more validation error(s)."
        raise ValueError("Dataset validation failed:\n" + shown)


def _chunks(records: list[dict[str, Any]], batch_size: int):
    for start in range(0, len(records), batch_size):
        yield records[start : start + batch_size]


def upsert_records(session, model, records: list[dict[str, Any]], batch_size: int) -> None:
    table = model.__table__
    update_columns = [column.name for column in table.columns if column.name != "id"]

    for batch in _chunks(records, batch_size):
        statement = pg_insert(table).values(batch)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.id],
            set_={column: getattr(statement.excluded, column) for column in update_columns},
        )
        session.execute(statement)


def apply_seed(
    restaurants: list[dict[str, Any]],
    dishes: list[dict[str, Any]],
    batch_size: int,
) -> None:
    # Both catalogue imports share one transaction. A failure rolls both back.
    with SessionLocal.begin() as session:
        upsert_records(session, Restaurant, restaurants, batch_size)
        upsert_records(session, Dish, dishes, batch_size)


def verify_seed(
    restaurants: list[dict[str, Any]],
    dishes: list[dict[str, Any]],
) -> tuple[int, int, int, int]:
    restaurant_ids = [row["id"] for row in restaurants]
    dish_ids = [row["id"] for row in dishes]

    with SessionLocal() as session:
        seeded_restaurants = session.scalar(
            select(func.count()).select_from(Restaurant).where(Restaurant.id.in_(restaurant_ids))
        ) or 0
        seeded_dishes = session.scalar(
            select(func.count()).select_from(Dish).where(Dish.id.in_(dish_ids))
        ) or 0
        total_restaurants = session.scalar(select(func.count()).select_from(Restaurant)) or 0
        total_dishes = session.scalar(select(func.count()).select_from(Dish)) or 0

    return seeded_restaurants, seeded_dishes, total_restaurants, total_dishes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate and seed the Twiggy restaurant and dish catalogue."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the validated catalogue to PostgreSQL. Without this flag, only validate the dataset.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Number of records per PostgreSQL upsert batch (default: 500).",
    )
    args = parser.parse_args()

    if args.batch_size < 1:
        parser.error("--batch-size must be at least 1")

    try:
        restaurants = load_json_records(RESTAURANTS_FILE)
        dishes = load_json_records(DISHES_FILE)
        validate_catalogue(restaurants, dishes)
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    print("Dataset validation passed.")
    print(f"Restaurants: {len(restaurants)}")
    print(f"Dishes:      {len(dishes)}")
    print(f"Restaurant cities: {len({row['city'] for row in restaurants})}")
    print(f"Allergens: {', '.join(sorted({a for row in dishes for a in row['allergens']}))}")

    if not args.apply:
        print("\nDry run only. No database changes were made.")
        print("Run with --apply to upsert the validated records into Neon PostgreSQL.")
        return 0

    try:
        apply_seed(restaurants, dishes, args.batch_size)
        seeded_restaurants, seeded_dishes, total_restaurants, total_dishes = verify_seed(
            restaurants, dishes
        )
    except SQLAlchemyError as exc:
        print(
            "Database seeding failed. The transaction was rolled back. "
            f"Database error: {exc.__class__.__name__}",
            file=sys.stderr,
        )
        return 1

    print("\nDatabase verification:")
    print(f"Dataset restaurants present: {seeded_restaurants}/{len(restaurants)}")
    print(f"Dataset dishes present:      {seeded_dishes}/{len(dishes)}")
    print(f"Total restaurants in table:  {total_restaurants}")
    print(f"Total dishes in table:       {total_dishes}")

    if seeded_restaurants != len(restaurants) or seeded_dishes != len(dishes):
        print("Verification failed: not all dataset IDs were found in the database.", file=sys.stderr)
        return 1

    print("\nCatalogue seeding completed and verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
