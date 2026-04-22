from typing import List, Optional, Dict, Any, TYPE_CHECKING
from ..types import CartState

if TYPE_CHECKING:
    from ..client import PajohnsClient

from ..logger import logger

class CartModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def _prepare_cart_payload(self) -> Dict[str, Any]:
        """准备发送给服务器的当前购物车状态负载
        必须包含完整状态，因为 Papa John's 是客户端覆盖机制
        """
        if not self.client.cart_state:
            return {
                "storeId": self.client.session_data.get("store_id", 4106),
                "orderType": "CARRYOUT",
                "products": [],
                "deals": []
            }

        # 使用 model_dump(by_alias=True) 自动处理 Pydantic 到 API 的命名映射
        state_dict = self.client.cart_state.model_dump(by_alias=True, exclude_none=True)
        
        # 针对每个产品进行补全，防止 undefined/Required 错误
        if "products" in state_dict:
            for p in state_dict["products"]:
                for section in ["sectionWhole", "sectionOne", "sectionTwo"]:
                    if section not in p:
                        p[section] = {"toppings": []} if "Whole" in section else None
                if "instructions" not in p: p["instructions"] = []
                if "productModificationCodes" not in p: p["productModificationCodes"] = []
                if "sides" not in p: p["sides"] = []

        if "deals" in state_dict:
            for d in state_dict["deals"]:
                if "products" in d:
                    for dp in d["products"]:
                        for section in ["sectionWhole", "sectionOne", "sectionTwo"]:
                            if section not in dp:
                                dp[section] = {"toppings": []} if "Whole" in section else None
                        if "instructions" not in dp: dp["instructions"] = []
                        if "productModificationCodes" not in dp: dp["productModificationCodes"] = []

        return state_dict

    def refresh(self) -> Optional[CartState]:
        """全量同步并更新本地购物车状态"""
        payload = self._prepare_cart_payload()
        res = self.client.post_trpc("cart.refreshItemsInCart", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            state_data = data.get("state", {})
            price_data = data.get("price", {})
            if state_data:
                try:
                    from ..types.cart import CartPrice
                    self.client.cart_state = CartState(**state_data)
                    if price_data:
                        self.client.cart_price = CartPrice(**price_data)
                    self.client.save_session()
                    return self.client.cart_state
                except Exception as e:
                    logger.error(f"购物车数据解析失败: {e}")
        else:
            logger.error(f"购物车同步失败，HTTP 状态码: {res.status_code}")
            try:
                logger.error(f"响应详情: {res.text}")
            except:
                pass
        return None

    def add_deal(self, deal_id: int, products: List[Dict[str, Any]], promo_code: Optional[str] = None) -> Optional[CartState]:
        """优惠套餐加购
        products: List[Dict] 包含每个产品的定制信息，例如:
        [{"sku": "1-1-4-83", "quantity": 1, "sauceId": 429, "instructions": [...]}]
        """
        payload = {
            "dealId": deal_id,
            "quantity": 1,
            "products": products,
            "currentCartState": self._prepare_cart_payload(),
            "promoCode": promo_code,
            "vendorRewardId": None
        }
        
        response = self.client.post_trpc("cart.addToCartWithDeal", payload, referer="/order/specials")
        if response.status_code == 200:
            json_data = response.json().get("result", {}).get("data", {}).get("json", {})
            state_data = json_data.get("state")
            price_data = json_data.get("price")
            if state_data:
                from ..types.cart import CartPrice
                self.client.cart_state = CartState(**state_data)
                if price_data:
                    self.client.cart_price = CartPrice(**price_data)
                self.client.save_session()
                return self.client.cart_state
        else:
            logger.error(f"加购优惠失败: {response.status_code} - {response.text}")
        return None

    def add_item(self, sku: str, quantity: int = 1, **kwargs) -> Optional[CartState]:
        """普通单品加购
        kwargs 可以包含:
        - sauce_id (sauceId)
        - instructions: List[Dict]
        - product_modification_codes (productModificationCodes): List[str]
        - toppings: List[int] -> 映射到 sectionWhole.toppings
        - section_one, section_two
        - papa_sized, product_configuration_id
        """
        # 构建扁平化的 Payload 结构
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
            elif k in ["section_one", "section_two"]:
                payload[k.replace("_", "O").replace("ne", "ne").replace("wo", "wo")] = v # 简单映射
            else:
                payload[k] = v

        # 补全默认必填字段 (如果 kwargs 没传)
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
            state_data = data.get("state")
            price_data = data.get("price")
            if state_data:
                try:
                    from ..types.cart import CartPrice
                    self.client.cart_state = CartState(**state_data)
                    if price_data:
                        self.client.cart_price = CartPrice(**price_data)
                    self.client.save_session()
                    return self.client.cart_state
                except Exception as e:
                    logger.error(f"购物车状态解析失败: {e}")
        else:
            logger.error(f"加购失败: {res.status_code} - {res.text}")
        return None
