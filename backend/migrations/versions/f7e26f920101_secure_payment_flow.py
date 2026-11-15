"""Add durable checkout snapshots and idempotent payment results."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "f7e26f920101"
down_revision: Union[str, Sequence[str], None] = "c90b218c4e71"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    attempt_columns = {
        column["name"] for column in inspector.get_columns("checkout_attempts")
    }
    if "verification_id" not in attempt_columns:
        op.add_column(
            "checkout_attempts",
            sa.Column("verification_id", sa.String(length=5), nullable=True),
        )
    if "stock_reserved" not in attempt_columns:
        op.add_column(
            "checkout_attempts",
            sa.Column(
                "stock_reserved",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
        )
    if "order_status" not in {
        column["name"] for column in inspector.get_columns("orders")
    }:
        op.add_column(
            "orders",
            sa.Column(
                "order_status",
                sa.String(length=20),
                nullable=False,
                server_default="PENDING",
            ),
        )

    indexes = {index["name"] for index in inspector.get_indexes("checkout_attempts")}
    if "uq_checkout_active_user" in indexes:
        op.drop_index("uq_checkout_active_user", table_name="checkout_attempts")
    if not any(
        index.get("unique")
        and index.get("column_names") == ["verification_id"]
        for index in inspect(bind).get_indexes("checkout_attempts")
    ):
        op.create_index(
            "uq_checkout_attempt_verification_id",
            "checkout_attempts",
            ["verification_id"],
            unique=True,
        )
    op.create_index(
        "uq_checkout_active_user",
        "checkout_attempts",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('AWAITING_PAYMENT','PAYMENT_PENDING','FINALIZING')"
        ),
        sqlite_where=sa.text(
            "status IN ('AWAITING_PAYMENT','PAYMENT_PENDING','FINALIZING')"
        ),
    )
    inspector = inspect(bind)
    if not inspector.has_table("checkout_items"):
        op.create_table(
            "checkout_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("checkout_attempt_id", sa.Integer(), nullable=False),
            sa.Column("product_id", sa.Integer(), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
            sa.ForeignKeyConstraint(
                ["checkout_attempt_id"], ["checkout_attempts.id"]
            ),
            sa.ForeignKeyConstraint(["product_id"], ["products.product_id"]),
            sa.UniqueConstraint(
                "checkout_attempt_id",
                "product_id",
                name="uq_checkout_item_product",
            ),
        )
        op.create_index(
            "ix_checkout_items_checkout_attempt_id",
            "checkout_items",
            ["checkout_attempt_id"],
        )

    inspector = inspect(bind)
    if not inspector.has_table("payments"):
        op.create_table(
            "payments",
            sa.Column("Payment_id", sa.Integer(), primary_key=True),
            sa.Column("order_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("payment_status", sa.String(), nullable=False),
            sa.Column("transaction_id", sa.String(50), nullable=True),
            sa.Column("utr_number", sa.String(20), nullable=True),
            sa.Column("payment_date", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.ForeignKeyConstraint(["order_id"], ["orders.order_id"]),
            sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
            sa.UniqueConstraint("order_id", name="uq_payment_order_id"),
            sa.UniqueConstraint("transaction_id"),
            sa.UniqueConstraint("utr_number"),
        )

    inspector = inspect(bind)
    if inspector.has_table("payment_verifications"):
        legacy_columns = {
            column["name"]
            for column in inspector.get_columns("payment_verifications")
        }
        if {"card_details", "billing_address"} & legacy_columns:
            op.drop_table("payment_verifications")
            inspector = inspect(bind)
    if not inspector.has_table("payment_verifications"):
        op.create_table(
            "payment_verifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("verification_id", sa.String(5), nullable=False),
            sa.Column("checkout_id", sa.String(100), nullable=False),
            sa.Column("card_last4", sa.String(4), nullable=False),
            sa.Column("status", sa.String(30), nullable=False),
            sa.Column("total_amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("transaction_id", sa.String(50), nullable=False),
            sa.Column("utr_number", sa.String(50), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column("payment_timestamp", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["checkout_id"], ["checkout_attempts.idempotency_key"]
            ),
            sa.UniqueConstraint("verification_id", name="uq_verification_id"),
            sa.UniqueConstraint("checkout_id", name="uq_checkout_verification"),
            sa.UniqueConstraint("transaction_id"),
            sa.UniqueConstraint("utr_number"),
        )
        op.create_index(
            "ix_payment_verifications_verification_id",
            "payment_verifications",
            ["verification_id"],
        )
        op.create_index(
            "ix_payment_verifications_checkout_id",
            "payment_verifications",
            ["checkout_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("payment_verifications"):
        op.drop_table("payment_verifications")
    if inspector.has_table("payments"):
        op.drop_table("payments")
    if inspector.has_table("checkout_items"):
        op.drop_table("checkout_items")
    if "uq_checkout_active_user" in {
        index["name"] for index in inspect(bind).get_indexes("checkout_attempts")
    }:
        op.drop_index("uq_checkout_active_user", table_name="checkout_attempts")
    if "uq_checkout_attempt_verification_id" in {
        index["name"] for index in inspect(bind).get_indexes("checkout_attempts")
    }:
        op.drop_index(
            "uq_checkout_attempt_verification_id",
            table_name="checkout_attempts",
        )
    if "verification_id" in {
        column["name"] for column in inspect(bind).get_columns("checkout_attempts")
    }:
        op.drop_column("checkout_attempts", "verification_id")
    if "stock_reserved" in {
        column["name"] for column in inspect(bind).get_columns("checkout_attempts")
    }:
        op.drop_column("checkout_attempts", "stock_reserved")
    if "order_status" in {
        column["name"] for column in inspect(bind).get_columns("orders")
    }:
        op.drop_column("orders", "order_status")