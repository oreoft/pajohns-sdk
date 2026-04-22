from pydantic import Field
from .base import PajohnsBaseModel
from typing import Optional

class Money(PajohnsBaseModel):
    amount: float
    currency: str = "USD"
    formatted: Optional[str] = None

class Address(PajohnsBaseModel):
    address1: str
    address2: Optional[str] = None
    city: str
    state: Optional[str] = None
    postal_code: str = Field(..., alias="postalCode")
    country: Optional[str] = "USA"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    territory_id: Optional[int] = Field(None, alias="territoryId")
