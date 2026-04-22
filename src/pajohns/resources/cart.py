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
        """准备最简、最稳健的 currentCartState，复刻浏览器行为"""
        shopcart_id = None if reset_id else self.client.session_data.get("shopcart_id")
        store_id = self.client.session_data.get("store_id")
        
        if not store_id:
            logger.warning("⚠️ 尝试准备购物车 Payload，但当前未选择门店。")
            
        existing_products = []
        existing_deals = []
        if self.client.cart_state:
            state_dict = self.client.cart_state.model_dump(by_alias=True, exclude_none=True)
            existing_products = state_dict.get("products", [])
            existing_deals = state_dict.get("deals", [])

        return {
            "shopcartId": shopcart_id,
            "storeId": store_id,
            "orderType": self.client.session_data.get("order_type", "CARRYOUT"),
            "products": existing_products,
            "deals": existing_deals,
            "optOutPromoIds": [],
            "discountPromos": [],
            "trackingPromos": []
        }

    def _handle_cart_response(self, response_json: Dict[str, Any]) -> Optional[CartState]:
        """统一处理加购/刷新的响应"""
        try:
            # 兼容处理：有些响应直接是 json 对象，有些包在 json 字段里
            data = response_json.get("json", response_json) if isinstance(response_json, dict) else response_json
            
            # 提取 state
            state_data = data.get("state", data) if isinstance(data, dict) else {}
            if not state_data:
                return None
                
            self.client.cart_state = CartState.model_validate(state_data)
            
            # 提取 price
            price_data = data.get("price", {})
            if price_data:
                self.client.cart_price = CartPrice.model_validate(price_data)
            
            # 关键：捕获并保存新的 shopcartId
            if self.client.cart_state.shopcart_id:
                self.client.session_data["shopcart_id"] = self.client.cart_state.shopcart_id
                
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
            data = res.json().get("result", {}).get("data", {})
            return self._handle_cart_response(data)
        return None

    def _format_product(self, product_data: Any) -> Dict[str, Any]:
        """统一格式化产品数据，确保符合 API 规范"""
        if hasattr(product_data, "model_dump"):
            p = product_data.model_dump(by_alias=True, exclude_none=True)
        elif isinstance(product_data, dict):
            p = product_data.copy()
        else:
            p = {"sku": product_data, "quantity": 1}

        # 1. 处理配料和底酱
        toppings_raw = p.pop("toppings", [])
        if "modifications" in p:
            mods = p.pop("modifications")
            if isinstance(mods, dict):
                if "toppings" in mods: toppings_raw = mods["toppings"]
                if "crustType" in mods: 
                    p["productModificationCodes"] = [mods["crustType"]]
                if "sauce" in mods:
                    p["sauceId"] = mods["sauce"]

        formatted_toppings = []
        sauce_ids = {429, 426, 425, 424, 423}
        final_sauce_id = p.get("sauceId") or 429
        
        for t in toppings_raw:
            t_id = t if isinstance(t, int) else (t.get("id") if isinstance(t, dict) else t.get("toppingId", None))
            if t_id in sauce_ids:
                final_sauce_id = t_id
                continue
            if t_id:
                formatted_toppings.append(t_id)
        
        p["sectionWhole"] = {"toppings": formatted_toppings}
        p["sauceId"] = final_sauce_id
        p["sectionOne"] = p.get("sectionOne", {"toppings": []})
        p["sectionTwo"] = p.get("sectionTwo", {"toppings": []})
        
        # 2. 注入默认制作要求 (Bake, Cut, Portion, Cheese)
        if "instructions" not in p:
            p["instructions"] = [
                {"groupId": 3, "detailId": 58},
                {"groupId": 4, "detailId": 10},
                {"groupId": 1, "detailId": 1},
                {"groupId": 2, "detailId": 5}
            ]
        
        p["productModificationCodes"] = p.get("productModificationCodes", [])
        p["sides"] = p.get("sides", [])
        p["papaSized"] = p.get("papaSized", False)
        p["productConfigurationId"] = p.get("productConfigurationId", 0)
        p["quantity"] = p.get("quantity", 1)
        
        return p

    def add_deal(self, deal_id: int, quantity: int = 1, options: Dict[str, Any] = None) -> Optional[CartState]:
        """根据 Deal 规则动态加购（摒弃写死的 products 数组）"""
        if options is None:
            options = {}
            
        store_id = self.client.session_data.get("store_id")
        if not store_id:
            print("⚠️ 警告: 会话中缺少 store_id，请先调用 location.set_store()")
            
        # 1. 模拟浏览器行为：先用 POST 请求激活(备案)这个 Deal 会话
        self.client.deals.get_deal_by_id(deal_id)
        
        # 2. 获取该 Deal 的配置详情
        deal_config = self.client.deals.get_deal(deal_id)
        if not deal_config:
            raise ValueError(f"无法获取优惠 ID {deal_id} 的配置信息")
            
        # 3. 提取 Promo Code
        promo_code = deal_config.offer_code
        
        # 4. 根据配置和用户 options 动态生成 products 数组
        products_input = options.get("products", [])
        
        # 如果用户没有传任何具体产品，根据套餐规则自动挑默认的 SKU
        if not products_input:
            for step in deal_config.steps:
                for _ in range(step.quantity):
                    pg_id = step.product_group_ids[0]
                    pg = next((g for g in deal_config.product_groups if g.product_group_id == pg_id), None)
                    if pg and pg.product_skus:
                        sku = pg.product_skus[0] if isinstance(pg.product_skus, list) else list(pg.product_skus.values())[0]
                        # 把外层 options 里的配料直接带给第一个披萨（这是一个简单化策略）
                        p = {"sku": sku}
                        if "toppings" in options:
                            p["toppings"] = options["toppings"]
                        products_input.append(p)
                        
        formatted_products = []
        for i, p_input in enumerate(products_input):
            # 找到该步骤对应的最大配料限制
            step_idx = i if i < len(deal_config.steps) else len(deal_config.steps) - 1
            pg_id = deal_config.steps[step_idx].product_group_ids[0]
            pg = next((g for g in deal_config.product_groups if g.product_group_id == pg_id), None)
            max_toppings = pg.max_toppings if pg else 7
            
            formatted_p = self._format_product(p_input)
            
            # 自动裁剪配料
            tops = formatted_p.get("sectionWhole", {}).get("toppings", [])
            if len(tops) > max_toppings:
                logger.warning(f"⚠️ 产品 {i+1} 配料超限，已自动裁剪至 {max_toppings} 个。")
                formatted_p["sectionWhole"]["toppings"] = tops[:max_toppings]
                
            formatted_products.append(formatted_p)

        # 5. 构建 Payload
        payload = {
            "dealId": deal_id,
            "quantity": quantity,
            "currentCartState": self._prepare_cart_payload(),
            "promoCode": promo_code,
            "products": formatted_products,
            "vendorRewardId": None
        }
        
        # 这个请求使用特殊的 meta，完全复刻您的抓包
        raw_payload = {
            "json": payload,
            "meta": {"values": {"vendorRewardId": ["undefined"]}}
        }
        
        logger.debug(f"📤 发送加购请求 (Deal: {deal_id}): {promo_code}")
        res = self.client.post_trpc("cart.addToCartWithDeal", raw_payload)
        
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {})
            return self._handle_cart_response(data)
            
        logger.error(f"❌ 加购失败 (状态码: {res.status_code}): {res.text}")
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
