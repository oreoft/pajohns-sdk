from pydantic import Field
from .base import PajohnsBaseModel
from typing import Optional

class OrderTracking(PajohnsBaseModel):
    status: str
    order_type: str = Field(..., alias="orderType")
    estimated_delivery: Optional[str] = Field(None, alias="maximumEstimatedDeliveryDateTime")
