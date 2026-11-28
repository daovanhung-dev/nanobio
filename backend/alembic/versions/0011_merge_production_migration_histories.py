"""Merge the main branch and production migration histories.

Revision ID: 0011_merge_prod_histories
Revises: 0009_merge_iot_web_push, 0010_web_push
Create Date: 2026-11-27
"""

revision = "0011_merge_prod_histories"
down_revision = ("0009_merge_iot_web_push", "0010_web_push")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
