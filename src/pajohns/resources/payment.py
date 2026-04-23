import uuid
from typing import Optional, TYPE_CHECKING

import requests

if TYPE_CHECKING:
    from ..client import PajohnsClient

class PaymentModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def setup_paypal_agreement(self, auth_fingerprint: str) -> Optional[str]:
        """Request a PayPal billing agreement link from Braintree."""
        url = "https://api.braintreegateway.com/merchants/m5nfzd4kd67sdkp2/client_api/v1/paypal_hermes/setup_billing_agreement"
        
        headers = {
            "accept": "*/*",
            "content-type": "application/json",
            "origin": "https://www.papajohns.com",
            "referer": "https://www.papajohns.com/",
            "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"
        }

        payload = {
            "returnUrl": "https://www.paypal.com/checkoutnow/error",
            "cancelUrl": "https://www.paypal.com/checkoutnow/error",
            "offerPaypalCredit": False,
            "experienceProfile": {
                "brandName": "PAPA JOHN'S INTERNATIONAL",
                "noShipping": "true",
                "addressOverride": False
            },
            "braintreeLibraryVersion": "braintree/web/3.133.0",
            "_meta": {
                "merchantAppId": "www.papajohns.com",
                "platform": "web",
                "sdkVersion": "3.133.0",
                "source": "client",
                "integration": "custom",
                "integrationType": "custom",
                "sessionId": str(uuid.uuid4())
            },
            "authorizationFingerprint": auth_fingerprint
        }

        response = requests.post(url, headers=headers, json=payload)
        if response.status_code in [200, 201]:
            return response.json().get("agreementSetup", {}).get("approvalUrl")
        return None
