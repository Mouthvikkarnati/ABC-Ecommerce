from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class AdminOrderResponse(BaseModel):
    """Public representation of an admin order."""

    order_id: int
    user_id: int
    order_date: datetime
    payment_method: str
    total_amount: Decimal


    model_config = ConfigDict(from_attributes=True)

class DeleteResponse(BaseModel):

    message: str

    