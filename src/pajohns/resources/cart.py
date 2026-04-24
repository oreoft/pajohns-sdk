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
        """Prepare the minimal, most robust currentCartState, mimicking browser behavior."""
        shopcart_id = None if reset_id else self.client.session_data.get("shopcart_id")
        store_id = self.client.session_data.get("store_id")
        
        if not store_id:
            # 1. Try to find from cart_state
            if self.client.cart_state:
                store_id = self.client.cart_state.store_id
            # 2. Try to find from location cookie
            if not store_id:
                loc_cookie = self.client.session.cookies.get("location")
                if loc_cookie:
                    import re
                    match = re.search(r"storeId=(\d+)", loc_cookie)
                    if match: store_id = int(match.group(1))
            
            if store_id:
                self.client.session_data["store_id"] = store_id
            else:
                logger.warning("⚠️ Cart payload missing storeId, might cause 400 error. Setting client.session_data['store_id'] first is recommended.")
            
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
        """Uniformly handles add-to-cart/refresh responses, ensuring local state is synced with server."""
        try:
            # Handle tRPC response structure
            data = response_json.get("result", {}).get("data", {}).get("json", {})
            if not data:
                data = response_json.get("json", response_json)
            
            # 0. Business conflict check: Deep check statusMessages at all levels
            status_messages = data.get("statusMessages")
            if not status_messages and "state" in data:
                status_messages = data["state"].get("statusMessages")
            
            if status_messages:
                for msg in status_messages:
                    code = msg.get("code")
                    if code not in ["OK_INFO", "OK"]:
                        error_msg = f"❌ Cart business conflict [{code}]: {msg.get('description')}"
                        logger.error(error_msg)
                        raise ValueError(error_msg)
            
            # 1. Extract and update state
            state_data = data.get("state") or data
            if isinstance(state_data, dict) and "products" in state_data:
                self.client.cart_state = CartState.model_validate(state_data)
                
                # Check: If add-to-cart request succeeded but cart is still empty, something is wrong
                if not self.client.cart_state.products and not self.client.cart_state.deals:
                    logger.debug("⚠️ Server returned 200, but cart is still empty. Possible uncaught business restriction.")
                
                # 2. Critical: Sync latest shopcartId to session
                new_id = self.client.cart_state.shopcart_id
                if new_id:
                    self.client.session_data["shopcart_id"] = new_id
                    logger.debug(f"🔄 Shopcart ID updated: {new_id}")
            
            # 3. Extract and update price
            price_data = data.get("price")
            if isinstance(price_data, dict):
                self.client.cart_price = CartPrice.model_validate(price_data)
            
            self.client.save_session()
            return self.client.cart_state
        except Exception as e:
            logger.error(f"❌ Cart response sync failed: {e}")
            return None

    def refresh(self) -> Optional[CartState]:
        """Fully sync and update local cart state."""
        payload = self._prepare_cart_payload()
        res = self.client.post_trpc("cart.refreshItemsInCart", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {})
            return self._handle_cart_response(data)
        return None

    def _format_product(self, product_data: Any) -> Dict[str, Any]:
        """Uniformly format product data to comply with API specs."""
        if hasattr(product_data, "model_dump"):
            p = product_data.model_dump(by_alias=True, exclude_none=True)
        elif isinstance(product_data, dict):
            p = product_data.copy()
        else:
            p = {"sku": product_data, "quantity": 1}

        # 1. Handle toppings and sauce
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
        
        # 2. Inject default instructions (Bake, Cut, Portion, Cheese)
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
        """Dynamically add a deal to the cart based on deal rules."""
        if options is None:
            options = {}
            
        store_id = self.client.session_data.get("store_id")
        if not store_id:
            logger.warning("⚠️ Warning: store_id missing in session. Please call location.set_store() first.")
            
        # 1. Fetch Deal config: Try POST first to activate and get details
        deal_config = self.client.deals.get_deal_by_id(deal_id)
        if not deal_config:
            # Fallback: If POST fails, try GET (might be an already activated Deal)
            deal_config = self.client.deals.get_deal(deal_id)
            
        if not deal_config:
            logger.error(f"❌ Could not fetch configuration for Deal {deal_id} from server.")
            return None
            
        promo_code = options.get("promoCode") or deal_config.offer_code or ""
        
        # 2. Assemble product info
        products_input = options.get("products", [])
        formatted_products = []
        
        # Auto-pick default SKUs if no specific products provided
        if not products_input:
            for step in deal_config.steps:
                for _ in range(step.quantity):
                    pg_id = step.product_group_ids[0]
                    pg = next((g for g in deal_config.product_groups if g.product_group_id == pg_id), None)
                    if pg and pg.product_skus:
                        sku = pg.product_skus[0] if isinstance(pg.product_skus, list) else list(pg.product_skus.values())[0]
                        p = {"sku": sku}
                        if "toppings" in options:
                            p["toppings"] = options["toppings"]
                        products_input.append(p)
                        
        formatted_products = []
        for i, p_input in enumerate(products_input):
            step_idx = i if i < len(deal_config.steps) else len(deal_config.steps) - 1
            pg_id = p_input.get("productGroupId") or deal_config.steps[step_idx].product_group_ids[0]
            pg = next((g for g in deal_config.product_groups if g.product_group_id == pg_id), None)
            
            # 1. Basic fields (aligned with UI: no productGroupId, sectionOne/Two as default empty objects)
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
            
            # 1.1 Auto-fill toppings
            if "sectionWhole" not in p_input and "toppings" not in p_input:
                default_toppings = pg.default_topping_ids if pg and pg.default_topping_ids else []
                formatted_p["sectionWhole"] = {"toppings": default_toppings}
            else:
                formatted_p["sectionWhole"] = p_input.get("sectionWhole", {"toppings": p_input.get("toppings", [])})
            
            # 2. Auto-fill instructions
            if "instructions" not in p_input:
                instrs = []
                if pg and pg.available_instructions:
                    for instr_group in pg.available_instructions:
                        instrs.append({
                            "groupId": instr_group.id, 
                            "detailId": instr_group.default_instruction_id
                        })
                else:
                    # Default baseline instructions
                    instrs = [{"groupId":3,"detailId":58},{"groupId":4,"detailId":10},{"groupId":1,"detailId":1},{"groupId":2,"detailId":5}]
                formatted_p["instructions"] = instrs
            else:
                formatted_p["instructions"] = p_input["instructions"]
                
            formatted_products.append(formatted_p)

        # 5. Build Payload (Flatten products to the top level under json)
        discount_promos = []
        if self.client.cart_state:
            # Inherit existing promos in cart
            state_dict = self.client.cart_state.model_dump(by_alias=True)
            all_promos = state_dict.get("discountPromos", [])
            # Filter out current promo to avoid conflicts
            discount_promos = [
                p for p in all_promos 
                if p.get("promoCode", "").upper() != (promo_code or "").upper()
            ]

        payload = {
            "json": {
                "dealId": deal_id,
                "quantity": quantity,
                "products": formatted_products,
                "currentCartState": self._prepare_cart_payload(options={"discountPromos": discount_promos}),
                "promoCode": promo_code,
                "vendorRewardId": None
            },
            "meta": {
                "values": {
                    "vendorRewardId": ["undefined"]
                }
            }
        }
        
        logger.debug(f"📤 Sending add-to-cart (Deal: {deal_id}): {promo_code}")
        res = self.client.post_trpc("cart.addToCartWithDeal", payload)
        
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {})
            return self._handle_cart_response(data)
            
        logger.error(f"❌ Add-to-cart failed (Status: {res.status_code}): {res.text}")
        return None

    def add_item(self, sku: str, quantity: int = 1, **kwargs) -> Optional[CartState]:
        """Standard item add-to-cart."""
        raw_product = {"sku": sku, "quantity": quantity}
        for k, v in kwargs.items():
            key = k.replace("_", "") if "_" in k else k
            raw_product[key] = v
            
        formatted_product = self._format_product(raw_product)
        
        # Wrapper for tRPC cart.addToCart
        payload = {
            "json": {
                **formatted_product,
                "currentCartState": self._prepare_cart_payload()
            }
        }
             
        res = self.client.post_trpc("cart.addToCart", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return self._handle_cart_response(data)
        return None

    def remove(self, shopcart_item_id: str) -> Optional[CartState]:
        """Remove an item or deal from cart."""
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
        """Clear the cart (locally, will sync on next API call)."""
        self.client.cart_state = None
        self.client.cart_price = None
        self.client.save_session()
        logger.info("✨ Local cart state reset (will sync to server on next update).")
        return True
