from datetime import datetime
from decimal import Decimal
from pydantic import AliasPath, BaseModel, ConfigDict, Field


class AdminOrderResponse(BaseModel):
    """Public representation of an admin order."""

    order_id: int
    user_id: int
    customer_name: str = Field(validation_alias=AliasPath("user", "name"))
    customer_email: str = Field(validation_alias=AliasPath("user", "email"))
    order_date: datetime
    payment_method: str
    total_amount: Decimal


    model_config = ConfigDict(from_attributes=True)

class DeleteResponse(BaseModel):

    message: str

    