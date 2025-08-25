from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams, PayloadSchemaType
from qdrant_client.http.exceptions import UnexpectedResponse

class QdrantService:
    def __init__(self, host: str, port: int, logger):
        self.client = QdrantClient(url=f"{host}:{port}", check_compatibility=False)
        self.logger = logger

    def setup_collections(self, brand_collection: str, product_collection: str):
        vector_size = 768
        collections = [
            (brand_collection, "品牌别名集合", {"standard_brand": PayloadSchemaType.KEYWORD, "is_standard": PayloadSchemaType.INTEGER}),
            (product_collection, "品牌产品集合", {"brand": PayloadSchemaType.KEYWORD, "standard_product": PayloadSchemaType.KEYWORD, "is_standard": PayloadSchemaType.INTEGER})
        ]
        for name, desc, schema in collections:
            try:
                try:
                    self.client.get_collection(name)
                    self.logger.info(f"{desc} 已存在: {name}")
                    continue
                except UnexpectedResponse:
                    self.logger.info(f"{desc} 不存在，创建中: {name}")
                self.client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
                )
                for field, field_type in schema.items():
                    self.client.create_payload_index(
                        collection_name=name,
                        field_name=field,
                        field_schema=field_type
                    )
                self.logger.info(f"{desc} 创建成功: {name}")
            except Exception as e:
                self.logger.error(f"设置 {desc} 失败: {e}")
                raise

    def batch_upsert(self, collection: str, points: list, batch_size: int):
        for i in range(0, len(points), batch_size):
            self.client.upsert(collection_name=collection, points=points[i:i+batch_size])

    def search(self, collection: str, vector: list, limit: int, score_threshold: float):
        return self.client.search(collection_name=collection, query_vector=vector, limit=limit, score_threshold=score_threshold)