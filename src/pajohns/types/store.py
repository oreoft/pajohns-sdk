from pydantic import Field
from .base import PajohnsBaseModel
from typing import Optional, List, Any
from .common import Address

class PaymentMethod(PajohnsBaseModel):
    pay_method_id: int = Field(..., alias="payMethodId")
    pay_method_name: str = Field(..., alias="payMethodName")
    payment_fee: Optional[float] = Field(None, alias="paymentFee")

class PaymentCategory(PajohnsBaseModel):
    category_id: int = Field(..., alias="categoryId")
    category_name: str = Field(..., alias="categoryName")

class StorePayment(PajohnsBaseModel):
    payment_category: PaymentCategory = Field(..., alias="paymentCategory")
    payment_methods: List[PaymentMethod] = Field(..., alias="paymentMethods")

class TaxInfo(PajohnsBaseModel):
    tax_type: str = Field(..., alias="taxType")
    tax_rate: str = Field(..., alias="taxRate")

class StoreHours(PajohnsBaseModel):
    day_of_week: str = Field(..., alias="dayOfWeek")
    pickup_open_time: Optional[str] = Field(None, alias="pickupOpenTime")
    pickup_close_time: Optional[str] = Field(None, alias="pickupCloseTime")
    store_open_time: Optional[str] = Field(None, alias="storeOpenTime")
    store_close_time: Optional[str] = Field(None, alias="storeCloseTime")
    curbside_open_time: Optional[str] = Field(None, alias="curbsideOpenTime")
    curbside_close_time: Optional[str] = Field(None, alias="curbsideCloseTime")

class StoreStatus(PajohnsBaseModel):
    description: Optional[str] = None
    store_status_code: Optional[str] = Field(None, alias="storeStatusCode")
    store_status_reason_message: Optional[str] = Field(None, alias="storeStatusReasonMessage")

class StoreDetails(PajohnsBaseModel):
    store_id: int = Field(..., alias="storeId")
    name: Optional[str] = Field(None, alias="storeName")  # Added back for compatibility
    phone: Optional[str] = Field(None, alias="phoneNumber") # Changed from phone_number
    address: Address = Field(..., alias="storeLocation") # Changed from store_location
    distance: Optional[float] = None
    min_delivery_amt: Optional[float] = Field(None, alias="minDeliveryAmt")
    min_carryout_amt: Optional[float] = Field(None, alias="minCarryoutAmt")
    max_order_amt: Optional[float] = Field(None, alias="maxOrderAmt")
    store_hours: List[StoreHours] = Field(default_factory=list, alias="storeHours")
    store_payments: List[StorePayment] = Field(default_factory=list, alias="storePayments")
    store_status: Optional[StoreStatus] = Field(None, alias="storeStatus")
    tax: List[TaxInfo] = Field(default_factory=list, alias="tax")
    time_zone: Optional[str] = Field(None, alias="timeZone")
    is_open: bool = Field(False, alias="storeOpen") # Changed from store_open for compatibility
    available_for_delivery: bool = Field(False, alias="availableForDelivery")
    available_for_pickup: bool = Field(False, alias="availableForPickup")
    curbside_enabled: bool = Field(False, alias="curbsideEnabled")
    order_ready_time: Optional[str] = Field(None, alias="orderReadyTime")
    delivery_territory_id: Optional[int] = Field(None, alias="deliveryTerritoryId")

class Timeslot(PajohnsBaseModel):
    date: str
    day_of_week: str = Field(..., alias="dayOfWeek")
    time_slots: List[str] = Field(..., alias="timeSlots")

class StoreSearchData(PajohnsBaseModel):
    carryout_stores: List[StoreDetails] = Field(default_factory=list, alias="carryoutStores")
    delivery_stores: List[StoreDetails] = Field(default_factory=list, alias="deliveryStores")
    geocode_results: List[Any] = Field(default_factory=list, alias="geocodeResults")
    search_location: Optional[Any] = Field(None, alias="searchLocation")
    store_found: bool = Field(False, alias="storeFound")

class StoreSearchResponse(PajohnsBaseModel):
    data: StoreSearchData

class DeliverySearchResponse(PajohnsBaseModel):
    data: StoreSearchData
