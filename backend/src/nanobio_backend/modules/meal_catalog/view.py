from sqlalchemy.orm import Session

from nanobio_backend.modules.meal_catalog import query
from nanobio_backend.modules.meal_catalog.models import MealCatalogItem


def list_eligible_meals(
    db: Session,
    *,
    limit: int,
    offset: int,
    meal_type: str | None,
    health_topic_code: str | None,
) -> tuple[list[dict[str, object]], int]:
    rows, total = query.list_eligible_meals(
        db,
        limit=limit,
        offset=offset,
        meal_type=meal_type,
        health_topic_code=health_topic_code,
    )
    items = [MealCatalogItem.model_validate(row).model_dump(mode="json") for row in rows]
    return items, total
