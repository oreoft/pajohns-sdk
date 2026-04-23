from typing import Optional, List, TYPE_CHECKING

from ..types import StoreDetails

if TYPE_CHECKING:
    from ..client import PajohnsClient

from ..logger import logger

class StoreModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def search(self, zip_code: str, search_type: str = "carryout") -> List[StoreDetails]:
        """按邮编搜索门店"""
        from ..types.store import StoreSearchData
        payload = {
            "postalCode": zip_code,
            "searchType": search_type
        }
        res = self.client.post_trpc("stores.searchStores", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {}).get("data", {})
            search_data = StoreSearchData(**data)
            return search_data.carryout_stores
        return []

    def get_delivery_stores(self, 
                            street: str, 
                            city: str, 
                            postal_code: str, 
                            state: str = None, 
                            latitude: float = None, 
                            longitude: float = None,
                            location_type: str = "HOME") -> Optional['DeliverySearchResponse']:
        """根据精确地址获取配送门店"""
        from ..types import DeliverySearchResponse
        payload = {
            "locationType": location_type,
            "searchType": "DELIVERY",
            "street": street,
            "postalCode": postal_code,
            "country": "USA",
            "city": city,
            "state": state,
            "latitude": latitude,
            "longitude": longitude
        }
        # 移除 None 值以避免 400 错误
        payload = {k: v for k, v in payload.items() if v is not None}
        
        res = self.client.post_trpc("stores.getDeliveryStores", payload)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {}).get("data", {})
            return DeliverySearchResponse(**data)
        return None

    def get_details(self, store_id: int) -> Optional[StoreDetails]:
        """获取门店详细配置 (通过搜索逻辑兜底)"""
        # 如果 getStoreById 依然返回 null，我们直接用 search 里的数据，因为那个更稳
        res = self.client.get_trpc("stores.getStoreById", {"storeId": store_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            if data:
                # 关键：动态提取区域 ID (优先取根目录，兜底取 location 内部)
                tid = data.get("territoryId") or data.get("storeLocation", {}).get("territoryId")
                if tid:
                    self.client.session_data["delivery_territory_id"] = tid
                    logger.debug(f"📍 动态捕获区域 ID: {tid}")
                return StoreDetails(**data)
        
        # 兜底方案：如果 ID 查询失败，尝试通过邮编搜索来找到该门店
        zip_code = self.client.session_data.get("postalCode", "60616")
        search_result = self.search(zip_code)
        if search_result:
            all_stores = search_result.carryout_stores + search_result.delivery_stores
            for s in all_stores:
                if int(s.store_id) == int(store_id):
                    return s
        return None

    def get_timeslots(self, store_id: int, fulfillment_type: str = 'CARRYOUT') -> List['Timeslot']:
        """获取预约时间段"""
        from ..types.store import Timeslot
        params = {
            "storeId": store_id,
            "fulfillmentType": fulfillment_type,
            "paymentMethod": "cash"
        }
        res = self.client.get_trpc("stores.getPlanAheadTimeslots", params)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", [])
            return [Timeslot(**item) for item in data]
        return []
