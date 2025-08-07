from cgi import print_environ
import asyncio
import httpx
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.grpc import PayloadSchemaType
from qdrant_client.http.models import ScalarQuantizationConfig, ScalarType, ScalarQuantization
from qdrant_client.models import Distance, VectorParams

url = "http://10.0.32.225:10010/standardize"

async def name_stand_from_ol(brand, production):
    headers = {"Content-Type": "application/json"}
    payload = {
        "brand": brand,
        "product": production
    }
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(url, headers=headers, json=payload)
        return response.json()


if __name__ == "__main__":
    result = asyncio.run(name_stand_from_ol("samsung", "s24 ultra"))
    print(result)