from pydantic import Field
from .base import PajohnsBaseModel
from typing import List, Optional

class AddressPrediction(PajohnsBaseModel):
    description: str
    main_text: str = Field(..., alias="main")
    secondary_text: str = Field(..., alias="secondary")
    place_id: str = Field(..., alias="placeId")

class AutoSuggestResponse(PajohnsBaseModel):
    suggestions: List[AddressPrediction]
