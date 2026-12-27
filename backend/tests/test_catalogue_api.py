def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_search_restaurants_by_city(client):
    response = client.get(
        "/api/v1/restaurants",
        params={
            "city": "Delhi",
            "page": 1,
            "page_size": 5,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 20
    assert len(data["items"]) == 5

    for restaurant in data["items"]:
        assert restaurant["city"] == "Delhi"


def test_city_search_is_case_insensitive(client):
    response = client.get(
        "/api/v1/restaurants",
        params={"city": "delhi"},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 20


def test_restaurant_pagination(client):
    first_page = client.get(
        "/api/v1/restaurants",
        params={"city": "Delhi", "page": 1, "page_size": 10},
    )

    second_page = client.get(
        "/api/v1/restaurants",
        params={"city": "Delhi", "page": 2, "page_size": 10},
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200

    first_ids = {
        item["id"] for item in first_page.json()["items"]
    }

    second_ids = {
        item["id"] for item in second_page.json()["items"]
    }

    assert len(first_ids) == 10
    assert len(second_ids) == 10
    assert first_ids.isdisjoint(second_ids)


def test_minimum_rating_filter(client):
    response = client.get(
        "/api/v1/restaurants",
        params={"min_rating": 4.5},
    )

    assert response.status_code == 200

    for restaurant in response.json()["items"]:
        assert restaurant["rating"] >= 4.5


def test_restaurant_menu(client):
    response = client.get(
        "/api/v1/restaurants/R001/menu"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["restaurant"]["id"] == "R001"
    assert data["total"] == 25
    assert len(data["items"]) == 25


def test_unknown_restaurant_returns_404(client):
    response = client.get(
        "/api/v1/restaurants/R999/menu"
    )

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_vegetarian_price_spice_and_allergen_filters(client):
    response = client.get(
        "/api/v1/restaurants/R001/menu",
        params={
            "veg_type": "veg",
            "max_price": 500,
            "max_spice_level": 3,
            "exclude_allergens": "peanut",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == len(data["items"])
    assert data["total"] > 0

    for dish in data["items"]:
        assert dish["veg_type"] == "veg"
        assert dish["price"] <= 500
        assert dish["spice_level"] <= 3
        assert "peanut" not in dish["allergens"]


def test_multiple_allergen_exclusions(client):
    response = client.get(
        "/api/v1/restaurants/R001/menu",
        params=[
            ("exclude_allergens", "peanut"),
            ("exclude_allergens", "dairy"),
        ],
    )

    assert response.status_code == 200

    for dish in response.json()["items"]:
        assert "peanut" not in dish["allergens"]
        assert "dairy" not in dish["allergens"]


def test_invalid_spice_level_returns_422(client):
    response = client.get(
        "/api/v1/restaurants/R001/menu",
        params={"max_spice_level": 6},
    )

    assert response.status_code == 422


def test_invalid_vegetarian_type_returns_422(client):
    response = client.get(
        "/api/v1/restaurants/R001/menu",
        params={"veg_type": "vegetarian"},
    )

    assert response.status_code == 422