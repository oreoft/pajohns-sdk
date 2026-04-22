from typing import List, Optional, Dict, Any, TYPE_CHECKING
from ..types.cart import CartState, CartResponse, CartPrice

if TYPE_CHECKING:
    from ..client import PajohnsClient

from ..logger import logger

class CartModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def _prepare_cart_payload(self) -> Dict[str, Any]:
        """准备发送给服务器的当前购物车状态负载"""
        if not self.client.cart_state:
            return {
                "storeId": self.client.session_data.get("store_id", 4106),
                "orderType": "CARRYOUT",
                "products": [],
                "deals": []
            }

        # 使用 model_dump(by_alias=True) 自动处理 Pydantic 到 API 的命名映射
        state_dict = self.client.cart_state.model_dump(by_alias=True, exclude_none=True)
        
        # 确保基础结构完整，API 有时对缺失字段敏感
        def patch_product(p):
            for section in ["sectionWhole", "sectionOne", "sectionTwo"]:
                if section not in p:
                    p[section] = {"toppings": []} if "Whole" in section else None
            if "instructions" not in p: p["instructions"] = []
            if "productModificationCodes" not in p: p["productModificationCodes"] = []
            if "sides" not in p: p["sides"] = []
            if "papaSized" not in p: p["papaSized"] = False
            if "productConfigurationId" not in p: p["productConfigurationId"] = 0

        if "products" in state_dict:
            for p in state_dict["products"]:
                patch_product(p)

        if "deals" in state_dict:
            for d in state_dict["deals"]:
                if "products" in d:
                    for dp in d["products"]:
                        patch_product(dp)

        return state_dict

    def _handle_cart_response(self, response_json: Dict[str, Any]) -> Optional[CartState]:
        """统一处理加购/刷新的响应"""
        try:
            cart_res = CartResponse(**response_json)
            self.client.cart_state = cart_res.state
            self.client.cart_price = cart_res.price
            self.client.save_session()
            return self.client.cart_state
        except Exception as e:
            logger.error(f"购物车响应解析失败: {e}")
            return None

    def refresh(self) -> Optional[CartState]:
        """全量同步并更新本地购物车状态"""
        payload = self._prepare_cart_payload()
        res = self.client.post_trpc("cart.refreshItemsInCart", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        else:
            logger.error(f"购物车同步失败: {res.status_code} - {res.text}")
        return None

    def add_deal(self, deal_id: int, products: List[Dict[str, Any]], promo_code: Optional[str] = None) -> Optional[CartState]:
        """优惠套餐加购"""
        payload = {
            "dealId": deal_id,
            "quantity": 1,
            "products": products,
            "currentCartState": self._prepare_cart_payload(),
            "promoCode": promo_code,
            "vendorRewardId": None
        }
        
        res = self.client.post_trpc("cart.addToCartWithDeal", payload, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        else:
            logger.error(f"加购优惠失败: {res.status_code} - {res.text}")
        return None

    def add_item(self, sku: str, quantity: int = 1, **kwargs) -> Optional[CartState]:
        """普通单品加购"""
        payload = {
            "sku": sku,
            "quantity": quantity,
            "currentCartState": self._prepare_cart_payload()
        }
        
        # 处理 kwargs 映射到驼峰命名
        mapping = {
            "sauce_id": "sauceId",
            "instructions": "instructions",
            "product_modification_codes": "productModificationCodes",
            "papa_sized": "papaSized",
            "product_configuration_id": "productConfigurationId",
            "sides": "sides"
        }
        
        for k, v in kwargs.items():
            if k in mapping:
                payload[mapping[k]] = v
            elif k == "toppings":
                payload["sectionWhole"] = {"toppings": v}
            elif k == "section_one":
                payload["sectionOne"] = v
            elif k == "section_two":
                payload["sectionTwo"] = v
            else:
                payload[k] = v

        # 补全默认必填字段
        if "instructions" not in payload: payload["instructions"] = []
        if "productModificationCodes" not in payload: payload["productModificationCodes"] = []
        if "sides" not in payload: payload["sides"] = []
        if "sectionWhole" not in payload: payload["sectionWhole"] = {"toppings": []}
        if "sectionOne" not in payload: payload["sectionOne"] = None
        if "sectionTwo" not in payload: payload["sectionTwo"] = None
        if "papaSized" not in payload: payload["papaSized"] = False
        if "productConfigurationId" not in payload: payload["productConfigurationId"] = 0
             
        res = self.client.post_trpc("cart.addToCart", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        else:
            logger.error(f"加购单品失败: {res.status_code} - {res.text}")
        return None
