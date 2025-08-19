from cgi import print_environ
import asyncio
import httpx
import json
# import numpy as np
# from qdrant_client import QdrantClient
# from qdrant_client.grpc import PayloadSchemaType
# from qdrant_client.http.models import ScalarQuantizationConfig, ScalarType, ScalarQuantization
# from qdrant_client.models import Distance, VectorParams

url = "http://10.0.32.225:10010/standardize"

async def name_stand_from_ol(brand, production):
    headers = {"Content-Type": "application/json"}
    payload = {
        "brand": brand,
        "product": production
    }
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            response = await client.post(url, headers=headers, json=payload)
            data = response.json()
            result = {
                "final_brand": data["final_brand"],
                "final_product": data["final_product"],
                "is_standard_brand": "1" if data["confidence_brand"] > 0
                                            and data["final_brand"] != brand else "0",
                "is_standard_product": "1" if data["confidence_product"] > 0
                                              and data["confidence_product"] != production else "0",
                "confidence_brand": data["confidence_brand"],
                "confidence_product": data["confidence_product"]
            }
            return result
        except (httpx.HTTPError, json.JSONDecodeError):
            result = {
                "final_brand": brand,
                "final_product": production,
                "is_standard_brand": "0",
                "is_standard_product": "0"
            }
            return result


if __name__ == "__main__":
    print(asyncio.run(name_stand_from_ol("北京大麦微针植发医院", "植发")))