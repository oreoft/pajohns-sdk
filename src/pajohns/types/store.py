from pydantic import BaseModel, Field
from typing import Optional, List
from .common import Address

class PaymentMethod(BaseModel):
    pay_method_id: int = Field(..., alias="payMethodId")
    pay_method_name: str = Field(..., alias="payMethodName")
    payment_fee: Optional[float] = Field(None, alias="paymentFee")

class PaymentCategory(BaseModel):
    category_id: int = Field(..., alias="categoryId")
    category_name: str = Field(..., alias="categoryName")

class StorePayment(BaseModel):
    payment_category: PaymentCategory = Field(..., alias="paymentCategory")
    payment_methods: List[PaymentMethod] = Field(..., alias="paymentMethods")

class TaxInfo(BaseModel):
    tax_type: str = Field(..., alias="taxType")
    tax_rate: str = Field(..., alias="taxRate")

class StoreDetails(BaseModel):
    store_id: int = Field(..., alias="storeId")
    name: Optional[str] = Field(None, alias="storeName")
    phone: Optional[str] = Field(None, alias="phoneNumber")
    address: Address = Field(..., alias="storeLocation")
    time_zone: Optional[str] = Field(None, alias="timeZone")
    is_open: bool = Field(False, alias="storeOpen")
    distance: Optional[float] = None
    min_delivery_amt: Optional[float] = Field(None, alias="minDeliveryAmt")
    min_carryout_amt: Optional[float] = Field(None, alias="minCarryoutAmt")
    order_ready_time: Optional[str] = Field(None, alias="orderReadyTime")
    store_payments: List[StorePayment] = Field(default_factory=list, alias="storePayments")
    tax: List[TaxInfo] = Field(default_factory=list, alias="tax")
    available_for_delivery: Optional[bool] = Field(None, alias="availableForDelivery")
    available_for_pickup: Optional[bool] = Field(None, alias="availableForPickup")

class DeliverySearchResponse(BaseModel):
    delivery_stores: List[StoreDetails] = Field(..., alias="deliveryStores")
    carryout_stores: List[StoreDetails] = Field(..., alias="carryoutStores")
    search_location: Optional[Address] = Field(None, alias="searchLocation")
