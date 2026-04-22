from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict

class PapaSize(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    sku: str
# ... (rest of models need this too)
    product_type_id: int = Field(..., alias="productTypeId")
    base_ingredient_type_id: int = Field(..., alias="baseIngredientTypeId")
    size_id: int = Field(..., alias="sizeId")
    customization_id: int = Field(..., alias="customizationId")
    price: float

class ProductDetails(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    sku: str
    name: str
    title: Optional[str] = None
    description: Optional[str] = None
    short_description: Optional[str] = Field(None, alias="shortDescription")
    distinguishing_name: Optional[str] = Field(None, alias="distinguishingName")
    product_type_id: Optional[int] = Field(None, alias="productTypeId")
    base_ingredient_type_id: Optional[int] = Field(None, alias="baseIngredientTypeId")
    size_id: Optional[int] = Field(None, alias="sizeId")
    customization_id: Optional[int] = Field(None, alias="customizationId")
    code: Optional[str] = None
    v6_code: Optional[str] = Field(None, alias="v6Code")
    profit_code: Optional[str] = Field(None, alias="profitCode")
    code_standard_id: Optional[int] = Field(None, alias="codeStandardId")
    display_price: str = Field(..., alias="displayPrice")
    regular_menu_price: Optional[str] = Field(None, alias="regularMenuPrice")
    surcharge: Optional[float] = 0
    max_toppings: Optional[int] = Field(None, alias="maxToppings")
    max_same_topping: Optional[int] = Field(None, alias="maxSameTopping")
    available_sauce_ids: List[int] = Field(default_factory=list, alias="availableSauceIds")
    available_topping_ids: List[int] = Field(default_factory=list, alias="availableToppingIds")
    default_sauce_id: Optional[int] = Field(None, alias="defaultSauceId")
    calories: Optional[int] = None
    number_of_slices: Optional[int] = Field(None, alias="numberOfSlices")
    serving_label: Optional[str] = Field(None, alias="servingLabel")
    serving_size_for_nutrition: Optional[str] = Field(None, alias="servingSizeForNutrition")
    disclaimer_text: Optional[str] = Field(None, alias="disclaimerText")
    image: Optional[str] = None
    web_image: Optional[str] = Field(None, alias="webImage")
    hide_cart_edit_link: bool = Field(False, alias="hideCartEditLink")
    hide_quantity_selector: bool = Field(False, alias="hideQuantitySelector")
    show_product_descriptions: bool = Field(False, alias="showProductDescriptions")
    papa_size: Optional[PapaSize] = Field(None, alias="papaSize")
    complimentary_side_ids: List[int] = Field(default_factory=list, alias="complimentarySideIds")
    eam_flag: bool = Field(False, alias="eamFlag")
    tag: Optional[str] = ""
    num_dup_tops: int = Field(0, alias="numDupTops")

# Toppings related models
class ToppingTier(BaseModel):
    id: int
    display_name: str = Field(..., alias="displayName")
    disclaimer_text: str = Field(..., alias="disclaimerText")
    image: str
    display_price_flag: bool = Field(..., alias="displayPriceFlag")

class ToppingCategory(BaseModel):
    name: str
    description: str
    sort_order: int = Field(..., alias="sortOrder")

class Topping(BaseModel):
    topping_id: int = Field(..., alias="toppingId")
    topping_tier: ToppingTier = Field(..., alias="toppingTier")
    topping_code: str = Field(..., alias="toppingCode")
    title: str
    description: str
    short_description: str = Field(..., alias="shortDescription")
    topping_category: ToppingCategory = Field(..., alias="toppingCategory")
    image: str
    icon_image: str = Field(..., alias="iconImage")
    topping_rank: int = Field(..., alias="toppingRank")
    max_quantity: int = Field(..., alias="maxQuantity")
    calories_by_base_ingredient_size: Dict[str, int] = Field(..., alias="caloriesByBaseIngredientSize")
    national: bool

class ToppingsByCategoryResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    cheese_toppings: List[Topping] = Field(..., alias="cheeseToppings")
    non_cheese_toppings: Dict[str, List[Topping]] = Field(..., alias="nonCheeseToppings")
    all_toppings: Dict[str, List[Topping]] = Field(..., alias="allToppings")

class CrustType(BaseModel):
    id: str
    name: str
    price: float
    calories: int
    image_src: str = Field(..., alias="imageSrc")
    code: str
    size_id: str = Field(..., alias="sizeId")
    sort_order: int = Field(..., alias="sortOrder")

class CrustFlavor(BaseModel):
    id: str
    name: str
    price: float
    code: str
    sort_order: int = Field(..., alias="sortOrder")
    size_id: str = Field(..., alias="sizeId")

class CrustsResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    # 键是 "sizeId-crustTypeId" 格式，例如 "1-4"
    crust_types: Dict[str, List[CrustType]] = Field(..., alias="crustTypes")
    crust_flavors: Dict[str, List[CrustFlavor]] = Field(..., alias="crustFlavors")
