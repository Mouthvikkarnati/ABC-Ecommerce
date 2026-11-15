"""Database operations for shopping-cart items."""

from sqlalchemy import delete, select

from app.models.cart import CartItem


class CartRepository:
    """Read and persist cart items using a SQLAlchemy session."""

    def __init__(self, db):
        """Keep the session used by repository operations."""
        self.db = db

    def get_by_user(self, user_id):
        """Return all cart items belonging to a user."""
        return self.db.scalars(
            select(CartItem).where(CartItem.user_id == user_id)
        ).all()

    def get_by_id(self, cart_item_id):
        """Return a cart item by its primary key, if present."""
        return self.db.get(CartItem, cart_item_id)

    def get_user_product(self, user_id, product_id):
        """Return a user's cart entry for a product, if present."""
        return self.db.scalar(
            select(CartItem).where(
                CartItem.user_id == user_id,
                CartItem.product_id == product_id
            )
        )

    def create(self, item):
        """Insert and return a new cart item."""
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def save(self, item):
        """Commit and return changes to an existing cart item."""
        self.db.commit()
        self.db.refresh(item)
        return item

    def delete(self, item):
        """Delete a cart item and commit the transaction."""
        self.db.delete(item)
        self.db.commit()

    def clear_user_cart(self, user_id):
        """Delete all cart entries belonging to a user."""
        self.db.execute(
            delete(CartItem).where(CartItem.user_id == user_id)
        )
        self.db.commit()
