from typing import List, Optional, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient

class DealsModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_by_store(self, store_id: int) -> List['DealOffer']:
        """获取门店当前所有优惠"""
        from ..types import DealOffer
        params = {"storeId": store_id, "isDesktop": True}
        res = self.client.get_trpc("deals.getByStore", params, referer="/order/specials")
        if res.status_code == 200:
            deals_raw = res.json().get("result", {}).get("data", {}).get("json", {}).get("deals", [])
            return [DealOffer(**d) for d in deals_raw]
        return []

    def get_product_groups_by_cart(self, store_id: int, deals: List[Dict[str, Any]]) -> Dict[str, 'DealDetail']:
        """解析购物车中 Deal 对应的产品组配置"""
        from ..types.deals import DealDetail
        params = {"deals": deals, "storeId": store_id}
        res = self.client.get_trpc("deals.getAllProductGroupsByDealsCart", params, referer="/order/cart")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return {deal_id: DealDetail(**detail) for deal_id, detail in data.items()}
        return {}

    def get_available_options_deals_map(self, store_id: int) -> Dict[str, 'AvailableOptionsMap']:
        """获取门店可用的优惠选项映射"""
        from ..types.deals import AvailableOptionsMap
        params = {"storeId": store_id}
        res = self.client.get_trpc("deals.getAvailableOptionsDealsMap", params, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return {deal_id: AvailableOptionsMap(**detail) for deal_id, detail in data.items()}
        return {}
