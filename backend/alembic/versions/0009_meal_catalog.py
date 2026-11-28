"""Add reviewed meal catalog storage from the deployed backend history.

Revision ID: 0009_meal_catalog
Revises: 0008_iot_devices
Create Date: 2026-11-05
"""

import sqlalchemy as sa
from alembic import op

revision = "0009_meal_catalog"
down_revision = "0008_iot_devices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("meal_catalog"):
        existing_columns = {column["name"] for column in inspector.get_columns("meal_catalog")}
        required_columns = {
            "code",
            "meal_type",
            "meal_name",
            "calories",
            "protein",
            "is_plan_eligible",
            "nutrition_status",
            "constraint_metadata_status",
            "metadata_status",
        }
        if not required_columns.issubset(existing_columns):
            raise RuntimeError(
                "partial meal catalog schema found; refusing to mark migration applied"
            )
        return
    op.create_table(
        "meal_catalog",
        sa.Column("code", sa.String(length=200), nullable=False),
        sa.Column("meal_type", sa.Text(), nullable=False),
        sa.Column("meal_name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("cooking_instructions", sa.Text(), nullable=False),
        sa.Column("calories", sa.Integer(), nullable=False),
        sa.Column("protein", sa.Float(), nullable=False),
        sa.Column("carbs", sa.Float(), nullable=False),
        sa.Column("fat", sa.Float(), nullable=False),
        sa.Column("fiber", sa.Float(), nullable=False),
        sa.Column("water_ml", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("health_topic_code", sa.Text(), nullable=True),
        sa.Column("health_topic_name", sa.Text(), nullable=True),
        sa.Column("health_topic_description", sa.Text(), nullable=True),
        sa.Column("chapter_number", sa.Integer(), nullable=True),
        sa.Column("chapter_name", sa.Text(), nullable=True),
        sa.Column("ingredients_json", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column("cooking_steps_json", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column("benefits", sa.Text(), nullable=True),
        sa.Column("serving_size", sa.Text(), nullable=True),
        sa.Column("allergen_tags_json", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column(
            "avoid_condition_tags_json",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "nutrition_status",
            sa.Text(),
            server_default=sa.text("'missing_source_data'"),
            nullable=False,
        ),
        sa.Column(
            "constraint_metadata_status",
            sa.Text(),
            server_default=sa.text("'awaiting_professional_review'"),
            nullable=False,
        ),
        sa.Column(
            "metadata_status",
            sa.Text(),
            server_default=sa.text("'source_imported'"),
            nullable=False,
        ),
        sa.Column(
            "is_plan_eligible", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("source_name", sa.Text(), nullable=True),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("source_chapter", sa.Text(), nullable=True),
        sa.Column("source_topic", sa.Text(), nullable=True),
        sa.Column("source_recipe_order", sa.Integer(), nullable=True),
        sa.Column("source_hash", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("sugar_g", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("saturated_fat_g", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("sodium_mg", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("cholesterol_mg", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("potassium_mg", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("calcium_mg", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("iron_mg", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.CheckConstraint(
            "calories >= 0 AND protein >= 0 AND carbs >= 0 AND fat >= 0 "
            "AND fiber >= 0 AND water_ml >= 0 "
            "AND (sugar_g IS NULL OR sugar_g >= 0) "
            "AND (saturated_fat_g IS NULL OR saturated_fat_g >= 0) "
            "AND (sodium_mg IS NULL OR sodium_mg >= 0) "
            "AND (cholesterol_mg IS NULL OR cholesterol_mg >= 0) "
            "AND (potassium_mg IS NULL OR potassium_mg >= 0) "
            "AND (calcium_mg IS NULL OR calcium_mg >= 0) "
            "AND (iron_mg IS NULL OR iron_mg >= 0)",
            name="ck_meal_catalog_nutrition_nonnegative",
        ),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_index(
        "ix_meal_catalog_active_type_code",
        "meal_catalog",
        ["is_active", "meal_type", "code"],
    )


def downgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("meal_catalog"):
        return
    op.drop_index("ix_meal_catalog_active_type_code", table_name="meal_catalog")
    op.drop_table("meal_catalog")
