from pydantic import Field, AliasChoices
from .base import PajohnsBaseModel
from typing import Optional, List, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from .cart import CartState

# --- Request Models ---

class LoginRequest(PajohnsBaseModel):
    email: str
    password: str
    remember_me: bool = Field(True, alias="rememberMe")

# --- Response Sub-Models ---

class LocationType(PajohnsBaseModel):
    location_type_id: int = Field(..., alias="locationTypeId")
    location_description: str = Field(..., alias="locationDescription")
    location_type_enum: str = Field(..., alias="locationTypeEnum")

class GeoLocation(PajohnsBaseModel):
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

class CustomerLocation(PajohnsBaseModel):
    location_id: int = Field(..., alias="locationId")
    location_name: str = Field(..., alias="locationName")
    primary_flag: bool = Field(..., alias="primaryFlag")
    current_flag: bool = Field(..., alias="currentFlag")
    carryout_store_id: Optional[int] = Field(None, alias="carryoutStoreId")
    geo_location: GeoLocation = Field(..., alias="geoLocation")

class CommunicationPreferences(PajohnsBaseModel):
    allow_email_flag: bool = Field(..., alias="allowEmailFlag")
    allow_sms_flag: bool = Field(..., alias="allowSmsFlag")
    sms_opt_in_confirmed: bool = Field(..., alias="smsOptInConfirmed")

class UserProfile(PajohnsBaseModel):
    customer_id: Optional[int] = Field(None, alias="customerId")
    first_name: Optional[str] = Field(None, alias="firstname")
    user_name: Optional[str] = Field(None, alias="username")
    last_name: Optional[str] = Field(None, alias="lastname")
    email: Optional[str] = None
    phone: Optional[str] = None
    last_location_id: Optional[int] = Field(None, alias="lastLocationId")
    customer_locations: Optional[List[CustomerLocation]] = Field(default_factory=list, alias="customerLocations")
    is_latest_tc_version_accepted: Optional[bool] = Field(False, alias="isLatestTCVersionAccepted")
    communication_preferences: Optional[CommunicationPreferences] = Field(None, alias="customerCommunicationPreferences")
    rewards_flag: Optional[bool] = Field(False, alias="rewardsFlag")
    segment: Optional[str] = None
    is_new_customer: Optional[bool] = Field(False, validation_alias=AliasChoices("isNewCustomer", "newCustomer"))
    # ... Other fields like tcAcceptedVersion, etc. can be added if needed

# --- Main Response Model ---

class LoginResponse(PajohnsBaseModel):
    success: bool
    customer: Optional[UserProfile] = None
    customer_token: Optional[str] = Field(None, alias="customerToken")

# --- Other Models ---

class OrderHistoryItem(PajohnsBaseModel):
    order_number: Optional[int] = Field(None, alias="orderNumber")
    order_date: Optional[str] = Field(None, alias="orderDate")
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
