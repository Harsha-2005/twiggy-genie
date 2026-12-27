
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query,
)
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.schemas.catalogue import (
    RestaurantMenuResponse,
    RestaurantRead,
    RestaurantSearchResponse,
    DishRead,
)
from app.services.catalogue import (
    search_restaurants,
    get_restaurant_menu,
)


router = APIRouter(
    prefix="/api/v1/restaurants",
    tags=["Restaurants and Menus"],
)


AllowedAllergen = Literal[
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
]


@router.get(
    "",
    response_model=RestaurantSearchResponse,
)
def list_restaurants(
    city: str | None = Query(
        default=None, min_length=1, max_length=50
    ),
    cuisine: str | None = Query(
        default=None, min_length=1, max_length=50
    ),
    search: str | None = Query(
        default=None, min_length=1, max_length=100
    ),
    min_rating: float | None = Query(
        default=None, ge=0, le=5
    ),
    open_only: bool = False,
    sort_by: Literal[
        "name", "rating", "price_band"
    ] = "rating",
    sort_order: Literal[
        "asc", "desc"
    ] = "desc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(
        default=20, ge=1, le=50
    ),
    db: Session = Depends(get_db),
):

    restaurants, total = search_restaurants(
        db,
        city=city,
        cuisine=cuisine,
        search=search,
        min_rating=min_rating,
        open_only=open_only,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )

    return RestaurantSearchResponse(
        items=[
            RestaurantRead.model_validate(item)
            for item in restaurants
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{restaurant_id}/menu",
    response_model=RestaurantMenuResponse,
)
def restaurant_menu(
    restaurant_id: str = Path(
        min_length=4, max_length=10
    ),
    veg_type: Literal[
        "veg", "egg", "nonveg"
    ] | None = None,
    jain_friendly: bool | None = None,
    max_price: int | None = Query(
        default=None, ge=0
    ),
    max_spice_level: int | None = Query(
        default=None, ge=0, le=5
    ),
    exclude_allergens: list[AllowedAllergen] = Query(
        default=[]
    ),
    db: Session = Depends(get_db),
):

    result = get_restaurant_menu(
        db,
        restaurant_id,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        max_price=max_price,
        max_spice_level=max_spice_level,
        exclude_allergens=list(exclude_allergens),
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )

    restaurant, dishes = result

    return RestaurantMenuResponse(
        restaurant=RestaurantRead.model_validate(restaurant),
        items=[
            DishRead.model_validate(item)
            for item in dishes
        ],
        total=len(dishes),
    )
