from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from qdrant_client.http.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
from config.config import PRODUCT_QDRANT_CONFIG as QDRANT_CONFIG


Vector = Union[List[float], Tuple[float, ...]]
PointId = Union[int, str]


@dataclass
class SearchResult:
    id: PointId
    score: float
    payload: Optional[Dict[str, Any]] = None
    vector: Optional[Vector] = None


class QdrantStore:
    """
    Qdrant 封装：
    - Collection 管理：创建、删除、是否存在、重建
    - 数据写入：单条 / 批量 upsert
    - 数据读取：检索、按 ID 读取、分页遍历
    - 数据更新：payload 设置/追加/清空、创建 payload 索引
    - 数据删除：按 ID / 按条件 删除
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        cfg = config or QDRANT_CONFIG
        self.client = QdrantClient(
            url=cfg.get("url"),
            api_key=cfg.get("api_key"),
            prefer_grpc=cfg.get("prefer_grpc", False),
            timeout=cfg.get("timeout", 30),
        )

    # ---------- Collection 管理 ----------
    def has_collection(self, name: str) -> bool:
        try:
            _ = self.client.get_collection(name)
            return True
        except Exception:
            return False

    def create_collection(
        self,
        name: str,
        vector_size: int,
        distance: Union[str, Distance] = Distance.COSINE,
        on_disk: bool = False,
        shards: Optional[int] = None,
        replication_factor: Optional[int] = None,
        write_consistency_factor: Optional[int] = None,
        hnsw_m: Optional[int] = None,
        hnsw_ef_construct: Optional[int] = None,
        quantization: Optional[qmodels.QuantizationConfig] = None,
    ) -> None:
        """
        创建向量集合（如已存在将抛错；如需覆盖请用 recreate_collection）
        """
        if isinstance(distance, str):
            distance = getattr(Distance, distance.upper())

        hnsw_config = None
        if hnsw_m or hnsw_ef_construct:
            hnsw_config = qmodels.HnswConfigDiff(
                m=hnsw_m,
                ef_construct=hnsw_ef_construct
            )

        optimizer_config = None  # 使用默认

        self.client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=distance, on_disk=on_disk),
            hnsw_config=hnsw_config,
            optimizers_config=optimizer_config,
            quantization_config=quantization,
            replication_factor=replication_factor,
            write_consistency_factor=write_consistency_factor,
            shard_number=shards
        )

    def recreate_collection(self, *args, **kwargs) -> None:
        """
        删除后重建（危险操作）
        """
        name = args[0] if args else kwargs.get("name")
        if not name:
            raise ValueError("recreate_collection 需要 name")
        if self.has_collection(name):
            self.client.delete_collection(name)
        self.create_collection(*args, **kwargs)

    def delete_collection(self, name: str) -> None:
        self.client.delete_collection(name)

    # ---------- 写入 / 更新 ----------
    def upsert_point(
        self,
        collection: str,
        point_id: PointId,
        vector: Vector,
        payload: Optional[Dict[str, Any]] = None
    ) -> None:
        self.client.upsert(
            collection_name=collection,
            points=[PointStruct(id=point_id, vector=vector, payload=payload or {})],
            wait=True
        )

    def upsert_points(
        self,
        collection: str,
        ids: Sequence[PointId],
        vectors: Sequence[Vector],
        payloads: Optional[Sequence[Optional[Dict[str, Any]]]] = None
    ) -> None:
        if payloads is None:
            payloads = [{} for _ in ids]
        points = [
            PointStruct(id=i, vector=v, payload=(p or {}))
            for i, v, p in zip(ids, vectors, payloads)
        ]
        self.client.upsert(collection_name=collection, points=points, wait=True)

    def set_payload(
        self,
        collection: str,
        payload: Dict[str, Any],
        ids: Optional[Sequence[PointId]] = None,
        flt: Optional[Filter] = None
    ) -> None:
        self.client.set_payload(
            collection_name=collection,
            payload=payload,
            points=ids,
            filter=flt
        )

    def overwrite_payload(
        self,
        collection: str,
        payloads: Dict[str, Any],
        ids: Sequence[PointId]
    ) -> None:
        """
        等价 set_payload（覆盖同名字段），命名更显式
        """
        self.set_payload(collection, payloads, ids=ids)

    def clear_payload(self, collection: str, ids: Sequence[PointId]) -> None:
        self.client.clear_payload(collection_name=collection, points=ids)

    def create_payload_index(
        self,
        collection: str,
        field: str,
        schema: Optional[qmodels.PayloadSchemaType] = None,
        field_type: Optional[qmodels.PayloadSchemaType] = None,
    ) -> None:
        """
        创建 payload 索引，加速过滤检索。
        `schema` 或 `field_type` 二选一传入即可（qdrant-client 兼容两种参数名）。
        """
        self.client.create_payload_index(
            collection_name=collection,
            field_name=field,
            field_schema=schema,
            field_type=field_type,
            wait=True
        )

    # ---------- 查询 / 检索 ----------
    def retrieve(
        self,
        collection: str,
        ids: Sequence[PointId],
        with_payload: bool = True,
        with_vector: bool = False
    ) -> List[Dict[str, Any]]:
        res = self.client.retrieve(
            collection_name=collection,
            ids=list(ids),
            with_payload=with_payload,
            with_vectors=with_vector
        )
        return [r.dict() for r in res]

    def search(
        self,
        collection: str,
        vector: Vector,
        limit: int = 10,
        flt: Optional[Filter] = None,
        with_payload: bool = True,
        with_vector: bool = False,
        score_threshold: Optional[float] = None
    ) -> List[SearchResult]:
        hits = self.client.search(
            collection_name=collection,
            query_vector=vector,
            limit=limit,
            filter=flt,
            with_payload=with_payload,
            with_vectors=with_vector,
            score_threshold=score_threshold
        )
        return [
            SearchResult(
                id=h.id, score=h.score,
                payload=(h.payload if with_payload else None),
                vector=(h.vector if with_vector else None)
            ) for h in hits
        ]

    def scroll(
        self,
        collection: str,
        flt: Optional[Filter] = None,
        limit: int = 100,
        with_payload: bool = True,
        with_vector: bool = False,
        offset: Optional[PointId] = None
    ) -> Tuple[List[Dict[str, Any]], Optional[PointId]]:
        points, next_offset = self.client.scroll(
            collection_name=collection,
            limit=limit,
            filter=flt,
            offset=offset,
            with_payload=with_payload,
            with_vectors=with_vector
        )
        return [p.dict() for p in points], next_offset

    # ---------- 删除 ----------
    def delete_points(self, collection: str, ids: Sequence[PointId]) -> None:
        self.client.delete(collection_name=collection, points=ids, wait=True)

    def delete_by_filter(self, collection: str, flt: Filter) -> None:
        self.client.delete(collection_name=collection, filter=flt, wait=True)

    # ---------- 过滤器辅助 ----------
    @staticmethod
    def match_filter(equals: Optional[Dict[str, Any]] = None) -> Filter:
        """
        构造简单 equals 过滤器：{key: value} -> must MatchValue
        """
        equals = equals or {}
        conds = [
            FieldCondition(key=k, match=MatchValue(value=v))
            for k, v in equals.items()
        ]
        return Filter(must=conds)