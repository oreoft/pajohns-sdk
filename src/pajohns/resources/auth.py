from typing import List, Optional, Dict, Any, TYPE_CHECKING
from ..models import UserProfile, OrderHistoryItem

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

    def get_history(self, store_id: int = 4106) -> List[OrderHistoryItem]:
        """获取用户的历史订单"""
        customer_id = self.client.session_data.get("customerId")
        if not customer_id: return []
        
        res = self.client.get_trpc("customer.getPastOrdersByStore", {"storeId": store_id, "customerId": customer_id})
        if res.status_code == 200:
            orders_data = res.json().get("result", {}).get("data", {}).get("json", [])
            # 特殊处理：历史订单中的金额和 ID 提取
            history = []
            for item in orders_data:
                # 兼容性处理，如果 cartState 存在则提取总价
                total = item.get("cartState", {}).get("grandTotal", 0)
                item["grandTotal"] = total
                history.append(OrderHistoryItem(**item))
            return history
        return []
