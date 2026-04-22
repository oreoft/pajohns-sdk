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

    def _prepare_cart_payload(self, reset_id: bool = False) -> Dict[str, Any]:
        """准备发送给 API 的 currentCartState，确保空状态能覆盖服务端"""
        shopcart_id = None if reset_id else self.client.session_data.get("shopcart_id")
        
        if not self.client.cart_state or reset_id:
            return {
                "shopcartId": shopcart_id,
                "storeId": self.client.session_data.get("store_id", 4106),
                "orderType": "CARRYOUT",
                "products": [],
                "deals": [],
                "optOutPromoIds": [],
                "discountPromos": [],
                "trackingPromos": []
            }
        
        # 即使有状态，也确保 products 和 deals 是列表格式
        state_dict = self.client.cart_state.model_dump(by_alias=True, exclude_none=True)
        if "products" not in state_dict: state_dict["products"] = []
        if "deals" not in state_dict: state_dict["deals"] = []
        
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
            
            # 关键：捕获并保存新的 shopcartId，绝不让 ID 链路断开
            if cart_res.state and cart_res.state.shopcart_id:
                old_id = self.client.session_data.get("shopcart_id")
                new_id = cart_res.state.shopcart_id
                if old_id != new_id:
                    logger.debug(f"🔄 ShopcartId 发生漂移: {old_id} -> {new_id}")
                    self.client.session_data["shopcart_id"] = new_id
                
            self.client.save_session()
            return self.client.cart_state
        except Exception as e:
            logger.error(f"购物车响应解析失败: {e}")
            return None

    def refresh(self) -> Optional[CartState]:
        """全量同步并更新本地购物车状态 (使用扁平化 Payload)"""
        # refreshItemsInCart 要求直接铺开 currentCartState 的所有字段
        payload = self._prepare_cart_payload()
        res = self.client.post_trpc("cart.refreshItemsInCart", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        else:
            logger.error(f"购物车同步失败: {res.status_code} - {res.text}")
        return None

    def _format_product(self, product_data: Any) -> Dict[str, Any]:
        """统一格式化产品数据，确保符合 API 规范"""
        from ..types.deals import DealProductSelection, ToppingSelection
        
        # 如果是模型，先转为字典 (使用别名)
        if hasattr(product_data, "model_dump"):
            p = product_data.model_dump(by_alias=True, exclude_none=True)
        elif isinstance(product_data, dict):
            p = product_data.copy()
        else:
            raise ValueError(f"不支持的产品数据类型: {type(product_data)}")
        
        # 智能识别酱料 ID (通常 > 400 且在可用酱料列表中，或根据已知 ID 识别)
        # 这里为了稳健，如果 toppings 中出现了常见的酱料 ID，我们将其移动到 sauceId
        sauce_ids = {731, 426, 503, 429, 428}
        
        # 处理 sectionWhole/One/Two
        if "sectionWhole" not in p:
            toppings = p.pop("toppings", [])
            formatted_toppings = []
            final_sauce_id = p.get("sauceId") or 429
            
            for t in toppings:
                t_id = t if isinstance(t, int) else (t.get("toppingId") if isinstance(t, dict) else getattr(t, "topping_id", None))
                
                if t_id in sauce_ids:
                    final_sauce_id = t_id
                    continue
                
                # 浏览器标准：如果 toppingSide 是 WHOLE 且 quantity 是 1，直接发 ID
                formatted_toppings.append(t_id)
            
            p["sectionWhole"] = {"toppings": formatted_toppings}
            p["sauceId"] = final_sauce_id

        # 浏览器标准：sectionOne 和 sectionTwo 必须是 {"toppings": []}
        if p.get("sectionOne") is None: p["sectionOne"] = {"toppings": []}
        if p.get("sectionTwo") is None: p["sectionTwo"] = {"toppings": []}
        
        # 处理必填默认字段
        defaults = {
            "instructions": [
                {"groupId": 3, "detailId": 58},
                {"groupId": 4, "detailId": 10},
                {"groupId": 1, "detailId": 1},
                {"groupId": 2, "detailId": 5}
            ],
            "productModificationCodes": [],
            "sides": [],
            "papaSized": False,
            "productConfigurationId": 0,
            "quantity": p.get("quantity", 1),
        }
        for key, val in defaults.items():
            if key not in p:
                p[key] = val
        
        return p

    def add_deal(self, deal_id: int, products: List[Any], promo_code: Optional[str] = None) -> Optional[CartState]:
        """优惠套餐加购"""
        formatted_products = [self._format_product(p) for p in products]
        payload = {
            "dealId": deal_id,
            "quantity": 1,
            "products": formatted_products,
            "currentCartState": self._prepare_cart_payload(reset_id=True), # 强制重置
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

    def remove(self, shopcart_item_id: str) -> Optional[CartState]:
        """从购物车移除单品或套餐"""
        payload = {
            "shopcartItemId": shopcart_item_id,
            "currentCartState": self._prepare_cart_payload()
        }
        res = self.client.post_trpc("cart.removeFromCart", payload, referer="/order/cart")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        return None

    def empty(self) -> bool:
        """一键清空购物车 (通过清除本地状态实现，下一次 API 请求将覆盖服务端)"""
        self.client.cart_state = None
        self.client.cart_price = None
        self.client.save_session()
        print("✨ 本地购物车状态已重置 (下一次加购将同步至服务器)。")
        return True
