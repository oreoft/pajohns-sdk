from typing import List, Optional, Dict, Any, TYPE_CHECKING
from ..types import UserProfile, OrderHistoryItem

if TYPE_CHECKING:
    from ..client import PajohnsClient

class AuthModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_profile(self) -> Optional[UserProfile]:
        """获取当前登录用户的资料"""
        customer_id = self.client.session_data.get("customerId")
        if not customer_id: return None
        
        res = self.client.get_trpc("customer.getCustomerSimple", {"customerId": customer_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            self.client.user = UserProfile(**data)
            return self.client.user
        return None

    def get_history(self, store_id: Optional[int] = None) -> List[OrderHistoryItem]:
        """获取用户的历史订单"""
        customer_id = self.client.session_data.get("customerId")
        if not customer_id: return []
        
        # 如果未指定 store_id，尝试从 session 或 cart_state 获取
        if not store_id:
            store_id = self.client.session_data.get("storeId")
        if not store_id and self.client.cart_state:
            store_id = self.client.cart_state.store_id
        
        # 默认回退到 4106 (可能需要更好的回退策略)
        store_id = store_id or 4106
        
        res = self.client.get_trpc("customer.getPastOrdersByStore", {"storeId": store_id, "customerId": customer_id})
        if res.status_code == 200:
            orders_data = res.json().get("result", {}).get("data", {}).get("json", [])
            return [OrderHistoryItem(**item) for item in orders_data]
        return []
