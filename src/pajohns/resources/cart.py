from __future__ import annotations

from typing import Optional, Dict, Any, TYPE_CHECKING

from ..types.cart import CartState, CartPrice

if TYPE_CHECKING:
    from ..client import PajohnsClient

from ..logger import logger

class CartModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def _prepare_cart_payload(self, reset_id: bool = False, options: Dict[str, Any] = None) -> Dict[str, Any]:
        """准备最简、最稳健的 currentCartState，复刻浏览器行为"""
        shopcart_id = None if reset_id else self.client.session_data.get("shopcart_id")
        store_id = self.client.session_data.get("store_id")
        
        if not store_id:
            # 1. 尝试从 cart_state 找
            if self.client.cart_state:
                store_id = self.client.cart_state.store_id
            # 2. 尝试从 cookies 的 location 字段找
            if not store_id:
                loc_cookie = self.client.session.cookies.get("location")
                if loc_cookie:
                    import re
                    match = re.search(r"storeId=(\d+)", loc_cookie)
                    if match: store_id = int(match.group(1))
            
            if store_id:
                self.client.session_data["store_id"] = store_id
            else:
                logger.warning("⚠️ 购物车 Payload 缺失 storeId，可能会导致服务器返回 400。建议先设置 client.session_data['store_id']。")
            
        existing_products = []
        existing_deals = []
        existing_discount_promos = options.get("discountPromos", []) if isinstance(options, dict) else []
        
        if self.client.cart_state:
            state_dict = self.client.cart_state.model_dump(by_alias=True, exclude_none=False)
            existing_products = state_dict.get("products", [])
            existing_deals = state_dict.get("deals", [])
            if not existing_discount_promos:
                existing_discount_promos = state_dict.get("discountPromos", [])

        return {
            "shopcartId": shopcart_id,
            "storeId": store_id,
            "orderType": self.client.session_data.get("order_type", "CARRYOUT"),
            "orderReadyTime": None,
            "deliveryTerritoryId": self.client.session_data.get("delivery_territory_id"),
            "noContactDelivery": False,
            "products": existing_products,
            "optOutPromoIds": [],
            "statuses": None,
            "statusMessages": None,
            "discountPromos": existing_discount_promos,
            "trackingPromos": [],
            "deals": existing_deals,
            "grandTotal": state_dict.get("grandTotal", 0.0) if self.client.cart_state else 0.0,
            "loyaltyResponseDetail": state_dict.get("loyaltyResponseDetail", {
                "hashOfCart": None,
                "allPassed": None,
                "rewardsPassed": None,
                "couponsPassed": False,
                "bankedRewardsPassed": None,
                "redemptionCodes": None,
                "accumulatedOfferDiscount": None,
                "bankedRewardsUsed": None,
                "redeemptionReponses": None,
                "redemptionErrors": None
            }) if self.client.cart_state else {
                "hashOfCart": None, "allPassed": None, "rewardsPassed": None,
                "couponsPassed": False, "bankedRewardsPassed": None,
                "redemptionCodes": None, "accumulatedOfferDiscount": None,
                "bankedRewardsUsed": None, "redeemptionReponses": None, "redemptionErrors": None
            },
            "maxBankedRewardsToUse": None,
            "estimatedLoyaltyPoints": state_dict.get("estimatedLoyaltyPoints", 0) if self.client.cart_state else 0
        }

    def _handle_cart_response(self, response_json: Dict[str, Any]) -> Optional[CartState]:
        """统一处理加购/刷新的响应，确保内存状态与服务器绝对同步"""
        try:
            # 兼容处理：tRPC 响应结构解析
            data = response_json.get("result", {}).get("data", {}).get("json", {})
            if not data:
                data = response_json.get("json", response_json)
            
            # 0. 业务冲突校验：深度检查各个层级的 statusMessages
            status_messages = data.get("statusMessages")
            if not status_messages and "state" in data:
                status_messages = data["state"].get("statusMessages")
            
            if status_messages:
                for msg in status_messages:
                    code = msg.get("code")
                    if code not in ["OK_INFO", "OK"]:
                        error_msg = f"❌ 购物车业务冲突 [{code}]: {msg.get('description')}"
                        logger.error(error_msg)
                        raise ValueError(error_msg)
            
            # 1. 提取并更新 state
            state_data = data.get("state") or data
            if isinstance(state_data, dict) and "products" in state_data:
                self.client.cart_state = CartState.model_validate(state_data)
                
                # 校验：如果这是加购请求，但购物车依然为空，说明有问题
                if not self.client.cart_state.products and not self.client.cart_state.deals:
                    logger.debug("⚠️ 服务器返回了 200，但购物车依然为空，可能存在未捕获的业务限制。")
                
                # 2. 关键：同步最新的 shopcartId 到会话
                new_id = self.client.cart_state.shopcart_id
                if new_id:
                    self.client.session_data["shopcart_id"] = new_id
                    logger.debug(f"🔄 Shopcart ID 已更新: {new_id}")
            
            # 3. 提取并更新 price
            price_data = data.get("price")
            if isinstance(price_data, dict):
                self.client.cart_price = CartPrice.model_validate(price_data)
            
            self.client.save_session()
            return self.client.cart_state
        except Exception as e:
            logger.error(f"❌ 购物车响应同步失败: {e}")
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
        p["sectionOne"] = p.get("sectionOne", None)
        p["sectionTwo"] = p.get("sectionTwo", None)
        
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

    def add_deal(self, deal_id: int, quantity: int = 1, options: Dict[str, Any] = None, promo_code: str = None) -> Optional[CartState]:
        """根据 Deal 规则动态加购（摒弃写死的 products 数组）"""
        if options is None:
            options = {}
            
        store_id = self.client.session_data.get("store_id")
        if not store_id:
            print("⚠️ 警告: 会话中缺少 store_id，请先调用 location.set_store()")
            
        # 1. 串行获取 Deal 配置：先通过 POST 激活并直接获取配置详情
        deal_config = self.client.deals.get_deal_by_id(deal_id)
        if not deal_config:
            # Fallback: 如果 POST 失败，尝试 GET (可能是已激活的 Deal)
            deal_config = self.client.deals.get_deal(deal_id)
            
        if not deal_config:
            logger.error(f"❌ 无法从服务器获取 Deal {deal_id} 的任何配置信息。")
            return None
            
        promo_code = options.get("promoCode") or deal_config.offer_code or ""
        
        # 2. 组装产品信息
        products_input = options.get("products", [])
        formatted_products = []
        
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
            # 找到该步骤对应的配置
            step_idx = i if i < len(deal_config.steps) else len(deal_config.steps) - 1
            pg_id = p_input.get("productGroupId") or deal_config.steps[step_idx].product_group_ids[0]
            pg = next((g for g in deal_config.product_groups if g.product_group_id == pg_id), None)
            
            # 1. 基础字段 (严格对齐 UI：不带 productGroupId, sectionOne/Two 默认空对象)
            formatted_p = {
                "sku": p_input.get("sku") or (pg.product_skus[0] if pg and pg.product_skus else None),
                "quantity": p_input.get("quantity", 1),
                "sauceId": p_input.get("sauceId") or (pg.default_sauce_id if pg else 429),
                "papaSized": p_input.get("papaSized", False),
                "productConfigurationId": p_input.get("productConfigurationId", 0),
                "productModificationCodes": [],
                "sides": [],
                "sectionOne": p_input.get("sectionOne", {"toppings": []}),
                "sectionTwo": p_input.get("sectionTwo", {"toppings": []}),
            }
            
            # 1.1 自动填充配料 (Toppings)
            # 如果没传 sectionWhole 且没传 toppings，则取 pg 里的 default_topping_ids
            if "sectionWhole" not in p_input and "toppings" not in p_input:
                default_toppings = pg.default_topping_ids if pg and pg.default_topping_ids else []
                formatted_p["sectionWhole"] = {"toppings": default_toppings}
            else:
                formatted_p["sectionWhole"] = p_input.get("sectionWhole", {"toppings": p_input.get("toppings", [])})
            
            # 2. 自动化指令 (Instructions)
            if "instructions" not in p_input:
                instrs = []
                if pg and pg.available_instructions:
                    for instr_group in pg.available_instructions:
                        instrs.append({
                            "groupId": instr_group.id, 
                            "detailId": instr_group.default_instruction_id
                        })
                else:
                    # 保底默认指令
                    instrs = [{"groupId":3,"detailId":58},{"groupId":4,"detailId":10},{"groupId":1,"detailId":1},{"groupId":2,"detailId":5}]
                formatted_p["instructions"] = instrs
            else:
                formatted_p["instructions"] = p_input["instructions"]
                
            formatted_products.append(formatted_p)

        # 5. 构建 Payload
        # 注意：当前要加的券只放在外层，不放在 currentCartState.discountPromos 里，否则会报 CONFLICT
        discount_promos = []
        if self.client.cart_state:
            # 继承购物车里“已有”的券
            state_dict = self.client.cart_state.model_dump(by_alias=True)
            all_promos = state_dict.get("discountPromos", [])
            # 过滤掉当前正在使用的这个券号 (不区分大小写)
            discount_promos = [
                p for p in all_promos 
                if p.get("promoCode", "").upper() != (promo_code or "").upper()
            ]

        payload = {
            "dealId": deal_id,
            "quantity": quantity,
            "currentCartState": self._prepare_cart_payload(options={"discountPromos": discount_promos}),
            "promoCode": promo_code,
            "products": formatted_products,
            "vendorRewardId": None
        }
        
        # 6. 完全复刻抓包：json + meta 结构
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
