"""Add same-origin app destinations to web push reminders."""

import sqlalchemy as sa
from alembic import op

revision = "0012_web_push_target_path"
down_revision = "0011_merge_prod_histories"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "web_push_reminders",
        sa.Column("target_path", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("web_push_reminders", "target_path")
