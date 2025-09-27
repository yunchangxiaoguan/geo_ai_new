import datetime
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
from qdrant_client import AsyncQdrantClient

class DailyVectorStore:
    def __init__(self, host: str, port: int, collection_name: str, vector_size: int):
        self.client = QdrantClient(host=host, port=port)
        self.collection_name = collection_name
        self.vector_size = vector_size
        self.current_date = datetime.date.today()

        # 初始化 collection
        self._create_collection()

    def _create_collection(self):
        self.client.recreate_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(size=self.vector_size, distance=Distance.COSINE),
        )

    def _reset_if_new_day(self):
        today = datetime.date.today()
        if today != self.current_date:
            self.current_date = today
            self._create_collection()

    def save_vector(self, key: str, vector: list[float], extra_payload: dict | None = None):
        """保存向量，key 用于去重，extra_payload 可以附带额外字段"""
        self._reset_if_new_day()

        payload = {"key": key}
        if extra_payload:
            payload.update(extra_payload)

        point_id = abs(hash(key)) % (2**63)

        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            ],
        )

    def query(self, vector: list[float], top_k: int = 5):
        """相似度检索"""
        return self.client.search(
            collection_name=self.collection_name,
            query_vector=vector,
            limit=top_k,
        )


class AsyncDailyVectorStore:
    def __init__(self, host: str, port: int, collection_name: str, vector_size: int):
        self.client = AsyncQdrantClient(host=host, port=port)
        self.collection_name = collection_name
        self.vector_size = vector_size
        self.current_date = datetime.date.today()
        self._initialized = False

    async def _create_collection(self):
        await self.client.recreate_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(size=self.vector_size, distance=Distance.COSINE),
        )
        self._initialized = True

    async def _reset_if_new_day(self):
        today = datetime.date.today()
        if not self._initialized:
            await self._create_collection()
        elif today != self.current_date:
            self.current_date = today
            await self._create_collection()

    async def save_vector(self, key: str, vector: list[float], extra_payload: dict | None = None):
        """保存向量，key 用于去重，extra_payload 可以附带额外字段"""
        await self._reset_if_new_day()

        payload = {"key": key}
        if extra_payload:
            payload.update(extra_payload)

        point_id = abs(hash(key)) % (2**63)

        await self.client.upsert(
            collection_name=self.collection_name,
            points=[
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            ],
        )

    async def query(self, vector: list[float], top_k: int = 5):
        """相似度检索"""
        await self._reset_if_new_day()
        return await self.client.search(
            collection_name=self.collection_name,
            query_vector=vector,
            limit=top_k,
        )


# 使用示例
if __name__ == "__main__":
    # 存品牌向量
    brand_store = DailyVectorStore(
        host="localhost",
        port=6333,
        collection_name="brand_vectors",
        vector_size=768,
    )

    # 存产品向量
    product_store = DailyVectorStore(
        host="localhost",
        port=6333,
        collection_name="product_vectors",
        vector_size=512,
    )

    # 示例写入
    brand_store.save_vector("苹果", [0.1] * 768)
    product_store.save_vector("iPhone 16", [0.2] * 512, extra_payload={"brand": "苹果"})
