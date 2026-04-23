from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

class PajohnsBaseModel(BaseModel):
    """
    Base model for all SDK data structures.
    Automatically maps Python's snake_case attributes to the API's camelCase JSON payloads
    and vice versa. This eliminates the need for manual Field(alias="...") definitions.
    """
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True, # Allow initialization via either snake_case or camelCase
        from_attributes=True,
        extra='ignore' # Non-strict mode: Automatically ignore extra fields from the API
    )
