from __future__ import annotations

from typing import List, Optional, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient
    from ..types import DealOffer
    from ..types.deals import DealDetail, AvailableOptionsMap, DealConfig

class DealsModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_by_store(self, store_id: int) -> List[DealOffer]:
        """Fetch all currently available deals for a store."""
        from ..types import DealOffer
        params = {"storeId": store_id, "isDesktop": True}
        res = self.client.get_trpc("deals.getByStore", params, referer="/order/specials")
        if res.status_code == 200:
            deals_raw = res.json().get("result", {}).get("data", {}).get("json", {}).get("deals", [])
            return [DealOffer(**d) for d in deals_raw]
        return []

    def get_deal(self, deal_id: int) -> Optional[DealConfig]:
        """Get detailed configuration info for a specific deal (GET)."""
        from ..types.deals import DealConfig
        params = {"dealId": deal_id, "storeId": self.client.session_data.get("store_id")}
        res = self.client.get_trpc("deals.getDeal", params, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return DealConfig(**data)
        return None

    def get_deal_by_id(self, deal_id: int, store_id: int = None) -> Optional[DealConfig]:
        """Initialize or fetch deal configuration (POST)."""
        from ..types.deals import DealConfig
        if not store_id:
            store_id = self.client.session_data.get("store_id")
            
        payload = {"storeId": store_id, "dealId": deal_id}
        # Note: This is a POST request used to activate or track the deal being configured
        res = self.client.post_trpc("deals.getDealById", payload, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return DealConfig(**data)
        return None

    def get_product_groups_by_cart(self, store_id: int, deals: List[Dict[str, Any]]) -> Dict[str, DealDetail]:
        """Parse product group configurations corresponding to deals in the cart."""
        from ..types.deals import DealDetail
        # API requires a products: [] field even for new deals
        formatted_deals = []
        for d in deals:
            copy = d.copy()
            if "products" not in copy:
                copy["products"] = []
            formatted_deals.append(copy)
            
        params = {
            "deals": formatted_deals, 
            "storeId": store_id,
            "isDesktop": True
        }
        res = self.client.get_trpc("deals.getAllProductGroupsByDealsCart", params, referer="/order/cart")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return {deal_id: DealDetail(**detail) for deal_id, detail in data.items()}
        return {}

    def get_available_options_deals_map(self, store_id: int) -> Dict[str, AvailableOptionsMap]:
        """Fetch the available deal options mapping for a store."""
        from ..types.deals import AvailableOptionsMap
        params = {"storeId": store_id}
        res = self.client.get_trpc("deals.getAvailableOptionsDealsMap", params, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            if not isinstance(data, dict):
                return {}
            return {str(k): AvailableOptionsMap(**v) for k, v in data.items()}
        return {}

    def get_deal_context(self, deal_id: int) -> Optional['DealContext']:
        """[Super Interface] Fetch all required context data for ordering a deal in one go."""
        from ..types.deals import DealContext
        
        # 1. Activate and fetch basic deal configuration
        config = self.get_deal_by_id(deal_id)
        if not config:
            return None
            
        # 2. Fetch all related data (mimicking UI behavior)
        store_id = self.client.session_data.get("store_id")
        
        # 2.1 Toppings
        all_topping_ids = []
        for pg in config.product_groups:
            if pg.available_topping_ids:
                all_topping_ids.extend(pg.available_topping_ids)
        toppings = self.client.catalog.get_toppings(store_id, list(set(all_topping_ids)))
        
        # 2.2 Sauces
        sauces = self.client.catalog.get_sauces(store_id)
        
        # 2.3 Instructions
        instruction_groups = self.client.catalog.get_instruction_groups()
        
        # 2.4 Options mapping (crusts/sizes)
        options_map = self.get_available_options_deals_map(store_id)
        relevant_options = options_map.get(str(deal_id))
        
        # 2.5 Premium crusts and flavor upgrades
        premium_crust_data = self.client.catalog.get_crusts(store_id)
        premium_crusts = premium_crust_data.crust_types if premium_crust_data else {}
        crust_flavors = premium_crust_data.crust_flavors if premium_crust_data else {}
        
        # 2.6 Nutritional info (reference first product group)
        nutritional_info = None
        if config.product_groups:
            nutritional_info = self.client.catalog.get_nutritional_info(config.product_groups[0].product_group_id)
            
        return DealContext(
            dealConfig=config,
            toppings=toppings,
            sauces=sauces,
            instructionGroups=instruction_groups,
            nutritionalInfo=nutritional_info,
            availableOptionsMap=relevant_options,
            premiumCrusts=premium_crusts,
            crustFlavors=crust_flavors
        )
