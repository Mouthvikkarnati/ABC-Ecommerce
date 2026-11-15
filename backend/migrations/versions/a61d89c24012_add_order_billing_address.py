"""Persist billing addresses for completed orders."""

from alembic import op
import sqlalchemy as sa


revision: str = "a61d89c24012"
down_revision: str = "f7e26f920101"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("billing_address", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("orders", "billing_address")
