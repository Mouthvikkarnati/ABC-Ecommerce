from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order,OrderDetail
from app.models.product import Product

class AsyncOrderRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_user(self, user_id: int) :
        query = select(Order).where(Order.user_id == user_id).order_by(Order.order_date.desc(),Order.order_id.desc())
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_order_details(self, order_id: int):
        query=(
            select(OrderDetail,Product.product_name).outerjoin(Product, OrderDetail.product_id == Product.product_id).where(OrderDetail.order_id == order_id)
        )
        result = await self.db.execute(query)
        return result.all()