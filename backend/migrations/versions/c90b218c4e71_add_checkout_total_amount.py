"""add checkout total amount snapshot

Revision ID: c90b218c4e71
Revises: bdb7554f7b5e
Create Date: 2026-11-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "c90b218c4e71"
down_revision: Union[str, Sequence[str], None] = "bdb7554f7b5e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if not inspect(bind).has_table("checkout_attempts"):
        op.create_table(
            "checkout_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("order_id", sa.Integer(), nullable=True),
            sa.Column("idempotency_key", sa.String(length=100), nullable=False),
            sa.Column(
                "status",
                sa.String(length=50),
                nullable=False,
                server_default="AWAITING_PAYMENT",
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
            sa.ForeignKeyConstraint(["order_id"], ["orders.order_id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("idempotency_key"),
        )
    if "total_amount" not in {
        column["name"] for column in inspect(bind).get_columns("checkout_attempts")
    }:
        op.add_column(
            "checkout_attempts",
            sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        )


def downgrade() -> None:
    if inspect(op.get_bind()).has_table("checkout_attempts") and "total_amount" in {
        column["name"]
        for column in inspect(op.get_bind()).get_columns("checkout_attempts")
    }:
        op.drop_column("checkout_attempts", "total_amount")