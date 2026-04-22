from __future__ import annotations
from typing import List, Optional, Dict, Any, TYPE_CHECKING
from ..types.cart import CartState, CartResponse, CartPrice

if TYPE_CHECKING:
    from ..client import PajohnsClient
    from ..types.deals import DealProductSelection, ToppingSelection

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

    def _format_product(self, product_data: Dict[str, Any] | DealProductSelection) -> Dict[str, Any]:
        """统一格式化产品数据，确保符合 API 规范"""
        # 如果是模型，先转为字典 (使用别名)
        if isinstance(product_data, DealProductSelection):
            p = product_data.model_dump(by_alias=True, exclude_none=True)
        else:
            p = product_data.copy()
        
        # 处理 sectionWhole/One/Two
        if "sectionWhole" not in p:
            toppings = p.pop("toppings", [])
            formatted_toppings = []
            for t in toppings:
                if isinstance(t, int):
                    formatted_toppings.append({
                        "toppingId": t,
                        "toppingSide": "WHOLE",
                        "toppingQuantity": 1
                    })
                elif isinstance(t, (dict, ToppingSelection)):
                    # 如果是模型或字典，补全默认值
                    t_dict = t.model_dump(by_alias=True) if hasattr(t, "model_dump") else t.copy()
                    if "toppingSide" not in t_dict: t_dict["toppingSide"] = "WHOLE"
                    if "toppingQuantity" not in t_dict: t_dict["toppingQuantity"] = 1
                    formatted_toppings.append(t_dict)
            
            p["sectionWhole"] = {"toppings": formatted_toppings}
        
        if "sectionOne" not in p: p["sectionOne"] = None
        if "sectionTwo" not in p: p["sectionTwo"] = None
        
        # 处理必填默认字段
        defaults = {
            "instructions": [],
            "productModificationCodes": [],
            "sides": [],
            "papaSized": False,
            "productConfigurationId": 0,
            "quantity": p.get("quantity", 1),
            "sauceId": p.get("sauceId") or 429
        }
        for key, val in defaults.items():
            if key not in p:
                p[key] = val
        
        return p

    def add_deal(self, deal_id: int, products: List[Dict[str, Any] | DealProductSelection], promo_code: Optional[str] = None) -> Optional[CartState]:
        """优惠套餐加购"""
        formatted_products = [self._format_product(p) for p in products]
        payload = {
            "dealId": deal_id,
            "quantity": 1,
            "products": formatted_products,
            "currentCartState": self._prepare_cart_payload(),
            "promoCode": promo_code,
            "vendorRewardId": None
        }
        
        import json
        logger.debug(f"加购优惠 Payload: {json.dumps(payload, indent=2)}")
        
        res = self.client.post_trpc("cart.addToCartWithDeal", payload, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        else:
            logger.error(f"加购优惠失败: {res.status_code} - {res.text}")
        return None

    def add_item(self, sku: str, quantity: int = 1, **kwargs) -> Optional[CartState]:
        """普通单品加购"""
        # 将 kwargs 转换为模型需要的字段
        raw_product = {"sku": sku, "quantity": quantity}
        for k, v in kwargs.items():
            # 简单映射
            key = k.replace("_", "") if "_" in k else k
            if key == "toppings": key = "toppings"
            raw_product[key] = v
            
        payload = self._format_product(raw_product)
        payload["currentCartState"] = self._prepare_cart_payload()
             
        res = self.client.post_trpc("cart.addToCart", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        else:
            logger.error(f"加购单品失败: {res.status_code} - {res.text}")
        return None
