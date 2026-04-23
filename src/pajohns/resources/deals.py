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
        """获取门店当前所有优惠"""
        from ..types import DealOffer # 运行时仍需导入
        params = {"storeId": store_id, "isDesktop": True}
        res = self.client.get_trpc("deals.getByStore", params, referer="/order/specials")
        if res.status_code == 200:
            deals_raw = res.json().get("result", {}).get("data", {}).get("json", {}).get("deals", [])
            return [DealOffer(**d) for d in deals_raw]
        return []

    def get_deal(self, deal_id: int) -> Optional[DealConfig]:
        """获取优惠套餐的详细配置信息 (GET)"""
        from ..types.deals import DealConfig # 运行时仍需导入
        params = {"dealId": deal_id, "storeId": self.client.session_data.get("store_id")}
        res = self.client.get_trpc("deals.getDeal", params, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return DealConfig(**data)
        return None

    def get_deal_by_id(self, deal_id: int, store_id: int = None) -> Optional[DealConfig]:
        """初始化/获取优惠套餐配置信息 (POST)"""
        from ..types.deals import DealConfig
        if not store_id:
            store_id = self.client.session_data.get("store_id")
            
        payload = {"storeId": store_id, "dealId": deal_id}
        # 注意：这是一个 POST 请求，用于激活或备案正在选配的 Deal
        res = self.client.post_trpc("deals.getDealById", payload, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return DealConfig(**data)
        return None

    def get_product_groups_by_cart(self, store_id: int, deals: List[Dict[str, Any]]) -> Dict[str, DealDetail]:
        """解析购物车中 Deal 对应的产品组配置"""
        from ..types.deals import DealDetail # 运行时仍需导入
        # API 要求即使是新 Deal，也要有 products: [] 字段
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
        """获取门店可用的优惠选项映射"""
        from ..types.deals import AvailableOptionsMap # 运行时仍需导入
        params = {"storeId": store_id}
        res = self.client.get_trpc("deals.getAvailableOptionsDealsMap", params, referer="/order/specials")
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            if not isinstance(data, dict):
                return {}
            return {str(k): AvailableOptionsMap(**v) for k, v in data.items()}
        return {}

    def get_deal_context(self, deal_id: int) -> Optional['DealContext']:
        """【超级接口】一键获取点餐所需的所有背景数据上下文"""
        from ..types.deals import DealContext
        
        # 1. 激活并获取套餐基本配置
        config = self.get_deal_by_id(deal_id)
        if not config:
            return None
            
        # 2. 并行/顺序抓取其他配套数据 (复刻 UI 行为)
        store_id = self.client.session_data.get("store_id")
        
        # 2.1 配料
        all_topping_ids = []
        for pg in config.product_groups:
            if pg.available_topping_ids:
                all_topping_ids.extend(pg.available_topping_ids)
        toppings = self.client.catalog.get_toppings(store_id, list(set(all_topping_ids)))
        
        # 2.2 底酱
        sauces = self.client.catalog.get_sauces(store_id)
        
        # 2.3 制作指令
        instruction_groups = self.client.catalog.get_instruction_groups()
        
        # 2.4 可选映射 (饼底/尺寸)
        options_map = self.get_available_options_deals_map(store_id)
        relevant_options = options_map.get(str(deal_id))
        
        # 2.5 付费底盘与进阶选配 (Epic Stuffed Crust 等)
        premium_crust_data = self.client.catalog.get_crusts(store_id)
        premium_crusts = premium_crust_data.crust_types if premium_crust_data else {}
        crust_flavors = premium_crust_data.crust_flavors if premium_crust_data else {}
        
        # 2.6 营养信息 (取第一个产品组的作为参考)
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
