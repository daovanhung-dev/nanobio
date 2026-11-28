from sqlalchemy import func, select
from sqlalchemy.orm import Session

from nanobio_backend.db.models import MealCatalog


def list_eligible_meals(
    db: Session,
    *,
    limit: int,
    offset: int,
    meal_type: str | None,
    health_topic_code: str | None,
) -> tuple[list[MealCatalog], int]:
    eligible = (
        MealCatalog.is_active.is_(True),
        MealCatalog.is_plan_eligible.is_(True),
        MealCatalog.nutrition_status == "approved",
        MealCatalog.constraint_metadata_status == "approved",
        MealCatalog.metadata_status == "approved",
    )
    statement = select(MealCatalog).where(*eligible)
    count_statement = select(func.count()).select_from(MealCatalog).where(*eligible)
    if meal_type is not None:
        statement = statement.where(MealCatalog.meal_type == meal_type)
        count_statement = count_statement.where(MealCatalog.meal_type == meal_type)
    if health_topic_code is not None:
        statement = statement.where(MealCatalog.health_topic_code == health_topic_code)
        count_statement = count_statement.where(MealCatalog.health_topic_code == health_topic_code)
    statement = statement.order_by(MealCatalog.code).limit(limit).offset(offset)
    return list(db.scalars(statement)), int(db.scalar(count_statement) or 0)
