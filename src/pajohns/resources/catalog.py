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
            store_id = self.client.session_data.get("store_id")
            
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
            return ToppingsByCategoryResponse(**data)
        return None

    def get_crusts(self, store_id: int = None) -> Optional['CrustsResponse']:
        """获取门店所有可用的饼底类型和风味（包含差价信息）"""
        from ..types.catalog import CrustsResponse
        if not store_id:
            store_id = self.client.session_data.get("store_id")
            
        res = self.client.get_trpc("productModification.getCrusts", {"storeId": store_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return CrustsResponse(**data)
        return None

    def get_sauces(self, store_id: int = None) -> List['SauceItem']:
        """获取门店所有可用的底酱"""
        from ..types.catalog import SauceItem
        if not store_id:
            store_id = self.client.session_data.get("store_id")
            
        res = self.client.get_trpc("sauces.getByStore", {"storeId": store_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", [])
            return [SauceItem(**item) for item in data]
        return []

    def get_instruction_groups(self) -> List[List[Any]]:
        """获取制作要求选项（烘焙、切割等）
        返回格式: [[1, "SAUCE_PORTION"], [2, "CHEESE"], ...]
        """
        # 这个请求有一个特殊的 meta 字段，我们使用 raw post 来模拟
        payload = {"json": None, "meta": {"values": ["undefined"]}}
        res = self.client.get_trpc("instructionGroups.getAll", payload)
        if res.status_code == 200:
            return res.json().get("result", {}).get("data", {}).get("json", [])
        return []

    def get_nutritional_info(self, product_group_id: str) -> Optional['NutritionalInfoResponse']:
        """获取营养表信息"""
        from ..types.catalog import NutritionalInfoResponse
        res = self.client.get_trpc("productBuilder.getNutritionalInfo", {"productGroupId": product_group_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            if data:
                return NutritionalInfoResponse(**data)
        return None
