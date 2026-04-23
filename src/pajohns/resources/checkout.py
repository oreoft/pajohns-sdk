from __future__ import annotations

import base64
import json
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient

class CheckoutModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_braintree_token(self) -> Optional[str]:
        """Fetch the Braintree client token."""
        url = "https://www.papajohns.com/api/v6/orders/btclient/token"
        headers = {
            "accept": "application/json, text/plain, */*",
            "referer": "https://www.papajohns.com/order/checkout",
            "pj-client-app": "WEB"
        }
        # Inherit cookies and pj-authorization from session
        res = self.client.session.get(url, headers=headers)
        if res.status_code == 200:
            return res.json().get("data", {}).get("clientToken")
        return None

    def extract_fingerprint(self, client_token: str) -> Optional[str]:
        """Extract authorizationFingerprint from the Base64-encoded clientToken."""
        try:
            decoded = base64.b64decode(client_token).decode("utf-8")
            data = json.loads(decoded)
            return data.get("authorizationFingerprint")
        except Exception:
            return None

    def get_paypal_link(self) -> Optional[str]:
        """Generate a PayPal payment redirect link in one step."""
        # 1. Fetch BT Token
        client_token = self.get_braintree_token()
        if not client_token:
            return None
            
        # 2. Extract Fingerprint
        fingerprint = self.extract_fingerprint(client_token)
        if not fingerprint:
            return None
            
        # 3. Request PayPal link via Payment module
        return self.client.payment.setup_paypal_agreement(fingerprint)
