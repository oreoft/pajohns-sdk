from pydantic import Field
from .base import PajohnsBaseModel
from typing import Optional, List, Dict, Any, Union

class DealPrice(PajohnsBaseModel):
    regular_menu_price: Optional[str] = Field(None, alias="regularMenuPrice")
    display_price: Optional[str] = Field(None, alias="displayPrice")
    show_strikethrough_price: bool = Field(False, alias="showStrikethroughPrice")

class DealPriceComponents(PajohnsBaseModel):
    display_price: Optional[str] = Field(None, alias="displayPrice")
    prefix: Optional[str] = ""
    suffix: Optional[str] = ""
    currency_mark: Optional[str] = Field("$", alias="currencyMark")
    regular_menu_price: Optional[str] = Field(None, alias="regularMenuPrice")
    show_strikethrough_price: bool = Field(False, alias="showStrikethroughPrice")

class DealSourceImages(PajohnsBaseModel):
    image: Optional[str] = None
    web_image: Optional[str] = Field(None, alias="webImage")
    square_image: Optional[str] = Field(None, alias="squareImage")

class DealOffer(PajohnsBaseModel):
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

class Instruction(PajohnsBaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    code: Optional[str] = None
    sort_order: Optional[int] = Field(None, alias="sortOrder")
    tooltip_description: Optional[str] = Field(None, alias="tooltipDescription")

class InstructionGroup(PajohnsBaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    default_instruction_id: Optional[int] = Field(None, alias="defaultInstructionId")
    instructions: Optional[List[Instruction]] = Field(default_factory=list)

class CrustType(PajohnsBaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    code: Optional[str] = None
    sort_order: Optional[int] = Field(None, alias="sortOrder")

class PizzaSize(PajohnsBaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    size: Optional[str] = None
    sort_order: Optional[int] = Field(None, alias="sortOrder")

class ProductGroup(PajohnsBaseModel):
    product_group_id: Optional[str] = Field(None, alias="productGroupId")
    title: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = Field(None, alias="imageURL")
    web_image_url: Optional[str] = Field(None, alias="webImageURL")
    menu_category: Optional[str] = Field(None, alias="menuCategory")
    product_skus: Optional[Union[List[str], Dict[str, str]]] = Field(default_factory=list, alias="productSkus")
    available_topping_ids: Optional[List[int]] = Field(default_factory=list, alias="availableToppingIds")
    available_instructions: Optional[List[InstructionGroup]] = Field(default_factory=list, alias="availableInstructions")
    available_sizes: Optional[List[PizzaSize]] = Field(default_factory=list, alias="availableSizes")
    available_types: Optional[List[CrustType]] = Field(default_factory=list, alias="availableTypes")
    default_topping_ids: Optional[List[int]] = Field(default_factory=list, alias="defaultToppingIds")
    default_sauce_id: Optional[int] = Field(None, alias="defaultSauceId")
    default_size_id: Optional[int] = Field(None, alias="defaultSizeId")
    default_types_id: Optional[int] = Field(None, alias="defaultTypesId")
    max_toppings: Optional[int] = Field(7, alias="maxToppings")
    max_same_topping: Optional[int] = Field(2, alias="maxSameTopping")

class DealStep(PajohnsBaseModel):
    title: Optional[str] = None
    quantity: Optional[int] = 1
    tag_line: Optional[str] = Field(None, alias="tagLine")
    product_group_ids: Optional[List[str]] = Field(default_factory=list, alias="productGroupIds")

class DealConfig(PajohnsBaseModel):
    deal_id: Optional[int] = Field(None, alias="dealId")
    offer_code: Optional[str] = Field(None, alias="offerCode")
    title: Optional[str] = None
    description: Optional[str] = None
    display_price: Optional[str] = Field(None, alias="displayPrice")
    steps: Optional[List[DealStep]] = Field(default_factory=list)
    product_groups: Optional[List[ProductGroup]] = Field(default_factory=list, alias="productGroups")

class DealDetail(PajohnsBaseModel):
    deal: Optional[DealConfig] = None
    products: Optional[Dict[str, Any]] = Field(default_factory=dict) # Map of SKU to its configuration

class AvailableOptions(PajohnsBaseModel):
    available_instructions: Optional[List[InstructionGroup]] = Field(default_factory=list, alias="availableInstructions")
    available_sizes: Optional[List[PizzaSize]] = Field(default_factory=list, alias="availableSizes")
    available_topping_ids: Optional[List[int]] = Field(default_factory=list, alias="availableToppingIds")
    available_types: Optional[List[CrustType]] = Field(default_factory=list, alias="availableTypes")
    default_topping_ids: Optional[List[int]] = Field(default_factory=list, alias="defaultToppingIds")
    default_sauce_id: Optional[int] = Field(None, alias="defaultSauceId")
    default_size_id: Optional[int] = Field(None, alias="defaultSizeId")
    default_types_id: Optional[int] = Field(None, alias="defaultTypesId")
    product_group_id: str = Field(..., alias="productGroupId")
    menu_category: str = Field(..., alias="menuCategory")
    is_eam: bool = Field(False, alias="isEam")

class AvailableOptionsMap(PajohnsBaseModel):
    available_options_by_sku: Dict[str, AvailableOptions] = Field(..., alias="availableOptionsBySku")

# --- Deal Customization Input Models ---

class ToppingSelection(PajohnsBaseModel):
    topping_id: int = Field(..., alias="toppingId")
    topping_side: str = Field("WHOLE", alias="toppingSide")
    topping_quantity: int = Field(1, alias="toppingQuantity")

class DealProductSelection(PajohnsBaseModel):
    sku: str
    product_group_id: str = Field(..., alias="productGroupId")
    quantity: int = 1
    toppings: List[Union[int, ToppingSelection]] = Field(default_factory=list)
    sauce_id: Optional[int] = Field(None, alias="sauceId")
    instructions: List[int] = Field(default_factory=list)
    product_modification_codes: List[str] = Field(default_factory=list, alias="productModificationCodes")
    sides: List[Any] = Field(default_factory=list)
    papa_sized: bool = Field(False, alias="papaSized")
    product_configuration_id: int = Field(0, alias="productConfigurationId")

class DealContext(PajohnsBaseModel):
    deal_config: DealConfig = Field(..., alias="dealConfig")
    toppings: Optional[Any] = None
    sauces: List[Any] = Field(default_factory=list)
    instruction_groups: List[Any] = Field(default_factory=list, alias="instructionGroups")
    nutritional_info: Optional[Any] = Field(None, alias="nutritionalInfo")
    available_options_map: Optional[AvailableOptionsMap] = Field(None, alias="availableOptionsMap")
    premium_crusts: Dict[str, List[Any]] = Field(default_factory=dict, alias="premiumCrusts")
    crust_flavors: Dict[str, List[Any]] = Field(default_factory=dict, alias="crustFlavors")
