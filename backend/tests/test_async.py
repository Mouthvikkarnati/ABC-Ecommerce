"""Tests for asynchronous order history service."""

import asyncio
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models import Category, Order, OrderDetail, Product, User
from app.models.payment import Payment
from app.services.async_order_service import AsyncOrderService


@pytest.mark.parametrize("cancelled", [False, True])
def test_async_order_history_service_returns_persisted_payment_details(tmp_path, cancelled):
    """Test async order history service returns persisted payment details."""
    database_path = tmp_path / "async-order-history.db"
    async_url = f"sqlite+aiosqlite:///{database_path.as_posix()}"

    async def create_history():
        async_engine = create_async_engine(async_url)
        try:
            async with async_engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            async_factory = async_sessionmaker(
                async_engine,
                expire_on_commit=False,
            )
            async with async_factory() as db:
                user = User(
                    name="Order History User",
                    email="order-history@example.com",
                    password="hashed_password",
                    mobile="9876543210",
                )
                category = Category(category_name="Order History Category")
                db.add_all([user, category])
                await db.flush()
                product = Product(
                    product_name="Order History Product",
                    description="Purchased item",
                    category_id=category.category_id,
                    price=Decimal("9.50"),
                    available_quantity=4,
                    is_active=True,
                )
                order = Order(
                    user_id=user.user_id,
                    payment_method="Card",
                    total_amount=Decimal("9.50"),
                    order_status="PAID",
                    delivery_status="PENDING",
                    cancellation_status="CANCELLED" if cancelled else None,
                )
                db.add_all([product, order])
                await db.flush()
                db.add_all([
                    OrderDetail(
                        order_id=order.order_id,
                        product_id=product.product_id,
                        quantity=1,
                        price=Decimal("9.50"),
                    ),
                    Payment(
                        order_id=order.order_id,
                        user_id=user.user_id,
                        amount=Decimal("9.50"),
                        payment_status="SUCCESS",
                        transaction_id="TXN_HISTORY123",
                        utr_number="UTR_HISTORY123",
                    ),
                ])
                await db.commit()
                return await AsyncOrderService(db).get_by_user(user.user_id)
        finally:
            await async_engine.dispose()

    history = asyncio.run(create_history())
    assert len(history) == 1
    assert history[0]["transaction_id"] == "TXN_HISTORY123"
    assert history[0]["utr_number"] == "UTR_HISTORY123"
    assert history[0]["items"][0]["product_name"] == "Order History Product"
    assert history[0]["delivery_status"] == ("CANCELLED" if cancelled else "PENDING")
    assert not history[0]["can_return"]

