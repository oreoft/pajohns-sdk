from __future__ import annotations
import json
import base64
from typing import Optional, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient

class CheckoutModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_braintree_token(self) -> Optional[str]:
        """获取 Braintree 客户端 Token"""
        url = "https://www.papajohns.com/api/v6/orders/btclient/token"
        headers = {
            "accept": "application/json, text/plain, */*",
            "referer": "https://www.papajohns.com/order/checkout",
            "pj-client-app": "WEB"
        }
        # 继承 session 中的 cookies 和 pj-authorization
        res = self.client.session.get(url, headers=headers)
        if res.status_code == 200:
            return res.json().get("data", {}).get("clientToken")
        return None

    def extract_fingerprint(self, client_token: str) -> Optional[str]:
        """从 Base64 编码的 clientToken 中提取 authorizationFingerprint"""
        try:
            decoded = base64.b64decode(client_token).decode("utf-8")
            data = json.loads(decoded)
            return data.get("authorizationFingerprint")
        except Exception:
            return None

    def get_paypal_link(self) -> Optional[str]:
        """一键生成 PayPal 支付跳转链接"""
        # 1. 获取 BT Token
        client_token = self.get_braintree_token()
        if not client_token:
            return None
            
        # 2. 提取指纹
        fingerprint = self.extract_fingerprint(client_token)
        if not fingerprint:
            return None
            
        # 3. 通过 Payment 模块申请 PayPal 链接
        return self.client.payment.setup_paypal_agreement(fingerprint)
