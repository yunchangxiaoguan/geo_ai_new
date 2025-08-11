import os
import numpy as np
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.grpc import PayloadSchemaType
from qdrant_client.http.models import ScalarQuantizationConfig, ScalarType, ScalarQuantization
from qdrant_client.models import Distance, VectorParams
import pymysql
from pymysql.cursors import DictCursor
import logging

logger = logging.getLogger(__name__)

class DatabaseManager:
    """数据库管理器，负责Doris和Qdrant数据库的连接和操作"""
    
    def __init__(self, environment: str = "test"):
        """
        初始化数据库管理器
        
        Args:
            environment: 环境类型，"test" 或 "prod"
        """
        self.environment = environment
        self.doris_client = None
        self.qdrant_client = None
        self.collection_name = "mf_data_collection-2025"
        
        # 根据环境设置配置
        if environment == "prod":
            self.qdrant_host = "http://192.168.67.191:6333"
            self.doris_host = "192.168.67.140"
            self.doris_port = 9030
            self.doris_user = "data_product"
            self.doris_password = "data_product@create"
            self.doris_database = "bfd_geo_data_v1"
        else:  # test
            self.qdrant_host = "http://192.168.67.131:6333"
            self.doris_host = "192.168.67.140"
            self.doris_port = 9030
            self.doris_user = "data_product"
            self.doris_password = "data_product@create"
            self.doris_database = "mf_data_product_test"
    
    def init_qdrant_client(self):
        """初始化Qdrant客户端"""
        try:
            self.qdrant_client = QdrantClient(url=self.qdrant_host)
            logger.info(f"Qdrant客户端初始化成功: {self.qdrant_host}")
        except Exception as e:
            logger.error(f"Qdrant客户端初始化失败: {e}")
            raise
    
    def init_doris_client(self):
        """初始化Doris客户端"""
        try:
            self.doris_client = pymysql.connect(
                host=self.doris_host,
                port=self.doris_port,
                user=self.doris_user,
                password=self.doris_password,
                database=self.doris_database,
                charset='utf8mb4',
                cursorclass=DictCursor
            )
            logger.info(f"Doris客户端初始化成功: {self.doris_host}:{self.doris_port}")
        except Exception as e:
            logger.error(f"Doris客户端初始化失败: {e}")
            raise
    
    def create_qdrant_collection(self):
        """创建Qdrant集合"""
        try:
            self.qdrant_client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=768, distance=Distance.COSINE, on_disk=True),
                shard_number=12,
                replication_factor=2,
                on_disk_payload=True,
                hnsw_config={
                    "on_disk": True,
                },
                quantization_config=ScalarQuantization(
                    scalar=ScalarQuantizationConfig(
                        type=ScalarType.INT8,
                        always_ram=True,
                    )
                )
            )
            logger.info(f"Qdrant集合创建成功: {self.collection_name}")
        except Exception as e:
            logger.warning(f"Qdrant集合可能已存在: {e}")
    
    def create_qdrant_payload_indexes(self):
        """创建Qdrant集合的payload索引"""
        try:
            # 创建各种字段的索引
            index_fields = [
                ("emotion", PayloadSchemaType.Float),
                ("url", PayloadSchemaType.Keyword),
                ("author", PayloadSchemaType.Keyword),
                ("titleSimHash", PayloadSchemaType.Keyword),
                ("source", PayloadSchemaType.Keyword),
                ("brand", PayloadSchemaType.Keyword),
                ("phone_model", PayloadSchemaType.Keyword)
            ]
            
            for field_name, field_schema in index_fields:
                try:
                    self.qdrant_client.create_payload_index(
                        collection_name=self.collection_name,
                        field_name=field_name,
                        field_schema=field_schema,
                    )
                    logger.info(f"Qdrant索引创建成功: {field_name}")
                except Exception as e:
                    logger.warning(f"Qdrant索引可能已存在: {field_name}, {e}")
        except Exception as e:
            logger.error(f"创建Qdrant索引失败: {e}")
    
    def get_unstandardized_data(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        从Doris获取未归一化的数据
        
        Args:
            limit: 获取数据条数限制
            
        Returns:
            未归一化的数据列表
        """
        try:
            with self.doris_client.cursor() as cursor:
                sql = """
                SELECT q_id, phone_model, answer_id, brand, layer, reason, 
                       create_time, update_time, model_platform, 
                       tag_1, tag_2, tag_3, tag_4, tag_5, tag_6, 
                       sentiment, is_standard
                FROM geo_answer_label 
                WHERE is_standard = 0 
                ORDER BY create_time DESC 
                LIMIT %s
                """
                cursor.execute(sql, (limit,))
                results = cursor.fetchall()
                logger.info(f"获取未归一化数据 {len(results)} 条")
                return results
        except Exception as e:
            logger.error(f"获取未归一化数据失败: {e}")
            return []
    
    def update_standardization_status(self, q_id: str, is_standard: int = 1):
        """
        更新数据归一化状态
        
        Args:
            q_id: 问题ID
            is_standard: 归一化状态，1表示已归一，0表示未归一
        """
        try:
            with self.doris_client.cursor() as cursor:
                sql = """
                UPDATE geo_answer_label 
                SET is_standard = %s, update_time = CURRENT_TIMESTAMP 
                WHERE q_id = %s
                """
                cursor.execute(sql, (is_standard, q_id))
                self.doris_client.commit()
                logger.info(f"更新归一化状态成功: q_id={q_id}, is_standard={is_standard}")
        except Exception as e:
            logger.error(f"更新归一化状态失败: q_id={q_id}, {e}")
            self.doris_client.rollback()
    
    def search_similar_vectors(self, query_vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        """
        在Qdrant中搜索相似向量
        
        Args:
            query_vector: 查询向量
            limit: 返回结果数量限制
            
        Returns:
            相似向量列表
        """
        try:
            hits = self.qdrant_client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=limit
            )
            return [hit.dict() for hit in hits]
        except Exception as e:
            logger.error(f"向量搜索失败: {e}")
            return []
    
    def upload_vectors(self, vectors: List[List[float]], payloads: List[Dict[str, Any]], ids: List[str]):
        """
        上传向量到Qdrant
        
        Args:
            vectors: 向量列表
            payloads: 载荷数据列表
            ids: 向量ID列表
        """
        try:
            self.qdrant_client.upload_collection(
                collection_name=self.collection_name,
                vectors=vectors,
                parallel=1,
                wait=True,
                batch_size=100,
                payload=payloads,
                ids=ids
            )
            logger.info(f"向量上传成功: {len(vectors)} 条")
        except Exception as e:
            logger.error(f"向量上传失败: {e}")
    
    def close_connections(self):
        """关闭数据库连接"""
        try:
            if self.doris_client:
                self.doris_client.close()
                logger.info("Doris连接已关闭")
            if self.qdrant_client:
                # Qdrant客户端不需要显式关闭
                logger.info("Qdrant连接已关闭")
        except Exception as e:
            logger.error(f"关闭数据库连接失败: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        self.init_doris_client()
        self.init_qdrant_client()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close_connections()
