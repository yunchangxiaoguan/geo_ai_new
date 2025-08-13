import os
import numpy as np
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.grpc import PayloadSchemaType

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
        
        # 根据环境设置向量集合名称
        if environment == "prod":
            self.brand_collection_name = "brand_prod_aliases"
            self.product_collection_name = "brand_products_prod"
        else:  # test
            self.brand_collection_name = "brand_test_aliases"
            self.product_collection_name = "brand_products_test"
        
        # 根据环境设置配置
        if environment == "prod":
            self.qdrant_host = "http://192.168.67.191:6333"
            self.doris_host = "192.168.67.140"
            self.doris_port = 9030
            self.doris_user = "bfd_geo_normal"
            self.doris_password = "bfd_geo@data"
            self.doris_database = "bfd_geo_data_v1"
        else:  # test
            self.qdrant_host = "http://192.168.67.131:6333"
            self.doris_host = "192.168.67.140"
            self.doris_port = 9030
            self.doris_user = "bfd_geo_normal"
            self.doris_password = "bfd_geo@data"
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
    
    def check_qdrant_collections(self):
        """检查Qdrant集合是否存在"""
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            
            if self.brand_collection_name not in collection_names:
                logger.warning(f"品牌向量集合不存在: {self.brand_collection_name}")
            
            if self.product_collection_name not in collection_names:
                logger.warning(f"产品向量集合不存在: {self.product_collection_name}")
            
            logger.info(f"Qdrant集合检查完成，品牌集合: {self.brand_collection_name in collection_names}, 产品集合: {self.product_collection_name in collection_names}")
            
        except Exception as e:
            logger.error(f"检查Qdrant集合失败: {e}")
    
    def create_qdrant_payload_indexes(self):
        """创建Qdrant集合的payload索引"""
        try:
            # 品牌集合的索引字段
            brand_index_fields = [
                ("standard_brand", PayloadSchemaType.Keyword),
                ("is_standard", PayloadSchemaType.Integer)
            ]
            
            # 产品集合的索引字段
            product_index_fields = [
                ("is_standard", PayloadSchemaType.Integer),
                ("brand", PayloadSchemaType.Keyword),
                ("standard_product", PayloadSchemaType.Keyword)
            ]
            
            # 为品牌集合创建索引
            for field_name, field_schema in brand_index_fields:
                try:
                    self.qdrant_client.create_payload_index(
                        collection_name=self.brand_collection_name,
                        field_name=field_name,
                        field_schema=field_schema,
                    )
                    logger.info(f"品牌集合索引创建成功: {field_name}")
                except Exception as e:
                    logger.warning(f"品牌集合索引可能已存在: {field_name}, {e}")
            
            # 为产品集合创建索引
            for field_name, field_schema in product_index_fields:
                try:
                    self.qdrant_client.create_payload_index(
                        collection_name=self.product_collection_name,
                        field_name=field_name,
                        field_schema=field_schema,
                    )
                    logger.info(f"产品集合索引创建成功: {field_name}")
                except Exception as e:
                    logger.warning(f"产品集合索引可能已存在: {field_name}, {e}")
                    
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
                       sentiment, is_standard_brand, is_standard_product
                FROM geo_answer_label_test_standard 
                WHERE (is_standard_brand = 0 OR is_standard_product = 0) and is_scan = 0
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
    
    def execute_update(self, sql: str, params: tuple):
        """
        执行更新操作
        
        Args:
            sql: SQL语句
            params: 参数
        """
        try:
            with self.doris_client.cursor() as cursor:
                cursor.execute(sql, params)
                self.doris_client.commit()
                logger.info(f"更新操作执行成功: {sql[:50]}...")
        except Exception as e:
            logger.error(f"更新操作执行失败: {e}")
            self.doris_client.rollback()
            raise
    
    def update_standardization_status(self, q_id: str, brand: str, phone_model: str, answer_id: str, is_standard: int = 1):
        """
        更新数据归一化状态
        
        Args:
            q_id: 问题ID
            brand: 品牌名称
            phone_model: 产品名称
            answer_id: 回答ID
            is_standard: 归一化状态，1表示已归一，0表示未归一
        """
        try:
            with self.doris_client.cursor() as cursor:
                sql = """
                UPDATE geo_answer_label_test_standard 
                SET is_standard = %s, update_time = CURRENT_TIMESTAMP 
                WHERE q_id = %s AND brand = %s AND phone_model = %s AND answer_id = %s
                """
                cursor.execute(sql, (is_standard, q_id, brand, phone_model, answer_id))
                self.doris_client.commit()
                logger.info(f"更新归一化状态成功: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={answer_id}, is_standard={is_standard}")
        except Exception as e:
            logger.error(f"更新归一化状态失败: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={answer_id}, {e}")
            self.doris_client.rollback()
    
    def update_scan_status(self, q_id: str, brand: str, phone_model: str, answer_id: str, is_scan: int = 1):
        """
        更新数据扫描状态
        
        Args:
            q_id: 问题ID
            brand: 品牌名称
            phone_model: 产品名称
            answer_id: 回答ID
            is_scan: 扫描状态，1表示已扫描，0表示未扫描
        """
        try:
            with self.doris_client.cursor() as cursor:
                sql = """
                UPDATE geo_answer_label_test_standard 
                SET is_scan = %s, update_time = CURRENT_TIMESTAMP 
                WHERE q_id = %s AND brand = %s AND phone_model = %s AND answer_id = %s
                """
                cursor.execute(sql, (is_scan, q_id, brand, phone_model, answer_id))
                self.doris_client.commit()
                logger.info(f"更新扫描状态成功: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={answer_id}, is_scan={is_scan}")
        except Exception as e:
            logger.error(f"更新扫描状态失败: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={answer_id}, {e}")
            self.doris_client.rollback()
    
    def search_similar_brands(self, query_vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        """
        在品牌向量集合中搜索相似向量
        
        Args:
            query_vector: 查询向量
            limit: 返回结果数量限制
            
        Returns:
            相似向量列表
        """
        try:
            hits = self.qdrant_client.search(
                collection_name=self.brand_collection_name,
                query_vector=query_vector,
                score_threshold=0.8,
                limit=limit
            )
            return [hit.dict() for hit in hits]
        except Exception as e:
            logger.error(f"品牌向量搜索失败: {e}")
            return []
    
    def search_similar_products(self, query_vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        """
        在产品向量集合中搜索相似向量
        
        Args:
            query_vector: 查询向量
            limit: 返回结果数量限制
            
        Returns:
            相似向量列表
        """
        try:
            hits = self.qdrant_client.search(
                collection_name=self.product_collection_name,
                query_vector=query_vector,
                score_threshold=0.8,
                limit=limit
            )
            return [hit.dict() for hit in hits]
        except Exception as e:
            logger.error(f"产品向量搜索失败: {e}")
            return []
    
    def upload_brand_vectors(self, vectors: List[List[float]], payloads: List[Dict[str, Any]], ids: List[str]):
        """
        上传品牌向量到品牌集合
        
        Args:
            vectors: 向量列表
            payloads: 载荷数据列表
            ids: 向量ID列表
        """
        try:
            self.qdrant_client.upload_collection(
                collection_name=self.brand_collection_name,
                vectors=vectors,
                parallel=1,
                wait=True,
                batch_size=100,
                payload=payloads,
                ids=ids
            )
            logger.info(f"品牌向量上传成功: {len(vectors)} 条")
        except Exception as e:
            logger.error(f"品牌向量上传失败: {e}")
    
    def upload_product_vectors(self, vectors: List[List[float]], payloads: List[Dict[str, Any]], ids: List[str]):
        """
        上传产品向量到产品集合
        
        Args:
            vectors: 向量列表
            payloads: 载荷数据列表
            ids: 向量ID列表
        """
        try:
            self.qdrant_client.upload_collection(
                collection_name=self.product_collection_name,
                vectors=vectors,
                parallel=1,
                wait=True,
                batch_size=100,
                payload=payloads,
                ids=ids
            )
            logger.info(f"产品向量上传成功: {len(vectors)} 条")
        except Exception as e:
            logger.error(f"产品向量上传失败: {e}")
    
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
