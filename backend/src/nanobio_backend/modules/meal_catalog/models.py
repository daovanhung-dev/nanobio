from typing import Any

from pydantic import BaseModel, ConfigDict


class MealCatalogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    meal_type: str
    meal_name: str
    description: str
    cooking_instructions: str
    calories: int
    protein: float
    carbs: float
    fat: float
    fiber: float
    water_ml: int
    health_topic_code: str | None
    health_topic_name: str | None
    health_topic_description: str | None
    chapter_number: int | None
    chapter_name: str | None
    ingredients_json: list[Any]
    cooking_steps_json: list[Any]
    benefits: str | None
    serving_size: str | None
    allergen_tags_json: list[Any]
    avoid_condition_tags_json: list[Any]
    nutrition_status: str
    constraint_metadata_status: str
    metadata_status: str
    is_plan_eligible: bool
    source_name: str | None
    source_page: int | None
    source_chapter: str | None
    source_topic: str | None
    source_recipe_order: int | None
    source_hash: str | None
    version: int
    sugar_g: float | None
    saturated_fat_g: float | None
    sodium_mg: float | None
    cholesterol_mg: float | None
    potassium_mg: float | None
    calcium_mg: float | None
    iron_mg: float | None
