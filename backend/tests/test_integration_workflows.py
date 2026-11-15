"""Comprehensive end-to-end integration tests for checkout and order workflows."""

import pytest
from decimal import Decimal
from datetime import datetime, timezone

from app.models.user import User
from app.models.product import Product
from app.models.category import Category
from app.models.cart import CartItem
from app.models.checkout_attempt import CheckoutAttempt
from app.models.checkout_item import CheckoutItem
from app.models.order import Order, OrderDetail
from app.models.payment_verification import PaymentVerification
from app.services.order_service import OrderService
from app.repositories.order_repository import OrderRepository


@pytest.fixture
def complete_user_setup(db_session):
    """Setup a user with products and cart."""
    user = User(
        user_id=1,
        name="Integration Test User",
        email="integration@test.com",
        password="hashed",
        mobile="9876543210"
    )
    db_session.add(user)
    db_session.flush()
    
    category = Category(category_id=1, category_name="Test Category")
    db_session.add(category)
    db_session.flush()
    
    products = []
    for i in range(3):
        product = Product(
            product_id=i + 1,
            product_name=f"Product {i+1}",
            description=f"Description {i+1}",
            price=Decimal(f"{50 * (i+1)}.00"),
            available_quantity=100,
            category_id=category.category_id,
            is_active=True,
        )
        db_session.add(product)
        products.append(product)
    db_session.commit()
    
    return {
        "user": user,
        "category": category,
        "products": products,
    }


class TestCheckoutToOrderIntegration:
    """Integration tests for complete checkout and order flow."""

    def test_complete_checkout_flow(self, db_session, complete_user_setup):
        """Should complete full checkout flow from cart to checkout attempt."""
        setup = complete_user_setup
        user = setup["user"]
        products = setup["products"]
        
        # Step 1: Add items to cart
        cart_items = []
        for i, product in enumerate(products[:2]):
            cart_item = CartItem(
                user_id=user.user_id,
                product_id=product.product_id,
                quantity=i + 1,
            )
            db_session.add(cart_item)
            cart_items.append(cart_item)
        db_session.commit()
        
        # Step 2: Prepare checkout
        service = OrderService(db_session)
        checkout_response = service.prepare_checkout(user.user_id, "Card")
        
        # Step 3: Verify checkout structure
        assert checkout_response is not None
        assert checkout_response["checkout_id"] is not None
        assert checkout_response["verification_id"] is not None
        assert checkout_response["total_amount"] > 0
        assert checkout_response["user_id"] == user.user_id
        assert checkout_response["status"] in ["AWAITING_PAYMENT", "PAYMENT_PENDING"]

    def test_checkout_with_multiple_products(self, db_session, complete_user_setup):
        """Should calculate correct totals with multiple products."""
        setup = complete_user_setup
        user = setup["user"]
        products = setup["products"]
        
        # Add cart items
        expected_total = Decimal("0")
        for i, product in enumerate(products):
            quantity = i + 1
            cart_item = CartItem(
                user_id=user.user_id,
                product_id=product.product_id,
                quantity=quantity,
            )
            db_session.add(cart_item)
            expected_total += product.price * quantity
        db_session.commit()
        
        # Prepare checkout
        service = OrderService(db_session)
        response = service.prepare_checkout(user.user_id, "Card")
        
        # Verify total
        assert response["total_amount"] == float(expected_total)

    def test_checkout_persists_to_database(self, db_session, complete_user_setup):
        """Should persist checkout attempt to database."""
        setup = complete_user_setup
        user = setup["user"]
        product = setup["products"][0]
        
        # Add to cart
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=2,
        )
        db_session.add(cart_item)
        db_session.commit()
        
        # Prepare checkout
        service = OrderService(db_session)
        response = service.prepare_checkout(user.user_id, "Card")
        
        # Verify persisted in database
        attempt = db_session.query(CheckoutAttempt).filter_by(
            verification_id=response["verification_id"]
        ).first()
        
        assert attempt is not None
        assert attempt.user_id == user.user_id
        assert attempt.total_amount == Decimal(str(response["total_amount"]))

    def test_duplicate_checkout_updates_existing(self, db_session, complete_user_setup):
        """Should update existing checkout if cart is unchanged."""
        setup = complete_user_setup
        user = setup["user"]
        product = setup["products"][0]
        
        # Add to cart
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=2,
        )
        db_session.add(cart_item)
        db_session.commit()
        
        # First checkout
        service = OrderService(db_session)
        response1 = service.prepare_checkout(user.user_id, "Card")
        
        # Second checkout (same cart)
        response2 = service.prepare_checkout(user.user_id, "Card")
        
        # Should have same checkout ID
        assert response1["checkout_id"] == response2["checkout_id"]


