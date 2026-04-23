from typing import List

from ..types import AddressPrediction


class LocationModule:
    def __init__(self, client):
        self.client = client

    def get_predictions(self, address: str, country: str = "USA", latitude: float = None, longitude: float = None) -> List[AddressPrediction]:
        """
        Get address suggestions based on keyword.
        """
        payload = {
            "address": address,
            "country": country,
            "enableApproximateLocationForAutoSuggest": False
        }
        if latitude is not None:
            payload["latitude"] = latitude
        if longitude is not None:
            payload["longitude"] = longitude
        
        res = self.client.post_trpc("autoSuggest.getPredictions", payload)
        if res.status_code == 200:
            response = res.json()
            if response and "result" in response:
                try:
                    data = response["result"]["data"]["json"]["data"]
                    return [AddressPrediction(**s) for s in data.get("suggestions", [])]
                except (KeyError, TypeError):
                    pass
        return []
