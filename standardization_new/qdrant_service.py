from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, Filter, FieldCondition, MatchValue
from typing import List, Dict

class QdrantHandler:
    def __init__(self, host: str, port: int = 6333):
        self.client = QdrantClient(host=host, port=port)

    # ---------------- 新建集合 ----------------
    def create_collection(self, collection_name: str, vector_size: int = 768, distance: Distance = Distance.COSINE):
        """
        创建Qdrant集合
        :param collection_name: 集合名
        :param vector_size: 向量维度
        :param distance: 相似度计算方式
        """
        if self.client.collection_exists(collection_name):
            print(f"Collection '{collection_name}' 已存在，如果要重建请先删除集合")
        else:
            self.client.create_collection(collection_name, vector_size, distance)
            print(f"Collection '{collection_name}' 已创建/重建")

    # ---------------- 插入向量 ----------------
    def upsert_vectors(self, collection_name: str, vectors: List[Dict]):
        """
        批量插入或更新向量
        :param collection_name: 集合名
        :param vectors: 向量列表，每个元素 {'id': int, 'vector': List[float], 'payload': dict}
        """
        self.client.upsert(
            collection_name=collection_name,
            points=vectors
        )
        print(f"向量已插入/更新到集合 '{collection_name}'")

    # ---------------- 删除向量 ----------------
    def delete_vectors(self, collection_name: str, ids: List[int]):
        """
        批量删除向量
        """
        self.client.delete(
            collection_name=collection_name,
            points_selector={"ids": ids}
        )
        print(f"向量 {ids} 已从集合 '{collection_name}' 删除")

    # ---------------- 更新向量 ----------------
    def update_vector_payload(self, collection_name: str, vector_id: int, payload: Dict):
        """
        更新单个向量的 payload
        """
        self.client.set_payload(
            collection_name=collection_name,
            payload=payload,
            points_selector={"ids": [vector_id]}
        )
        print(f"向量 {vector_id} payload 已更新")

    # ---------------- 查询向量 ----------------
    def search_vectors(self, collection_name: str, query_vector: List[float], top_k: int = 5, filter_payload: Dict = None):
        """
        向量检索
        :param collection_name: 集合名
        :param query_vector: 查询向量
        :param top_k: 返回前 top_k 个
        :param filter_payload: 可选 payload 过滤条件，例如 {"brand": "Apple"}
        :return: 检索结果列表
        """
        filter_obj = None
        if filter_payload:
            conditions = [FieldCondition(key=k, match=MatchValue(value=v)) for k, v in filter_payload.items()]
            filter_obj = Filter(must=conditions)

        result = self.client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=top_k,
            filter=filter_obj
        )
        return result


# ---------------- 使用示例 ----------------
if __name__ == "__main__":
    qdrant = QdrantHandler(host="localhost", port=6333)

    # 1. 新建集合
    qdrant.create_collection("products", vector_size=512)

    # 2. 插入向量
    vectors_to_insert = [
        {"id": 1, "vector": [0.1]*512, "payload": {"brand": "Apple", "model": "iPhone 14"}},
        {"id": 2, "vector": [0.2]*512, "payload": {"brand": "Samsung", "model": "Galaxy S23"}}
    ]
    qdrant.upsert_vectors("products", vectors_to_insert)

    # 3. 更新向量 payload
    qdrant.update_vector_payload("products", vector_id=1, payload={"price": 6999})

    # 4. 查询向量
    query = [0.1]*512
    search_result = qdrant.search_vectors("products", query_vector=query, top_k=2, filter_payload={"brand": "Apple"})
    print(search_result)

    # 5. 删除向量
    qdrant.delete_vectors("products", ids=[2])