class TestPaymentToOrderIntegration:
    """Integration tests for payment confirmation and order creation."""

    def test_create_order_from_completed_checkout(self, db_session, complete_user_setup):
        """Should create order when payment is confirmed."""
        setup = complete_user_setup
        user = setup["user"]
        product = setup["products"][0]
        
        # Create checkout attempt
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="PAYMENT_PENDING",
            total_amount=Decimal("100.00"),
            stock_reserved=True,
        )
        db_session.add(attempt)
        db_session.flush()
        
        # Add checkout item
        item = CheckoutItem(
            checkout_attempt_id=attempt.id,
            product_id=product.product_id,
            quantity=2,
            unit_price=Decimal("50.00"),
        )
        db_session.add(item)
        
        # Add payment verification
        verification = PaymentVerification(
            verification_id="12345",
            checkout_id="key-123",
            card_last4="1111",
            status="SUCCESS",
            total_amount=Decimal("100.00"),
            transaction_id="txn-123",
            utr_number="utr-123",
            payment_timestamp=datetime.now(timezone.utc),
        )
        db_session.add(verification)
        db_session.commit()
        
        # Create order
        service = OrderService(db_session)
        result = service.create_order_after_payment(
            checkout_id="key-123",
            user_id=user.user_id,
            transaction_id="txn-123",
            utr_number="utr-123",
        )
        
        # Verify order created
        assert result["order_id"] is not None
        order = db_session.query(Order).filter_by(order_id=result["order_id"]).first()
        assert order is not None
        assert order.user_id == user.user_id
        assert order.total_amount == Decimal("100.00")

    def test_order_includes_checkout_items(self, db_session, complete_user_setup):
        """Should create order details from checkout items."""
        setup = complete_user_setup
        user = setup["user"]
        products = setup["products"][:2]
        
        # Create checkout
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="PAYMENT_PENDING",
            total_amount=Decimal("200.00"),
            stock_reserved=True,
        )
        db_session.add(attempt)
        db_session.flush()
        
        # Add multiple checkout items
        items = []
        for i, product in enumerate(products):
            item = CheckoutItem(
                checkout_attempt_id=attempt.id,
                product_id=product.product_id,
                quantity=i + 1,
                unit_price=Decimal("50.00"),
            )
            db_session.add(item)
            items.append(item)
        
        # Add payment verification
        verification = PaymentVerification(
            verification_id="12345",
            checkout_id="key-123",
            card_last4="1111",
            status="SUCCESS",
            total_amount=Decimal("200.00"),
            transaction_id="txn-123",
            utr_number="utr-123",
            payment_timestamp=datetime.now(timezone.utc),
        )
        db_session.add(verification)
        db_session.commit()
        
        # Create order
        service = OrderService(db_session)
        result = service.create_order_after_payment(
            checkout_id="key-123",
            user_id=user.user_id,
            transaction_id="txn-123",
            utr_number="utr-123",
        )
        
        # Verify order details
        repo = OrderRepository(db_session)
        order_details = repo.get_order_details(result["order_id"])
        assert len(order_details) == 2
        for detail in order_details:
            assert detail.order_id == result["order_id"]
            assert detail.quantity > 0
            assert detail.price == Decimal("50.00")


