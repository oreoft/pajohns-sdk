from typing import List, Optional, TYPE_CHECKING

from ..types import UserProfile, OrderHistoryItem

if TYPE_CHECKING:
    from ..client import PajohnsClient

class AuthModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_profile(self) -> Optional[UserProfile]:
        """Fetch the profile of the currently logged-in user."""
        customer_id = self.client.session_data.get("customerId")
        if not customer_id: return None
        
        res = self.client.get_trpc("customer.getCustomerSimple", {"customerId": customer_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            self.client.user = UserProfile(**data)
            return self.client.user
        return None

    def get_history(self, store_id: Optional[int] = None) -> List[OrderHistoryItem]:
        """Fetch the order history of the user."""
        customer_id = self.client.session_data.get("customerId")
        if not customer_id: return []
        
        # If store_id not specified, try to fetch from session or cart_state
        if not store_id:
            store_id = self.client.session_data.get("storeId")
        if not store_id and self.client.cart_state:
            store_id = self.client.cart_state.store_id

        res = self.client.get_trpc("customer.getPastOrdersByStore", {"storeId": store_id, "customerId": customer_id})
        if res.status_code == 200:
            orders_data = res.json().get("result", {}).get("data", {}).get("json", [])
            return [OrderHistoryItem(**item) for item in orders_data]
        return []
