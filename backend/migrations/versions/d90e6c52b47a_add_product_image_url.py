"""Add an optional image URL to products."""

from alembic import op
import sqlalchemy as sa


revision: str = "d90e6c52b47a"
down_revision: str | None = "a61d89c24012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("image_url", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("products", "image_url")
