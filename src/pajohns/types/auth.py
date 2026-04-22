from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from .cart import CartState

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
    user_name: str = Field(..., alias="userName")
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
    cart_state: Optional['CartState'] = Field(None, alias="cartState")
    address1: Optional[str] = None
    address2: Optional[str] = None
    address3: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = Field(None, alias="postalCode")
    country: Optional[str] = None
    fulfilling_store_phone: Optional[str] = Field(None, alias="fulfillingStorePhone")
    store_latitude: Optional[float] = Field(None, alias="storeLatitude")
    store_longitude: Optional[float] = Field(None, alias="storeLongitude")
    papa_track_url: Optional[str] = Field(None, alias="papaTrackURL")
    subscription_id: Optional[str] = Field(None, alias="subscriptionId")
    time_zone: Optional[str] = Field(None, alias="timeZone")
    use_daylight_time_flag: Optional[bool] = Field(None, alias="useDaylightTimeFlag")
    curbside: Optional[bool] = None
    reorder_disabled: Optional[bool] = Field(None, alias="reorderDisabled")
    
    @property
    def grand_total(self) -> float:
        return self.cart_state.grand_total if self.cart_state else 0.0
