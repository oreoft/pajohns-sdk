from typing import List, Optional, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PajohnsClient
    from ..types.catalog import ProductDetails, ToppingsByCategoryResponse, CrustsResponse

class CatalogModule:
    def __init__(self, client: 'PajohnsClient'):
        self.client = client

    def get_by_skus(self, skus: List[str], store_id: int = None) -> List['ProductDetails']:
        """Fetch multiple product details."""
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
        """Fetch details for a single product."""
        products = self.get_by_skus([sku], store_id)
        return products[0] if products else None

    def get_toppings(self, store_id: int, available_ids: List[int]) -> Optional['ToppingsByCategoryResponse']:
        """Fetch available toppings list for a store."""
        from ..types import ToppingsByCategoryResponse
        res = self.client.get_trpc("toppings.getToppingsByCategory", {"storeId": store_id, "availableToppingIds": available_ids})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return ToppingsByCategoryResponse(**data)
        return None

    def get_crusts(self, store_id: int = None) -> Optional['CrustsResponse']:
        """Fetch all available crust types and flavors for a store (includes price difference)."""
        from ..types.catalog import CrustsResponse
        if not store_id:
            store_id = self.client.session_data.get("store_id")
            
        res = self.client.get_trpc("productModification.getCrusts", {"storeId": store_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            return CrustsResponse(**data)
        return None

    def get_sauces(self, store_id: int = None) -> List['SauceItem']:
        """Fetch all available sauces for a store."""
        from ..types.catalog import SauceItem
        if not store_id:
            store_id = self.client.session_data.get("store_id")
            
        res = self.client.get_trpc("sauces.getByStore", {"storeId": store_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", [])
            return [SauceItem(**item) for item in data]
        return []

    def get_instruction_groups(self) -> List[List[Any]]:
        """Fetch instruction groups (bake, cut, etc.).
        Return format: [[1, "SAUCE_PORTION"], [2, "CHEESE"], ...]
        """
        # This request has a special meta field; using raw post to simulate.
        payload = {"json": None, "meta": {"values": ["undefined"]}}
        res = self.client.get_trpc("instructionGroups.getAll", payload)
        if res.status_code == 200:
            return res.json().get("result", {}).get("data", {}).get("json", [])
        return []

    def get_nutritional_info(self, product_group_id: str) -> Optional['NutritionalInfoResponse']:
        """Fetch nutritional table info."""
        from ..types.catalog import NutritionalInfoResponse
        res = self.client.get_trpc("productBuilder.getNutritionalInfo", {"productGroupId": product_group_id})
        if res.status_code == 200:
            data = res.json().get("result", {}).get("data", {}).get("json", {})
            if data:
                return NutritionalInfoResponse(**data)
        return None
