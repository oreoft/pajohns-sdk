from pydantic import BaseModel, Field
from typing import List, Optional

class AddressPrediction(BaseModel):
    description: str
    main_text: str = Field(..., alias="main")
    secondary_text: str = Field(..., alias="secondary")
    place_id: str = Field(..., alias="placeId")

class AutoSuggestResponse(BaseModel):
    suggestions: List[AddressPrediction]
