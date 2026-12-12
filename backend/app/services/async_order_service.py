from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.async_order_repository import AsyncOrderRepository
from app.models.payment import Payment
from app.models.user import User
from app.services.fulfillment_service import get_delivery_status, order_eligibility

class AsyncOrderService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repository = AsyncOrderRepository(db)

    async def get_by_user(self, user_id: int):
        user = await self.db.get(User, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        orders = await self.repository.get_by_user(user_id)
        payments = await self.db.scalars(
            select(Payment).where(
                Payment.order_id.in_([order.order_id for order in orders])
            )
        )
        payment_by_order = {payment.order_id: payment for payment in payments}
        history = []
        for order in orders:
            payment = payment_by_order.get(order.order_id)
           
            details = await self.repository.get_order_details(order.order_id)
            items =[
                {
                    "order_detail_id":detail.order_detail_id,
                    "product_id":detail.product_id,
                    "quantity":detail.quantity,
                    "price":detail.price,
                    "product_name":product_name,
                    "sub_total": detail.quantity * detail.price
                }
            for detail, product_name in details
            ]
            history.append({
                "order_id": order.order_id,
                "order_date": order.order_date,
                "payment_method": order.payment_method,
                "payment_status": payment.payment_status if payment else None,
                "transaction_id": payment.transaction_id if payment else None,
                "utr_number": payment.utr_number if payment else None,
                "total_amount": order.total_amount,
                "billing_address": order.billing_address,
                "delivery_status": get_delivery_status(order),
                "delivered_at": order.delivered_at,
                "cancellation_status": order.cancellation_status,
                "cancellation_review_status": order.cancellation_review_status,
                "return_status": order.return_status,
                "refund_status": order.refund_status,
                **order_eligibility(order),
                "items": items
            })
        return history