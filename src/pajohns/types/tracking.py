from pydantic import BaseModel, Field
from typing import Optional

class OrderTracking(BaseModel):
    status: str
    order_type: str = Field(..., alias="orderType")
    estimated_delivery: Optional[str] = Field(None, alias="maximumEstimatedDeliveryDateTime")
