from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from nanobio_backend.core.database import get_db
from nanobio_backend.core.responses import success_response
from nanobio_backend.core.security import current_user
from nanobio_backend.db.models import User
from nanobio_backend.modules.meal_catalog import view

router = APIRouter()


@router.get("/meal-catalog")
def list_meal_catalog(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    meal_type: str | None = Query(default=None, min_length=1, max_length=64),
    health_topic_code: str | None = Query(default=None, min_length=1, max_length=128),
    _user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> Any:
    items, total = view.list_eligible_meals(
        db,
        limit=limit,
        offset=offset,
        meal_type=meal_type,
        health_topic_code=health_topic_code,
    )
    return success_response(
        request,
        items,
        business_code="MEAL_CATALOG_LISTED",
        message="Đã lấy danh sách món ăn.",
        meta={"limit": limit, "offset": offset, "total": total},
    )