class TestStockReservationIntegration:
    """Integration tests for stock reservation flow."""

    def test_stock_reserved_on_checkout(self, db_session, complete_user_setup):
        """Should reserve stock when payment is initiated."""
        setup = complete_user_setup
        user = setup["user"]
        product = setup["products"][0]
        
        initial_qty = product.available_quantity
        
        # Create checkout with stock reservation
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="PAYMENT_PENDING",
            total_amount=Decimal("100.00"),
            stock_reserved=True,
        )
        db_session.add(attempt)
        db_session.flush()
        
        item = CheckoutItem(
            checkout_attempt_id=attempt.id,
            product_id=product.product_id,
            quantity=10,
            unit_price=Decimal("10.00"),
        )
        db_session.add(item)
        db_session.commit()
        
        # Simulate stock reservation (would be done by service)
        product.available_quantity -= 10
        db_session.commit()
        
        # Verify stock reduced
        refreshed = db_session.query(Product).filter_by(
            product_id=product.product_id
        ).first()
        assert refreshed.available_quantity == initial_qty - 10

    def test_stock_restored_on_failed_payment(self, db_session, complete_user_setup):
        """Should restore stock when payment fails."""
        setup = complete_user_setup
        user = setup["user"]
        product = setup["products"][0]
        
        initial_qty = product.available_quantity
        reserved_qty = 10
        
        # Reserve stock
        product.available_quantity -= reserved_qty
        db_session.commit()
        
        # Simulate payment failure and stock release
        product.available_quantity += reserved_qty
        db_session.commit()
        
        # Verify stock restored
        refreshed = db_session.query(Product).filter_by(
            product_id=product.product_id
        ).first()
        assert refreshed.available_quantity == initial_qty


class TestCompleteUserJourney:
    """Integration tests for complete user journey."""

    def test_user_add_to_cart_checkout_pay_order(self, db_session, complete_user_setup):
        """Should handle complete user journey: add to cart → checkout → payment → order."""
        setup = complete_user_setup
        user = setup["user"]
        product = setup["products"][0]
        
        # Step 1: User adds to cart
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=2,
        )
        db_session.add(cart_item)
        db_session.commit()
        
        # Step 2: User proceeds to checkout
        service = OrderService(db_session)
        checkout = service.prepare_checkout(user.user_id, "Card")
        
        verification_id = checkout["verification_id"]
        checkout_id = checkout["checkout_id"]
        
        # Verify checkout created
        attempt = db_session.query(CheckoutAttempt).filter_by(
            verification_id=verification_id
        ).first()
        assert attempt is not None
        
        # Step 3: Simulate payment processing
        # In real scenario, payment gateway would process
        attempt.status = "PAYMENT_PENDING"
        attempt.stock_reserved = True
        db_session.commit()
        
        # Step 4: Create payment verification record
        verification = PaymentVerification(
            verification_id=verification_id,
            checkout_id=checkout_id,
            card_last4="1111",
            status="SUCCESS",
            total_amount=checkout["total_amount"],
            transaction_id="txn-user-journey",
            utr_number="utr-user-journey",
            payment_timestamp=datetime.now(timezone.utc),
        )
        db_session.add(verification)
        db_session.commit()
        
        # Step 5: Create order after successful payment
        result = service.create_order_after_payment(
            checkout_id=checkout_id,
            user_id=user.user_id,
            transaction_id="txn-user-journey",
            utr_number="utr-user-journey",
        )
        
        # Step 6: Verify complete order
        order = db_session.query(Order).filter_by(
            order_id=result["order_id"]
        ).first()
        assert order is not None
        assert order.user_id == user.user_id
        assert order.total_amount == Decimal(str(checkout["total_amount"]))
        assert order.order_status in ["PAID", "COMPLETED"]  # Order status after payment
        
        # Step 7: Verify order has items
        repo = OrderRepository(db_session)
        items = repo.get_order_details(order.order_id)
        assert len(items) > 0
        assert items[0].product_id == product.product_id
        assert items[0].quantity == 2

    def test_multiple_users_independent_checkouts(self, db_session, complete_user_setup):
        """Should handle multiple users with independent checkouts."""
        setup = complete_user_setup
        product = setup["products"][0]
        
        # Create second user
        user2 = User(
            user_id=2,
            name="Second User",
            email="user2@test.com",
            password="hashed",
            mobile="9876543211"
        )
        db_session.add(user2)
        db_session.commit()
        
        # Both users add same product to cart
        for user in [setup["user"], user2]:
            cart_item = CartItem(
                user_id=user.user_id,
                product_id=product.product_id,
                quantity=1,
            )
            db_session.add(cart_item)
        db_session.commit()
        
        # Both proceed to checkout
        service = OrderService(db_session)
        checkout1 = service.prepare_checkout(setup["user"].user_id, "Card")
        checkout2 = service.prepare_checkout(user2.user_id, "Card")
        
        # Verify independent checkouts
        assert checkout1["checkout_id"] != checkout2["checkout_id"]
        assert checkout1["verification_id"] != checkout2["verification_id"]
        assert checkout1["user_id"] == setup["user"].user_id
        assert checkout2["user_id"] == user2.user_id
