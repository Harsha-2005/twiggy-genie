
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.catalogue import Dish, Restaurant


def search_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    search: str | None = None,
    min_rating: float | None = None,
    open_only: bool = False,
    sort_by: str = "rating",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Restaurant], int]:

    conditions = []

    # Filter by city.
    if city:
        conditions.append(
            func.lower(Restaurant.city) == city.strip().lower()
        )

    # Filter by cuisine.
    if cuisine:
        conditions.append(
            func.lower(Restaurant.cuisine) == cuisine.strip().lower()
        )

    # Search restaurant names and descriptions.
    if search:
        escaped = (
            search.strip()
            .replace("\\", "\\\\")
            .replace("%", r"\%")
            .replace("_", r"\_")
        )
        pattern = f"%{escaped}%"

        conditions.append(
            or_(
                Restaurant.name.ilike(pattern, escape="\\"),
                Restaurant.description.ilike(pattern, escape="\\"),
            )
        )

    # Minimum rating.
    if min_rating is not None:
        conditions.append(Restaurant.rating >= min_rating)

    # Only restaurants marked open in the dataset.
    if open_only:
        conditions.append(Restaurant.is_open.is_(True))

    # Count matching restaurants before pagination.
    count_query = (
        select(func.count())
        .select_from(Restaurant)
        .where(*conditions)
    )

    total = db.scalar(count_query) or 0

    # Whitelist sorting columns.
    sort_columns = {
        "name": Restaurant.name,
        "rating": Restaurant.rating,
        "price_band": Restaurant.price_band,
    }

    sort_column = sort_columns[sort_by]

    if sort_order == "asc":
        ordering = sort_column.asc()
    else:
        ordering = sort_column.desc()

    # Apply pagination and retrieve results.
    query = (
        select(Restaurant)
        .where(*conditions)
        .order_by(ordering, Restaurant.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    restaurants = db.scalars(query).all()

    return list(restaurants), total


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    *,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
    max_price: int | None = None,
    max_spice_level: int | None = None,
    exclude_allergens: list[str] | None = None,
) -> tuple[Restaurant, list[Dish]] | None:

    # First check whether the restaurant exists.
    restaurant = db.get(Restaurant, restaurant_id)

    if restaurant is None:
        return None

    conditions = [
        Dish.restaurant_id == restaurant_id
    ]

    # Dietary filtering.
    if veg_type:
        conditions.append(Dish.veg_type == veg_type)

    if jain_friendly is not None:
        conditions.append(
            Dish.jain_friendly.is_(jain_friendly)
        )

    # Price filtering.
    if max_price is not None:
        conditions.append(Dish.price <= max_price)

    # Spice filtering.
    if max_spice_level is not None:
        conditions.append(
            Dish.spice_level <= max_spice_level
        )

    # Exclude any dish containing a selected allergen.
    if exclude_allergens:
        conditions.append(
            ~Dish.allergens.overlap(exclude_allergens)
        )

    query = (
        select(Dish)
        .where(*conditions)
        .order_by(Dish.rating.desc(), Dish.id.asc())
    )

    dishes = db.scalars(query).all()

    return restaurant, list(dishes)
