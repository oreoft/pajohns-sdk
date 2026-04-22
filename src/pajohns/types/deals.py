from pydantic import BaseModel, Field
from typing import Optional, Dict, Any

class DealOffer(BaseModel):
    deal_id: int = Field(..., alias="dealId")
    offer_code: str = Field(..., alias="offerCode")
    title: str
    description: str
    display_price: Optional[str] = None

    @classmethod
    def from_raw(cls, data: Dict[str, Any]):
        price_val = data.get("price", {}).get("displayPrice")
        return cls(**data, display_price=price_val)
