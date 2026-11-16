"""Database operations for orders and order details."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.order import Order, OrderDetail


class OrderRepository:
    """Persist orders and retrieve their history and line items."""

    def __init__(self, db: Session):
        """Keep the session used by repository operations."""
        self.db = db

    def create_order(self, order: Order):
        """Stage a new order and return it before transaction commit."""
        self.db.add(order)
        self.db.flush()
        return order

    def create_order_details(self, details: list[OrderDetail]):
        """Stage order line items and return the supplied collection."""
        self.db.add_all(details)
        self.db.flush()
        return details

    def get_by_id(self, order_id: int):
        """Return an order by its primary key, if present."""
        return self.db.get(Order, order_id)

    def get_order_details(self, order_id: int):
        """Return all line items associated with an order."""
        query = select(OrderDetail).where(
            OrderDetail.order_id == order_id
        )
        return list(self.db.scalars(query).all())

    def get_all_orders(self):
        """Return all orders from newest to oldest."""
        query = (
            select(Order)
            .options(joinedload(Order.user))
            .order_by(Order.order_date.desc(), Order.order_id.desc())
        )
        return list(self.db.scalars(query).all())
