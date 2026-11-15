"""Business operations for shopping-cart workflows."""

import logging

from fastapi import HTTPException

from app.models.cart import CartItem
from app.models.product import Product
from app.models.user import User
from app.repositories.cart_repository import CartRepository

logger = logging.getLogger(__name__)


class CartService:
    """Validate cart operations and coordinate database access."""

    def __init__(self, db):
        """Initialize the service with a database session."""
        self.db = db
        self.cart_repo = CartRepository(db)

    def _validate_user(self, user_id):
        """Raise HTTP 404 when the requested user does not exist."""
        user = self.db.get(User, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

    def add_to_cart(self, user_id, product_id, quantity):
        """Add a product quantity after checking user and available stock."""
        if quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be positive")

        try:
            self._validate_user(user_id)
            product = self.db.get(Product, product_id)
            if not product or not product.is_active:
                raise HTTPException(status_code=404, detail="Product not found")

            item = self.cart_repo.get_user_product(user_id, product_id)
            new_quantity = item.quantity + quantity if item else quantity

            if new_quantity > product.available_quantity:
                raise HTTPException(status_code=400, detail="Insufficient stock")

            if item:
                item.quantity = new_quantity
                self.db.commit()
                self.db.refresh(item)
                return item

            item = CartItem(
                user_id=user_id,
                product_id=product_id,
                quantity=quantity
            )
            return self.cart_repo.create(item)
        except Exception:
            self.db.rollback()
            raise

    def add_multiple_items(self, user_id, items):
        """Add multiple product quantities in a single transaction."""
        try:
            self._validate_user(user_id)

            combined = {}
            for data in items:
                combined[data.product_id] = combined.get(data.product_id, 0) + data.quantity

            for product_id, quantity in combined.items():
                product = self.db.get(Product, product_id)
                if not product or not product.is_active:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Product {product_id} not found"
                    )

                existing = self.cart_repo.get_user_product(user_id, product_id)
                new_quantity = existing.quantity + quantity if existing else quantity

                if new_quantity > product.available_quantity:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Insufficient stock for product {product_id}"
                    )

                if existing:
                    existing.quantity = new_quantity
                else:
                    self.db.add(
                        CartItem(
                            user_id=user_id,
                            product_id=product_id,
                            quantity=quantity
                        )
                    )

            self.db.commit()
            return self.get_cart(user_id)
        except Exception:
            self.db.rollback()
            logger.exception("cart.add.failed", extra={"user_id": user_id})
            raise

    def get_cart(self, user_id):
        """Return the cart contents and calculated total for a user."""
        self._validate_user(user_id)
        cart_items = self.cart_repo.get_by_user(user_id)

        result = []
        total = 0

        for item in cart_items:
            product = self.db.get(Product, item.product_id)
            if product:
                subtotal = product.price * item.quantity
                total += subtotal
                result.append({
                    "cart_item_id": item.cart_item_id,
                    "product_id": product.product_id,
                    "product_name": product.product_name,
                    "quantity": item.quantity,
                    "price": product.price,
                    "subtotal": subtotal
                })

        return {
            "user_id": user_id,
            "items": result,
            "total_amount": total
        }

    def update_cart_item(self, user_id, product_id, quantity):
        """Set a product's cart quantity after checking available stock."""
        if quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be positive")

        self._validate_user(user_id)
        item = self.cart_repo.get_user_product(user_id, product_id)
        if not item:
            raise HTTPException(status_code=404, detail="Cart item not found")

        product = self.db.get(Product, product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")

        if quantity > product.available_quantity:
            raise HTTPException(status_code=400, detail="Insufficient stock")

        item.quantity = quantity
        self.cart_repo.save(item)
        return self.get_cart(user_id)

    def remove_from_cart(self, user_id, product_id):
        """Remove a product from the requested user's cart."""
        self._validate_user(user_id)
        item = self.cart_repo.get_user_product(user_id, product_id)
        if not item:
            raise HTTPException(status_code=404, detail="Cart item not found")

        self.cart_repo.delete(item)
        return self.get_cart(user_id)

    def clear_cart(self, user_id):
        """Remove all cart items belonging to a user."""
        self._validate_user(user_id)
        self.cart_repo.clear_user_cart(user_id)
        return {"message": "Cart cleared successfully"}
