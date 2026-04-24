import requests
import json
import urllib.parse
import uuid
import os
from typing import Optional, Dict, Any
from .types import CartState, UserProfile
from .exceptions import NetworkError, APIError, AuthError, ValidationError
from .logger import logger
from .types.auth import LoginResponse

class PajohnsClient:
    BASE_URL = "https://www.papajohns.com"
    TRPC_URL = f"{BASE_URL}/api/trpc"

    # Common headers reflecting a modern Chrome browser to bypass simple bot checks
    COMMON_HEADERS = {
        "accept": "*/*",
        "accept-language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
        "adrum": "isAjax:true",
        "cache-control": "no-cache",
        "content-type": "application/json",
        "origin": "https://www.papajohns.com",
        "pragma": "no-cache",
        "priority": "u=1, i",
        "sec-ch-ua": '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"macOS"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36",
        "x-trpc-source": "nextjs-react",
    }

    def __init__(self, session_file: Optional[str] = None):
        from .resources.auth import AuthModule
        from .resources.cart import CartModule
        from .resources.store import StoreModule
        from .resources.tracking import TrackingModule
        from .resources.catalog import CatalogModule
        from .resources.payment import PaymentModule
        from .resources.deals import DealsModule
        from .resources.location import LocationModule
        from .resources.checkout import CheckoutModule
        from .skills.ordering_skill import OrderingSkill

        self.session_file = session_file
        self.session = requests.Session()
        self.session_data: Dict[str, Any] = {}
        self.customer_token: Optional[str] = None
        self.customer_id: Optional[int] = None
        self.cart_state: Optional['CartState'] = None
        self.cart_price: Optional['CartPrice'] = None

        # Resource Modules
        self.auth = AuthModule(self)
        self.cart = CartModule(self)
        self.store = StoreModule(self)
        self.tracking = TrackingModule(self)
        self.catalog = CatalogModule(self)
        self.payment = PaymentModule(self)
        self.deals = DealsModule(self)
        self.location = LocationModule(self)
        self.checkout = CheckoutModule(self)

        # Skills (High-level business logic encapsulation)
        self.ordering = OrderingSkill(self)

        self.load_session()

    def _get_headers(self, referer_path: str = "/") -> Dict[str, str]:
        headers = self.COMMON_HEADERS.copy()
        headers["referer"] = f"{self.BASE_URL}{referer_path}"
        headers["x-customer-session-id"] = self.x_customer_session_id
        return headers

    @property
    def x_customer_session_id(self) -> str:
        sid = self.session.cookies.get('pj-session-id')
        if not sid:
            sid = self.session_data.get('pj-session-id', str(uuid.uuid4()))
        return sid

    def post_trpc(self, endpoint: str, payload: Dict[str, Any], referer: str = "/"):
        url = f"{self.TRPC_URL}/{endpoint}"
        logger.debug(f"POST {endpoint} - Payload: {payload}")
        try:
            final_payload = payload if "json" in payload else {"json": payload}
            res = self.session.post(url, headers=self._get_headers(referer), json=final_payload, timeout=15)
            
            if res.status_code >= 400:
                self._log_detailed_error(res)
                res.raise_for_status()
            return res
        except requests.RequestException as e:
            error_msg = f"Network request failed: {e}"
            if hasattr(e, 'response') and e.response is not None:
                error_msg += f" | Body: {e.response.text}"
            logger.error(error_msg)
            raise NetworkError(error_msg) from e

    def _log_detailed_error(self, response: requests.Response):
        """Attempts to parse and log detailed Zod/API errors from tRPC responses."""
        try:
            data = response.json()
            err = data.get("error", {}).get("json", {})
            msg = err.get("message", "")
            
            # Often the message is a stringified JSON array from Zod
            if msg and msg.startswith("["):
                try:
                    zod_errors = json.loads(msg)
                    logger.error("❌ API Validation Error (Zod):")
                    for ze in zod_errors:
                        path = ".".join(map(str, ze.get("path", [])))
                        logger.error(f"  - [{path}]: {ze.get('message')} (Expected: {ze.get('expected')})")
                except:
                    logger.error(f"❌ API Error: {msg}")
            else:
                logger.error(f"❌ tRPC Error {response.status_code}: {response.text}")
        except:
            logger.error(f"❌ HTTP Error {response.status_code}: {response.text}")

    def get_trpc(self, endpoint: str, params: Dict[str, Any], referer: str = "/"):
        input_str = json.dumps({"json": params}, separators=(',', ':'))
        encoded_input = urllib.parse.quote(input_str)
        url = f"{self.TRPC_URL}/{endpoint}?input={encoded_input}"
        logger.debug(f"GET {endpoint} - Params: {params}")
        try:
            res = self.session.get(url, headers=self._get_headers(referer), timeout=15)
            logger.debug(f"GET {endpoint} - Res: {res.text[:1000]}")
            
            if res.status_code >= 400:
                self._log_detailed_error(res)
                res.raise_for_status()
            return res
        except requests.RequestException as e:
            error_msg = f"Network error on GET {endpoint}: {e}"
            if hasattr(e, 'response') and e.response is not None:
                error_msg += f" | Body: {e.response.text}"
            logger.error(error_msg)
            raise NetworkError(error_msg) from e

    def login(self, cookie_str: str) -> 'LoginResponse':
        """
        Takes over a browser session using a raw cookie string.
        Returns a LoginResponse populated with user data from the imported session.
        """

        success = self.import_session_from_str(cookie_str)
        if success:
            # Reconstruct LoginResponse from the imported session_data
            return LoginResponse(success=True, **self.session_data)
        else:
            from .exceptions import AuthError
            raise AuthError("Failed to import session from provided cookie string")

    def import_session_from_str(self, cookie_str: str):
        """
        Manually import a session from a raw browser cookie string.
        """
        import urllib.parse
        import json

        logger.info("Importing session from raw cookie string...")

        # 1. Parse cookie string into a dict
        cookie_dict = {}
        for item in cookie_str.split(";"):
            item = item.strip()
            if "=" in item:
                key, val = item.split("=", 1)
                cookie_dict[key] = val

        # 2. Update session cookies
        for name, value in cookie_dict.items():
            self.session.cookies.set(name, value, domain=".papajohns.com")

        # 3. Extract critical data from auth-store cookie if present
        if "auth-store" in cookie_dict:
            try:
                decoded = urllib.parse.unquote(cookie_dict["auth-store"])
                store_data = json.loads(decoded)
                state = store_data.get("state", {})
                if state:
                    self.session_data.update(state)
                    logger.info(f"Successfully extracted customerToken for: {state.get('email')}")
            except Exception as e:
                logger.warning(f"Failed to parse auth-store from cookies: {e}")

        # 4. Save and return
        self.save_session()
        return True

    def load_session(self):
        if not self.session_file or not os.path.exists(self.session_file):
            return

        from .types.cart import CartPrice  # Lazy import to avoid circular dependencies
        try:
            with open(self.session_file, "r") as f:
                self.session_data = json.load(f)
                cookies = self.session_data.get("cookies", {})
                for name, value in cookies.items():
                    self.session.cookies.set(name, value, domain=".papajohns.com")

                if "cart_state" in self.session_data:
                    self.cart_state = CartState(**self.session_data["cart_state"])
                    if "store_id" not in self.session_data:
                        self.session_data["store_id"] = self.cart_state.store_id
                if "cart_price" in self.session_data:
                    self.cart_price = CartPrice(**self.session_data["cart_price"])
                
                # Compatibility with legacy format
                if "storeId" in self.session_data and "store_id" not in self.session_data:
                    self.session_data["store_id"] = self.session_data["storeId"]

                # Extract Store ID from Cookie as a last resort
                if "store_id" not in self.session_data and "location" in cookies:
                    import re
                    match = re.search(r"storeId=(\d+)", cookies["location"])
                    if match:
                        self.session_data["store_id"] = int(match.group(1))
        except Exception as e:
            logger.error(f"Failed to load session file: {e}")

    def save_session(self):
        # Update session data in memory
        self.session_data["cookies"] = self.session.cookies.get_dict()
        if self.cart_state:
            self.session_data["cart_state"] = self.cart_state.model_dump(by_alias=True)
            self.session_data["shopcart_id"] = self.cart_state.shopcart_id
            self.session_data["store_id"] = self.cart_state.store_id
        if self.cart_price:
            self.session_data["cart_price"] = self.cart_price.model_dump(by_alias=True)

        # Ensure crucial IDs are extracted to the root level for easy debugging/loading
        if "customerToken" not in self.session_data and "auth-store" in self.session_data["cookies"]:
            try:
                auth = json.loads(urllib.parse.unquote(self.session_data["cookies"]["auth-store"]))
                state = auth.get("state", {})
                self.session_data["customerToken"] = state.get("customerToken")
                self.session_data["customerId"] = state.get("customerId")
            except:
                pass

        # Only write to disk if file persistence is enabled
        if self.session_file:
            with open(self.session_file, "w") as f:
                json.dump(self.session_data, f, indent=4)
