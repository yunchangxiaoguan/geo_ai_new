from cgi import print_environ
import asyncio
import httpx

url = "http://10.0.32.225:10010/standardize"

async def name_stand_from_ol(brand, production):
    headers = {"Content-Type": "application/json"}
    payload = {
        "brand": brand,
        "product": production
    }
    async with httpx.AsyncClient(timeout=300) as client:
        response = await client.post(url, headers=headers, json=payload)
        return response.json()




if __name__ == "__main__":
    result = asyncio.run(name_stand_from_ol("华为", "P50"))
    print(result)