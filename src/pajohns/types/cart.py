from pydantic import Field
from .base import PajohnsBaseModel
from typing import List, Optional, Dict, Any

class ToppingSection(PajohnsBaseModel):
    toppings: List[int] = Field(default_factory=list)

class Instruction(PajohnsBaseModel):
    group_id: int = Field(..., alias="groupId")
    detail_id: int = Field(..., alias="detailId")

class StatusMessage(PajohnsBaseModel):
    code: str
    description: Optional[str] = None

class DiscountPromo(PajohnsBaseModel):
    promo_code: Optional[str] = Field(None, alias="promoCode")
    status: Optional[str] = None
    status_message: Optional[str] = Field(None, alias="statusMessage")
    discount_factor: Optional[float] = Field(None, alias="discountFactor")
    dollar_amount: Optional[float] = Field(None, alias="dollarAmount")
    description: Optional[str] = None
    type: Optional[str] = None
    favorite_id: Optional[Any] = Field(None, alias="favoriteId")

class LoyaltyResponseDetail(PajohnsBaseModel):
    hash_of_cart: Optional[Any] = Field(None, alias="hashOfCart")
    all_passed: Optional[Any] = Field(None, alias="allPassed")
    rewards_passed: Optional[Any] = Field(None, alias="rewardsPassed")
    coupons_passed: Optional[bool] = Field(None, alias="couponsPassed")
    banked_rewards_passed: Optional[Any] = Field(None, alias="bankedRewardsPassed")
    redemption_codes: Optional[Any] = Field(None, alias="redemptionCodes")
    accumulated_offer_discount: Optional[Any] = Field(None, alias="accumulatedOfferDiscount")
    banked_rewards_used: Optional[Any] = Field(None, alias="bankedRewardsUsed")
    redeemption_reponses: Optional[Any] = Field(None, alias="redeemptionReponses")
    redemption_errors: Optional[Any] = Field(None, alias="redemptionErrors")

class CartProduct(PajohnsBaseModel):
    sku: str
    quantity: int = 1
    shopcart_item_id: Optional[str] = Field(None, alias="shopcartItemId")
    title: Optional[str] = None
    display_price: Optional[str] = Field(None, alias="displayPrice")
    sauce_id: Optional[int] = Field(None, alias="sauceId")
    section_whole: Optional[ToppingSection] = Field(None, alias="sectionWhole")
    section_one: Optional[ToppingSection] = Field(None, alias="sectionOne")
    section_two: Optional[ToppingSection] = Field(None, alias="sectionTwo")
    instructions: List[Instruction] = Field(default_factory=list)
    product_modification_codes: List[str] = Field(default_factory=list, alias="productModificationCodes")
    sides: List[Any] = Field(default_factory=list)
    papa_sized: bool = Field(False, alias="papaSized")
    product_configuration_id: int = Field(0, alias="productConfigurationId")
    status: Optional[str] = None
    status_message: Optional[StatusMessage] = Field(None, alias="statusMessage")
    favorite_id: Optional[Any] = Field(None, alias="favoriteId")
    image: Optional[str] = None
    display_name: Optional[str] = Field(None, alias="displayName")

class CartDeal(PajohnsBaseModel):
    deal_id: int = Field(..., alias="dealId")
    promo_code: Optional[str] = Field(None, alias="promoCode")
    title: Optional[str] = None
    display_price: Optional[str] = Field(None, alias="displayPrice")
    products: List[CartProduct] = Field(default_factory=list)
    quantity: int = 1
    shopcart_item_id: Optional[str] = Field(None, alias="shopcartItemId")
    status: Optional[str] = None
    status_message: Optional[StatusMessage] = Field(None, alias="statusMessage")
    favorite_id: Optional[Any] = Field(None, alias="favoriteId")
    deal_group_id: Optional[Any] = Field(None, alias="dealGroupId")
    ignore_min_amount: bool = Field(False, alias="ignoreMinAmount")
    loyalty_discount_amount: Optional[str] = Field(None, alias="loyaltyDiscountAmount")

class CartState(PajohnsBaseModel):
    shopcart_id: Optional[str] = Field(None, alias="shopcartId")
    store_id: int = Field(..., alias="storeId")
    order_type: str = Field(..., alias="orderType")
    order_ready_time: Optional[Any] = Field(None, alias="orderReadyTime")
    delivery_territory_id: Optional[int] = Field(None, alias="deliveryTerritoryId")
    no_contact_delivery: Optional[bool] = Field(alias="noContactDelivery", default=None)
    products: List[CartProduct] = Field(default_factory=list)
    deals: List[CartDeal] = Field(default_factory=list)
    opt_out_promo_ids: List[Any] = Field(default_factory=list, alias="optOutPromoIds")
    discount_promos: List[DiscountPromo] = Field(default_factory=list, alias="discountPromos")
    tracking_promos: List[Any] = Field(default_factory=list, alias="trackingPromos")
    status_messages: Optional[List[StatusMessage]] = Field(None, alias="statusMessages")
    loyalty_response_detail: Optional[LoyaltyResponseDetail] = Field(None, alias="loyaltyResponseDetail")
    grand_total: float = Field(0.0, alias="grandTotal")
    estimated_loyalty_points: Optional[int] = Field(0, alias="estimatedLoyaltyPoints")
    max_banked_rewards_to_use: Optional[int] = Field(None, alias="maxBankedRewardsToUse")

class CartPrice(PajohnsBaseModel):
    product_total: float = Field(0.0, alias="productTotal")
    tax_total: float = Field(0.0, alias="taxTotal")
    discount_total: float = Field(0.0, alias="discountTotal")
    grand_total: float = Field(0.0, alias="grandTotal")
    total_savings: Optional[float] = Field(0.0, alias="totalSavings")
    total_before_discounts: Optional[float] = Field(0.0, alias="totalBeforeDiscounts")
    fee_total: float = Field(0.0, alias="feeTotal")
    food_total: float = Field(0.0, alias="foodTotal")
    tip: float = Field(0.0, alias="tip")
    loyalty_eligible_subtotal: float = Field(0.0, alias="loyaltyEligibleSubtotal")
    beverage_total: float = Field(0.0, alias="beverageTotal")
    beverage_surcharge: float = Field(0.0, alias="beverageSurcharge")
    food_surcharge: float = Field(0.0, alias="foodSurcharge")
    deal_savings_total: Optional[float] = Field(None, alias="dealSavingsTotal")
    fee_list: List[Any] = Field(default_factory=list, alias="feeList")
    tax_list: List[Any] = Field(default_factory=list, alias="taxList")

class CartResponse(PajohnsBaseModel):
    state: CartState
    price: CartPrice
    default_order_ready_time: Optional[str] = Field(None, alias="defaultOrderReadyTime")
    upsell_id_list: List[Any] = Field(default_factory=list, alias="upsellIdList")
