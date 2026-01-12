import os
import requests
from langchain_core.tools import tool
from dotenv import load_dotenv

load_dotenv()

SAP_URL = os.getenv("SAP_BASE_URL")
AUTH = (os.getenv("SAP_USER"), os.getenv("SAP_PASSWORD"))

@tool
def get_material_stock(material_id: str) -> dict:
    """
    SAP malzeme stok bilgisi döner
    """

    endpoint = (
        f"{SAP_URL}/StockInfo"
        f"?$filter=MaterialID eq '{material_id}'"
        f"&$format=json"
    )

    try:
        response = requests.get(
            endpoint,
            auth=AUTH,
            verify=False,
            timeout=10
        )

        if response.status_code != 200:
            return {"Hata": True, "Mesaj": f"SAP HTTP {response.status_code}"}

        data = response.json()
        results = data.get("d", {}).get("results", [])

        if not results:
            return {
                "Bulundu_Mu": False,
                "Mesaj": f"{material_id} bulunamadı"
            }

        item = results[0]

        return {
            "Bulundu_Mu": True,
            "Malzeme_Kodu": item.get("MaterialID"),
            "Aciklama": item.get("MaterialDesc"),
            "Stok_Miktari": item.get("StockQuantity"),
            "Birim": item.get("Unit"),
            "Kritik_Seviye_Mi": item.get("IsCritical")
        }

    except Exception as e:
        return {"Hata": True, "Mesaj": str(e)}
