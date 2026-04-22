from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class DealPrice(BaseModel):
    regular_menu_price: Optional[str] = Field(None, alias="regularMenuPrice")
    display_price: Optional[str] = Field(None, alias="displayPrice")
    show_strikethrough_price: bool = Field(False, alias="showStrikethroughPrice")

class DealPriceComponents(BaseModel):
    display_price: Optional[str] = Field(None, alias="displayPrice")
    prefix: Optional[str] = ""
    suffix: Optional[str] = ""
    currency_mark: Optional[str] = Field("$", alias="currencyMark")
    regular_menu_price: Optional[str] = Field(None, alias="regularMenuPrice")
    show_strikethrough_price: bool = Field(False, alias="showStrikethroughPrice")

class DealSourceImages(BaseModel):
    image: Optional[str] = None
    web_image: Optional[str] = Field(None, alias="webImage")
    square_image: Optional[str] = Field(None, alias="squareImage")

class DealOffer(BaseModel):
    deal_id: int = Field(..., alias="dealId")
    offer_code: str = Field(..., alias="offerCode")
    title: str
    description: str
    image: Optional[str] = None
    price: Optional[DealPrice] = None
    price_components: Optional[DealPriceComponents] = Field(None, alias="priceComponents")
    tag: Optional[str] = ""
    link_url: Optional[str] = Field(None, alias="linkURL")
    eam_flag: bool = Field(False, alias="eamFlag")
    variant: Optional[str] = "standard"
    source_images: Optional[DealSourceImages] = Field(None, alias="sourceImages")
    style: Optional[str] = "default"

    @property
    def display_price(self) -> str:
        if self.price:
            return self.price.display_price or ""
        return ""

# --- Models for deals.getAllProductGroupsByDealsCart ---

class Instruction(BaseModel):
    id: int
    name: str
    code: str
    sort_order: int = Field(..., alias="sortOrder")
    tooltip_description: Optional[str] = Field(None, alias="tooltipDescription")

class InstructionGroup(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    default_instruction_id: int = Field(..., alias="defaultInstructionId")
    instructions: List[Instruction]

class CrustType(BaseModel):
    id: int
    name: str
    code: str
    sort_order: int = Field(..., alias="sortOrder")

class PizzaSize(BaseModel):
    id: int
    name: str
    size: str
    sort_order: int = Field(..., alias="sortOrder")

class ProductGroup(BaseModel):
    product_group_id: str = Field(..., alias="productGroupId")
    title: str
    description: Optional[str] = None
    image_url: Optional[str] = Field(None, alias="imageURL")
    web_image_url: Optional[str] = Field(None, alias="webImageURL")
    menu_category: str = Field(..., alias="menuCategory")
    # 严格模式：明确处理两种可能的格式
    product_skus: List[str] | Dict[str, str] = Field(default_factory=list, alias="productSkus")
    available_topping_ids: List[int] = Field(default_factory=list, alias="availableToppingIds")
    available_instructions: List[InstructionGroup] = Field(default_factory=list, alias="availableInstructions")
    available_sizes: List[PizzaSize] = Field(default_factory=list, alias="availableSizes")
    available_types: List[CrustType] = Field(default_factory=list, alias="availableTypes")
    default_topping_ids: List[int] = Field(default_factory=list, alias="defaultToppingIds")
    default_sauce_id: Optional[int] = Field(None, alias="defaultSauceId")
    default_size_id: Optional[int] = Field(None, alias="defaultSizeId")
    default_types_id: Optional[int] = Field(None, alias="defaultTypesId")
    max_toppings: int = Field(7, alias="maxToppings")
    max_same_topping: int = Field(2, alias="maxSameTopping")

class DealStep(BaseModel):
    title: Optional[str] = None
    quantity: int
    tag_line: Optional[str] = Field(None, alias="tagLine")
    product_group_ids: List[str] = Field(..., alias="productGroupIds")

class DealConfig(BaseModel):
    deal_id: int = Field(..., alias="dealId")
    offer_code: Optional[str] = Field(None, alias="offerCode")
    title: str
    description: str
    display_price: str = Field(..., alias="displayPrice")
    steps: List[DealStep]
    product_groups: List[ProductGroup] = Field(..., alias="productGroups")

class DealDetail(BaseModel):
    deal: DealConfig
    products: Dict[str, Any] # Map of SKU to its configuration (often same as ProductGroup)

class AvailableOptions(BaseModel):
    available_instructions: List[InstructionGroup] = Field(default_factory=list, alias="availableInstructions")
    available_sizes: List[PizzaSize] = Field(default_factory=list, alias="availableSizes")
    available_topping_ids: List[int] = Field(default_factory=list, alias="availableToppingIds")
    available_types: List[CrustType] = Field(default_factory=list, alias="availableTypes")
    default_topping_ids: List[int] = Field(default_factory=list, alias="defaultToppingIds")
    default_sauce_id: Optional[int] = Field(None, alias="defaultSauceId")
    default_size_id: Optional[int] = Field(None, alias="defaultSizeId")
    default_types_id: Optional[int] = Field(None, alias="defaultTypesId")
    product_group_id: str = Field(..., alias="productGroupId")
    menu_category: str = Field(..., alias="menuCategory")
    is_eam: bool = Field(False, alias="isEam")

class AvailableOptionsMap(BaseModel):
    available_options_by_sku: Dict[str, AvailableOptions] = Field(..., alias="availableOptionsBySku")

# --- 加购选配模型 (Input Models) ---

class ToppingSelection(BaseModel):
    topping_id: int = Field(..., alias="toppingId")
    topping_side: str = Field("WHOLE", alias="toppingSide")
    topping_quantity: int = Field(1, alias="toppingQuantity")

class DealProductSelection(BaseModel):
    sku: str
    product_group_id: str = Field(..., alias="productGroupId")
    quantity: int = 1
    toppings: List[int | ToppingSelection] = Field(default_factory=list)
    sauce_id: Optional[int] = Field(None, alias="sauceId")
    instructions: List[int] = Field(default_factory=list)
    product_modification_codes: List[str] = Field(default_factory=list, alias="productModificationCodes")
    sides: List[Any] = Field(default_factory=list)
    papa_sized: bool = Field(False, alias="papaSized")
    product_configuration_id: int = Field(0, alias="productConfigurationId")
