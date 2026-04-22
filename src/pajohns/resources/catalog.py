from typing import List, Optional, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient
    from ..types.catalog import ProductDetails, ToppingsByCategoryResponse, CrustsResponse

class CatalogModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_by_skus(self, skus: List[str], store_id: int = None) -> List['ProductDetails']:
        """批量获取产品详情"""
        from ..types import ProductDetails
        if not store_id:
            store_id = self.client.session_data.get("store_id", 4106)
            
        res = self.client.get_trpc("product.getBySkus", {"storeId": store_id, "skus": skus})
        products = []
        if res.status_code == 200:
            products_raw = res.json().get("result", {}).get("data", {}).get("json", {}).get("products", [])
            for item in products_raw:
                if isinstance(item, list) and len(item) == 2:
                    products.append(ProductDetails(**item[1]))
        return products

    def get_product(self, sku: str, store_id: int = None) -> Optional['ProductDetails']:
        """获取单个产品详情"""
        products = self.get_by_skus([sku], store_id)
        return products[0] if products else None

    def get_toppings(self, store_id: int, available_ids: List[int]) -> Optional['ToppingsByCategoryResponse']:
        """获取门店可用配料列表"""
        from ..types import ToppingsByCategoryResponse
        res = self.client.get_trpc("toppings.getToppingsByCategory", {"storeId": store_id, "availableToppingIds": available_ids})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            # Ensure we return a model instance
            return ToppingsByCategoryResponse(**data)
        return None

    def get_crusts(self, store_id: int = None) -> Optional['CrustsResponse']:
        """获取门店所有可用的饼底类型和风味（包含差价信息）"""
        from ..types.catalog import CrustsResponse
        if not store_id:
            store_id = self.client.session_data.get("store_id", 4106)
            
        res = self.client.get_trpc("productModification.getCrusts", {"storeId": store_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return CrustsResponse(**data)
        return None
