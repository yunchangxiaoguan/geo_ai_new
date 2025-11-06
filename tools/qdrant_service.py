import datetime
import hashlib
from typing import List, Optional
from qdrant_client import AsyncQdrantClient
from qdrant_client.http.models import VectorParams, Distance, PointStruct

class AsyncDailyVectorStore:
    def __init__(self, host: str, port: int, collection_name: str, vector_size: int):
        self.client = AsyncQdrantClient(host=host, port=port)
        self.base_collection_name = collection_name
        self.vector_size = vector_size
        self.current_date = datetime.date.today()
        self._initialized = False

    @property
    def collection_name(self) -> str:
        """带日期后缀的集合名称"""
        today_str = self.current_date.strftime("%Y%m%d")
        return f"{self.base_collection_name}_{today_str}"

    async def _ensure_collection(self):
        """确保集合存在，如果不存在则创建"""
        collections = await self.client.get_collections()
        existing_names = [c.name for c in collections.collections]
        if self.collection_name not in existing_names:
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                    on_disk=True
                ),
                shard_number=2,
                replication_factor=2,
            )
        self._initialized = True

    async def _reset_if_new_day(self):
        """每天一个新的集合"""
        today = datetime.date.today()
        if not self._initialized:
            await self._ensure_collection()
        elif today != self.current_date:
            self.current_date = today
            await self._ensure_collection()

    @staticmethod
    def brand_to_id(brand: str) -> int:
        """根据 brand 生成稳定唯一的 point_id"""
        h = hashlib.md5(brand.encode("utf-8")).hexdigest()
        return int(h, 16) % (2**63)

    async def save_vector(self, key: str, vector: List[float], extra_payload: Optional[dict] = None):
        """保存向量，同 brand 覆盖，不同 brand 新增"""
        await self._reset_if_new_day()

        payload = {"key": key}
        if extra_payload:
            payload.update(extra_payload)

        point_id = self.brand_to_id(key)

        await self.client.upsert(
            collection_name=self.collection_name,
            points=[PointStruct(id=point_id, vector=vector, payload=payload)]
        )