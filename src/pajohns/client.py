import requests
import json
import urllib.parse
import uuid
import os
from typing import Optional, Dict, Any
from .types import CartState, UserProfile
from .exceptions import NetworkError, APIError, AuthError, ValidationError
from .logger import logger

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

        self.session_file = session_file
        self.session = requests.Session()
        self.session_data: Dict[str, Any] = {}
        self.customer_token: Optional[str] = None
        self.customer_id: Optional[int] = None
        self.cart_state: Optional['CartState'] = None
        self.cart_price: Optional['CartPrice'] = None  # Stores the latest checkout financial breakdown

        # Resource Modules
        self.auth = AuthModule(self)
        self.cart = CartModule(self)
        self.store = StoreModule(self)
        self.tracking = TrackingModule(self)
        self.catalog = CatalogModule(self)
        self.payment = PaymentModule(self)
        self.deals = DealsModule(self)
        self.location = LocationModule(self)
        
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
            res = self.session.post(url, headers=self._get_headers(referer), json={"json": payload}, timeout=15)
            res.raise_for_status()
            return res
        except requests.RequestException as e:
            logger.error(f"Network error on POST {endpoint}: {e}")
            raise NetworkError(f"Network request failed: {e}") from e

    def get_trpc(self, endpoint: str, params: Dict[str, Any], referer: str = "/"):
        input_str = json.dumps({"json": params}, separators=(',', ':'))
        encoded_input = urllib.parse.quote(input_str)
        url = f"{self.TRPC_URL}/{endpoint}?input={encoded_input}"
        logger.debug(f"GET {endpoint} - Params: {params}")
        try:
            res = self.session.get(url, headers=self._get_headers(referer), timeout=15)
            res.raise_for_status()
            return res
        except requests.RequestException as e:
            logger.error(f"Network error on GET {endpoint}: {e}")
            raise NetworkError(f"Network request failed: {e}") from e

    def login(self, request: 'LoginRequest'):
        """
        使用无头浏览器执行登录，这是绕过 Akamai 安全策略的唯一稳定方案。
        """
        from .types.auth import LoginResponse
        logger.info(f"Using browser to login: {request.email}")
        
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            logger.error("Playwright not installed. Run: pip install playwright && playwright install chromium")
            raise AuthError("Browser auth dependency missing: playwright")

        with sync_playwright() as p:
            # 1. 启动浏览器
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=self.COMMON_HEADERS["user-agent"],
                viewport={'width': 1920, 'height': 1080}
            )
            page = context.new_page()
            
            try:
                # 2. 访问首页并触发登录
                logger.debug("Navigating to home page...")
                page.goto(self.BASE_URL, wait_until="domcontentloaded", timeout=45000)
                
                # 尝试关闭可能出现的遮罩
                try:
                    page.click('button:has-text("Accept"), button:has-text("OK")', timeout=5000)
                except: pass

                # 点击顶部的 LOG IN 按钮 (基于之前探测到的精准选择器)
                logger.debug("Opening login modal...")
                page.click('div.bg-papaGreen-base.cursor-pointer', timeout=15000)
                
                # 3. 填充表单
                logger.debug(f"Filling credentials for {request.email}")
                page.wait_for_selector('input[name="email"]', timeout=15000)
                page.fill('input[name="email"]', request.email)
                page.fill('input[name="password"]', request.password)
                
                # 4. 提交
                page.click('button.bg-papaGreen-base:has-text("Log In")', timeout=10000)
                
                # 5. 等待登录成功特征 (URL 改变或 LocalStorage 写入)
                page.wait_for_timeout(5000)
                
                # 6. 同步数据：Cookies
                cookies = context.cookies()
                for cookie in cookies:
                    self.session.cookies.set(cookie['name'], cookie['value'], domain=cookie['domain'])
                
                # 7. 同步数据：LocalStorage (auth-store)
                auth_store_raw = page.evaluate("() => localStorage.getItem('auth-store')")
                data = {}
                if auth_store_raw:
                    data = json.loads(auth_store_raw).get("state", {})
                    self.session_data.update(data)
                
                self.save_session()
                browser.close()
                
                # 返回响应对象
                return LoginResponse(success=True, **data)
                
            except Exception as e:
                logger.error(f"Browser login failed: {e}")
                browser.close()
                raise AuthError(f"Browser authentication failed: {e}") from e

    def load_session(self):
        if not self.session_file or not os.path.exists(self.session_file):
            return
            
        from .types.cart import CartPrice # Lazy import to avoid circular dependencies
        try:
            with open(self.session_file, "r") as f:
                self.session_data = json.load(f)
                cookies = self.session_data.get("cookies", {})
                for name, value in cookies.items():
                    self.session.cookies.set(name, value, domain=".papajohns.com")
                
                if "cart_state" in self.session_data:
                    self.cart_state = CartState(**self.session_data["cart_state"])
                if "cart_price" in self.session_data:
                    self.cart_price = CartPrice(**self.session_data["cart_price"])
        except Exception as e:
            logger.error(f"Failed to load session file: {e}")
        
    def save_session(self):
        # Update session data in memory
        self.session_data["cookies"] = self.session.cookies.get_dict()
        if self.cart_state:
            self.session_data["cart_state"] = self.cart_state.model_dump(by_alias=True)
            self.session_data["shopcartId"] = self.cart_state.shopcart_id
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
