from pydantic import Field
from .base import PajohnsBaseModel, ConfigDict
from typing import List, Optional, Dict, Any

class PapaSize(PajohnsBaseModel):
    model_config = ConfigDict(populate_by_name=True)
    sku: str
# ... (rest of models need this too)
    product_type_id: int = Field(..., alias="productTypeId")
    base_ingredient_type_id: int = Field(..., alias="baseIngredientTypeId")
    size_id: int = Field(..., alias="sizeId")
    customization_id: int = Field(..., alias="customizationId")
    price: float

class ProductDetails(PajohnsBaseModel):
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
class ToppingTier(PajohnsBaseModel):
    id: int
    display_name: str = Field(..., alias="displayName")
    disclaimer_text: str = Field(..., alias="disclaimerText")
    image: str
    display_price_flag: bool = Field(..., alias="displayPriceFlag")

class ToppingCategory(PajohnsBaseModel):
    name: str
    description: str
    sort_order: int = Field(..., alias="sortOrder")

class Topping(PajohnsBaseModel):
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

class ToppingsByCategoryResponse(PajohnsBaseModel):
    model_config = ConfigDict(populate_by_name=True)
    cheese_toppings: List[Topping] = Field(default_factory=list, alias="cheeseToppings")
    non_cheese_toppings: Dict[str, List[Topping]] = Field(default_factory=dict, alias="nonCheeseToppings")
    all_toppings: Dict[str, List[Topping]] = Field(default_factory=dict, alias="allToppings")

class CrustType(PajohnsBaseModel):
    id: str
    name: str
    price: float
    calories: int
    image_src: str = Field(..., alias="imageSrc")
    code: str
    size_id: str = Field(..., alias="sizeId")
    sort_order: int = Field(..., alias="sortOrder")

class CrustFlavor(PajohnsBaseModel):
    id: str
    name: str
    price: float
    code: str
    sort_order: int = Field(..., alias="sortOrder")
    size_id: str = Field(..., alias="sizeId")

class CrustsResponse(PajohnsBaseModel):
    model_config = ConfigDict(populate_by_name=True)
    # Keys are in "sizeId-crustTypeId" format, e.g., "1-4"
    crust_types: Dict[str, List[CrustType]] = Field(default_factory=dict, alias="crustTypes")
    crust_flavors: Dict[str, List[CrustFlavor]] = Field(default_factory=dict, alias="crustFlavors")

class SauceItem(PajohnsBaseModel):
    id: int
    title: str
    description: Optional[str] = None
    icon_image: Optional[str] = Field(None, alias="iconImage")
    sauce_images_for_builder_animation: Optional[Any] = Field(None, alias="sauceImagesForBuilderAnimation")

class NutritionalItem(PajohnsBaseModel):
    order_size: Optional[str] = Field(None, alias="orderSize")
    serving_size: Optional[str] = Field(None, alias="servingSize")
    calories_from_fat: Optional[str] = Field(None, alias="caloriesFromFat")
    cholesterol: Optional[str] = None
    dietary_fiber: Optional[str] = Field(None, alias="dietaryFiber")
    item_size: Optional[str] = Field(None, alias="itemSize")
    pizza_crust_type: Optional[str] = Field(None, alias="pizzaCrustType")
    product_code_ref: Optional[str] = Field(None, alias="productCodeRef")
    protein: Optional[str] = None
    saturated_fat: Optional[str] = Field(None, alias="saturatedFat")
    sodium: Optional[str] = None
    sugars: Optional[str] = None
    total_calories: Optional[str] = Field(None, alias="totalCalories")
    total_carbohydrate: Optional[str] = Field(None, alias="totalCarbohydrate")
    total_fat: Optional[str] = Field(None, alias="totalFat")
    trans_fat: Optional[str] = Field(None, alias="transFat")

class NutritionalInfoResponse(PajohnsBaseModel):
    category_id: Optional[str] = Field(None, alias="categoryId")
    allergens: Optional[str] = None
    allergen_disclaimer_html: Optional[str] = Field(None, alias="allergenDisclaimerHTML")
    usa_nutrition_advice: Optional[str] = Field(None, alias="usaNutritionAdvice")
    nutritional_information: List[NutritionalItem] = Field(default_factory=list, alias="nutritionalInformation")

