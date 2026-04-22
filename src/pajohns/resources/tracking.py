from typing import Optional, Dict, Any, TYPE_CHECKING
from ..models import OrderTracking

if TYPE_CHECKING:
    from ..client import PajohnsClient

class TrackingModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_status(self, order_id: str, subscription_id: str) -> Optional[OrderTracking]:
        """获取订单实时状态"""
        params = {"orderId": order_id, "subscriptionId": subscription_id}
        res = self.client.get_trpc("tracking.getPapaTrackOrderStatus", params)
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return OrderTracking(**data)
        return None

    def get_details(self, order_id: str, subscription_id: str):
        """获取订单详细信息（包含支付、项目等）"""
        params = {"orderId": order_id, "subscriptionId": subscription_id}
        res = self.client.get_trpc("tracking.getPapaTrackOrderDetails", params)
        return res.json() if res.status_code == 200 else None
