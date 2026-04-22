from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

# --- Request Models ---

class LoginRequest(BaseModel):
    email: str
    password: str
    remember_me: bool = Field(True, alias="rememberMe")

# --- Response Sub-Models ---

class LocationType(BaseModel):
    location_type_id: int = Field(..., alias="locationTypeId")
    location_description: str = Field(..., alias="locationDescription")
    location_type_enum: str = Field(..., alias="locationTypeEnum")

class GeoLocation(BaseModel):
    address1: str
    apt_code: Optional[str] = Field(None, alias="aptCode")
    city: str
    state: str
    country: str
    postal_code: str = Field(..., alias="postalCode")
    latitude: float
    longitude: float
    territory_id: Optional[int] = Field(None, alias="territoryId")
    location_type: LocationType = Field(..., alias="locationType")
    geocode_quality: str = Field(..., alias="geocodeQuality")

class CustomerLocation(BaseModel):
    location_id: int = Field(..., alias="locationId")
    location_name: str = Field(..., alias="locationName")
    primary_flag: bool = Field(..., alias="primaryFlag")
    current_flag: bool = Field(..., alias="currentFlag")
    carryout_store_id: Optional[int] = Field(None, alias="carryoutStoreId")
    geo_location: GeoLocation = Field(..., alias="geoLocation")

class CommunicationPreferences(BaseModel):
    allow_email_flag: bool = Field(..., alias="allowEmailFlag")
    allow_sms_flag: bool = Field(..., alias="allowSmsFlag")
    sms_opt_in_confirmed: bool = Field(..., alias="smsOptInConfirmed")

class UserProfile(BaseModel):
    customer_id: int = Field(..., alias="customerId")
    first_name: str = Field(..., alias="firstName")
    last_name: str = Field(..., alias="lastName")
    email: str
    phone: str
    last_location_id: Optional[int] = Field(None, alias="lastLocationId")
    customer_locations: List[CustomerLocation] = Field(default_factory=list, alias="customerLocations")
    is_latest_tc_version_accepted: bool = Field(..., alias="isLatestTCVersionAccepted")
    communication_preferences: Optional[CommunicationPreferences] = Field(None, alias="customerCommunicationPreferences")
    rewards_flag: bool = Field(..., alias="rewardsFlag")
    segment: str
    is_new_customer: bool = Field(..., alias="isNewCustomer")
    # ... Other fields like tcAcceptedVersion, etc. can be added if needed

# --- Main Response Model ---

class LoginResponse(BaseModel):
    success: bool
    customer: Optional[UserProfile] = None
    customer_token: Optional[str] = Field(None, alias="customerToken")

# --- Other Models ---

class OrderHistoryItem(BaseModel):
    order_number: int = Field(..., alias="orderNumber")
    order_date: str = Field(..., alias="orderDate")
    total: float = Field(..., alias="grandTotal")
    status: Optional[str] = None
    subscription_id: Optional[str] = Field(None, alias="subscriptionId")
