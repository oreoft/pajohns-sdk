from pydantic import BaseModel, Field
from typing import Optional

class UserProfile(BaseModel):
    customer_id: int = Field(..., alias="customerId")
    user_name: str = Field(..., alias="userName")
    email: str
    first_name: Optional[str] = Field(None, alias="firstName")
    last_name: Optional[str] = Field(None, alias="lastName")

class OrderHistoryItem(BaseModel):
    order_number: int = Field(..., alias="orderNumber")
    order_date: str = Field(..., alias="orderDate")
    total: float = Field(..., alias="grandTotal")
    status: Optional[str] = None
    subscription_id: Optional[str] = Field(None, alias="subscriptionId")
