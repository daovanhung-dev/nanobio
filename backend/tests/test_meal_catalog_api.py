from nanobio_backend.db.models import MealCatalog


def _signup(client, phone: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/phone-signup",
        json={"phone": phone, "password": "StrongPass123", "full_name": "Nabi Test"},
    )
    assert response.status_code == 201
    data = response.json()["data"]
    return {"Authorization": f"Bearer {data['access_token']}"}


def _meal(
    code: str,
    *,
    meal_type: str = "breakfast",
    topic: str = "topic-a",
    is_active: bool = True,
    is_plan_eligible: bool = True,
    nutrition_status: str = "approved",
    constraint_metadata_status: str = "approved",
    metadata_status: str = "approved",
) -> MealCatalog:
    return MealCatalog(
        code=code,
        meal_type=meal_type,
        meal_name=f"Món {code}",
        description="Mô tả món ăn",
        cooking_instructions="Nấu chín và dùng nóng",
        calories=300,
        protein=15.0,
        carbs=40.0,
        fat=8.0,
        fiber=5.0,
        water_ml=250,
        is_active=is_active,
        health_topic_code=topic,
        ingredients_json=["gạo"],
        cooking_steps_json=["nấu"],
        allergen_tags_json=[],
        avoid_condition_tags_json=[],
        nutrition_status=nutrition_status,
        constraint_metadata_status=constraint_metadata_status,
        metadata_status=metadata_status,
        is_plan_eligible=is_plan_eligible,
    )


def test_meal_catalog_requires_an_authenticated_user(runtime) -> None:
    client, _, _ = runtime

    response = client.get("/api/v1/meal-catalog")

    assert response.status_code == 401
    assert response.json()["businessCode"] == "AUTHENTICATION_REQUIRED"


def test_meal_catalog_filters_to_approved_items_and_preserves_pagination(runtime) -> None:
    client, factory, _ = runtime
    headers = _signup(client, "0912345670")
    with factory() as db:
        db.add_all(
            [
                _meal("B001"),
                _meal("B002"),
                _meal("B003", is_active=False),
                _meal("B004", is_plan_eligible=False),
                _meal("B005", nutrition_status="awaiting_review"),
                _meal("B006", constraint_metadata_status="awaiting_professional_review"),
                _meal("B007", metadata_status="source_imported"),
                _meal("L001", meal_type="lunch"),
                _meal("T001", topic="topic-b"),
            ]
        )
        db.commit()

    response = client.get(
        "/api/v1/meal-catalog",
        params={
            "limit": 1,
            "offset": 1,
            "meal_type": "breakfast",
            "health_topic_code": "topic-a",
        },
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["businessCode"] == "MEAL_CATALOG_LISTED"
    assert payload["meta"] == {"limit": 1, "offset": 1, "total": 2}
    assert [item["code"] for item in payload["data"]] == ["B002"]
    assert payload["data"][0]["meal_name"] == "Món B002"


def test_meal_catalog_rejects_invalid_page_size(runtime) -> None:
    client, _, _ = runtime
    headers = _signup(client, "0912345671")

    response = client.get("/api/v1/meal-catalog", params={"limit": 101}, headers=headers)

    assert response.status_code == 422
