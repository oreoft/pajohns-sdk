from pydantic import BaseModel, Field
from typing import List, Optional

class ProductDetails(BaseModel):
    sku: str
    name: str
    title: Optional[str] = None
    description: Optional[str] = None
    display_price: str = Field(..., alias="displayPrice")
    regular_menu_price: Optional[str] = Field(None, alias="regularMenuPrice")
    size_id: Optional[int] = Field(None, alias="sizeId")
    default_sauce_id: Optional[int] = Field(None, alias="defaultSauceId")
    max_toppings: Optional[int] = Field(None, alias="maxToppings")
    image: Optional[str] = None
