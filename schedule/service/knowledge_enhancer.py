import logging
import uuid
import time
from typing import List, Dict, Any, Optional
from datetime import datetime
import asyncio

try:
    from ..db.database import DatabaseManager
    from .llm_service import LLMService
except ImportError:
    from schedule.db.database import DatabaseManager
    from schedule.service.llm_service import LLMService

logger = logging.getLogger(__name__)

class KnowledgeEnhancer:
    """知识库增强器，负责品牌/产品数据的自动处理和知识库更新"""
    
    def __init__(self, environment: str = "test"):
        """
        初始化知识库增强器
        
        Args:
            environment: 环境类型，"test" 或 "prod"
        """
        self.environment = environment
        self.db_manager = DatabaseManager(environment)
        self.llm_service = LLMService()
        
        # 初始化数据库连接
        self.db_manager.init_doris_client()
        self.db_manager.init_qdrant_client()
        
        # 检查Qdrant集合是否存在
        self.db_manager.check_qdrant_collections()
    
    def process_unstandardized_data(self, batch_size: int = 50) -> Dict[str, Any]:
        """
        处理未归一化的数据
        
        Args:
            batch_size: 批处理大小
            
        Returns:
            处理结果统计
        """
        logger.info(f"开始处理未归一化数据，批次大小: {batch_size}")
        
        # 获取未归一化数据
        unstandardized_data = self.db_manager.get_unstandardized_data(batch_size)
        
        if not unstandardized_data:
            logger.info("没有未归一化的数据需要处理")
            return {
                "total_processed": 0,
                "successful": 0,
                "failed": 0,
                "enhanced": 0
            }
        
        processed_count = 0
        successful_count = 0
        failed_count = 0
        enhanced_count = 0
        
        for data in unstandardized_data:
            try:
                result = self._process_single_record(data)
                if result["success"]:
                    successful_count += 1
                    if result["enhanced"]:
                        enhanced_count += 1
                else:
                    failed_count += 1
                
                processed_count += 1
                
                # 添加延迟避免API限制
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"处理记录失败: q_id={data.get('q_id')}, {e}")
                failed_count += 1
                processed_count += 1
        
        logger.info(f"数据处理完成: 总计={processed_count}, 成功={successful_count}, 失败={failed_count}, 增强={enhanced_count}")
        
        return {
            "total_processed": processed_count,
            "successful": successful_count,
            "failed": failed_count,
            "enhanced": enhanced_count
        }
    
    def _process_single_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理单条记录
        
        Args:
            data: 数据记录
            
        Returns:
            处理结果
        """
        q_id = data.get('q_id')
        brand = data.get('brand', '')
        phone_model = data.get('phone_model', '')
        reason = data.get('reason', '')
        is_standard_brand = data.get('is_standard_brand', 0)
        is_standard_product = data.get('is_standard_product', 0)
        
        logger.info(f"处理记录: q_id={q_id}, brand={brand}, phone_model={phone_model}, is_standard_brand={is_standard_brand}, is_standard_product={is_standard_product}")
        
        try:
            # 检查品牌和产品的归一化状态
            brand_needs_enhancement = is_standard_brand == 0 and brand
            product_needs_enhancement = is_standard_product == 0 and phone_model
            
            if not brand_needs_enhancement and not product_needs_enhancement:
                logger.info(f"品牌和产品都已归一化，跳过处理: q_id={q_id}")
                return {
                    "success": True,
                    "enhanced": False,
                    "method": "already_standardized"
                }
            
            # 1. 标准化品牌和产品名称（仅对未归一化的进行）
            standardized_brand = ""
            standardized_product = ""
            
            if brand_needs_enhancement:
                standardized_brand = self.llm_service.standardize_brand_name(brand)
                logger.info(f"品牌标准化: {brand} -> {standardized_brand}")
            
            if product_needs_enhancement:
                standardized_product = self.llm_service.standardize_product_name(phone_model)
                logger.info(f"产品标准化: {phone_model} -> {standardized_product}")
            
            # 2. 检查是否已有相似向量
            brand_similar = False
            product_similar = False
            
            if standardized_brand:
                brand_vector = self.llm_service.get_text_embedding(standardized_brand)
                if brand_vector:
                    similar_brands = self.db_manager.search_similar_brands(brand_vector, limit=3)
                    if similar_brands and self._is_similar_enough(similar_brands[0], standardized_brand):
                        brand_similar = True
                        logger.info(f"找到相似品牌向量: {standardized_brand}")
            
            if standardized_product:
                product_vector = self.llm_service.get_text_embedding(standardized_product)
                if product_vector:
                    similar_products = self.db_manager.search_similar_products(product_vector, limit=3)
                    if similar_products and self._is_similar_enough(similar_products[0], standardized_product):
                        product_similar = True
                        logger.info(f"找到相似产品向量: {standardized_product}")
            
            # 3. 决定处理策略
            needs_llm_enhancement = False
            
            # 如果品牌或产品需要增强且没有找到相似向量，则需要大模型联网
            if (brand_needs_enhancement and not brand_similar) or (product_needs_enhancement and not product_similar):
                needs_llm_enhancement = True
                logger.info(f"需要大模型联网增强: brand_needs={brand_needs_enhancement}, product_needs={product_needs_enhancement}")
            
            # 4. 知识库增强（仅当需要时）
            enhanced_info = None
            if needs_llm_enhancement:
                enhanced_info = self._enhance_knowledge(standardized_brand, standardized_product, reason)
                if enhanced_info:
                    self._upload_enhanced_knowledge(enhanced_info, data)
            
            # 5. 更新归一化状态
            self._update_standardization_status(q_id, brand_needs_enhancement, product_needs_enhancement, brand_similar, product_similar)
            
            return {
                "success": True,
                "enhanced": bool(enhanced_info),
                "method": "enhancement" if needs_llm_enhancement else "vector_match",
                "brand_enhanced": brand_needs_enhancement and (brand_similar or enhanced_info),
                "product_enhanced": product_needs_enhancement and (product_similar or enhanced_info)
            }
            
        except Exception as e:
            logger.error(f"处理单条记录失败: q_id={q_id}, {e}")
            return {
                "success": False,
                "enhanced": False,
                "error": str(e)
            }
    
    def _enhance_knowledge(self, brand: str, product: str, reason: str) -> Optional[Dict[str, Any]]:
        """
        增强知识库
        
        Args:
            brand: 品牌名称
            product: 产品名称
            reason: 原始原因文本
            
        Returns:
            增强的知识信息
        """
        try:
            # 使用大模型增强品牌/产品知识
            enhanced_info = self.llm_service.enhance_brand_knowledge(brand, product)
            
            if not enhanced_info or not enhanced_info.get("enhanced_content"):
                logger.warning(f"知识增强失败: brand={brand}, product={product}")
                return None
            
            # 提取关键词
            keywords = self.llm_service.extract_keywords(enhanced_info["enhanced_content"])
            
            # 分析情感
            sentiment_result = self.llm_service.analyze_sentiment(reason)
            
            # 合并信息
            enhanced_info.update({
                "keywords": keywords,
                "sentiment": sentiment_result,
                "original_reason": reason,
                "vector_id": str(uuid.uuid4())
            })
            
            logger.info(f"知识增强成功: brand={brand}, product={product}")
            return enhanced_info
            
        except Exception as e:
            logger.error(f"知识增强失败: brand={brand}, product={product}, {e}")
            return None
    
    def _upload_enhanced_knowledge(self, enhanced_info: Dict[str, Any], original_data: Dict[str, Any]):
        """
        上传增强的知识到Qdrant（分别上传品牌和产品向量）
        
        Args:
            enhanced_info: 增强的知识信息
            original_data: 原始数据
        """
        try:
            brand = enhanced_info.get("brand", "")
            product = enhanced_info.get("product", "")
            
            # 上传品牌向量
            if brand:
                brand_vector = self.llm_service.get_text_embedding(brand)
                if brand_vector:
                    brand_payload = {
                        "standard_brand": brand,
                        "is_standard": 0
                    }
                    
                    self.db_manager.upload_brand_vectors(
                        vectors=[brand_vector],
                        payloads=[brand_payload],
                        ids=[enhanced_info.get('vector_id', str(uuid.uuid4()))]
                    )
                    logger.info(f"品牌向量上传成功: {brand}")
            
            # 上传产品向量
            if product:
                product_vector = self.llm_service.get_text_embedding(product)
                if product_vector:
                    product_payload = {
                        "is_standard": 0,
                        "brand": brand,
                        "standard_product": product
                    }
                    
                    self.db_manager.upload_product_vectors(
                        vectors=[product_vector],
                        payloads=[product_payload],
                        ids=[enhanced_info.get('vector_id', str(uuid.uuid4()))]
                    )
                    logger.info(f"产品向量上传成功: {product}")
            
            logger.info(f"增强知识上传完成: brand={brand}, product={product}")
            
        except Exception as e:
            logger.error(f"上传增强知识失败: {e}")
    
    def _is_similar_enough(self, similar_vector: Dict[str, Any], search_text: str, threshold: float = 0.8) -> bool:
        """
        判断向量是否足够相似
        
        Args:
            similar_vector: 相似向量
            search_text: 搜索文本
            threshold: 相似度阈值
            
        Returns:
            是否足够相似
        """
        try:
            score = similar_vector.get("score", 0)
            return score >= threshold
        except Exception as e:
            logger.error(f"相似度判断失败: {e}")
            return False
    
    def run_scheduled_enhancement(self, interval_hours: int = 6) -> Dict[str, Any]:
        """
        运行定时知识库增强任务
        
        Args:
            interval_hours: 执行间隔（小时）
            
        Returns:
            执行结果
        """
        logger.info(f"开始定时知识库增强任务，间隔: {interval_hours}小时")
        
        try:
            # 处理未归一化数据
            result = self.process_unstandardized_data(batch_size=100)
            
            # 记录执行结果
            execution_info = {
                "timestamp": datetime.now().isoformat(),
                "environment": self.environment,
                "interval_hours": interval_hours,
                "result": result
            }
            
            logger.info(f"定时任务执行完成: {execution_info}")
            return execution_info
            
        except Exception as e:
            logger.error(f"定时任务执行失败: {e}")
            return {
                "timestamp": datetime.now().isoformat(),
                "environment": self.environment,
                "error": str(e),
                "result": {
                    "total_processed": 0,
                    "successful": 0,
                    "failed": 0,
                    "enhanced": 0
                }
            }
    
    def _update_standardization_status(self, q_id: str, brand_needs_enhancement: bool, product_needs_enhancement: bool, brand_similar: bool, product_similar: bool):
        """
        更新归一化状态
        
        Args:
            q_id: 问题ID
            brand_needs_enhancement: 品牌是否需要增强
            product_needs_enhancement: 产品是否需要增强
            brand_similar: 品牌是否找到相似向量
            product_similar: 产品是否找到相似向量
        """
        try:
            # 确定需要更新的字段
            updates = []
            params = []
            
            if brand_needs_enhancement and brand_similar:
                updates.append("is_standard_brand = 1")
                logger.info(f"更新品牌归一化状态: q_id={q_id}, is_standard_brand=1")
            
            if product_needs_enhancement and product_similar:
                updates.append("is_standard_product = 1")
                logger.info(f"更新产品归一化状态: q_id={q_id}, is_standard_product=1")
            
            if updates:
                sql = f"""
                UPDATE geo_answer_label 
                SET {', '.join(updates)}, update_time = CURRENT_TIMESTAMP
                WHERE q_id = %s
                """
                self.db_manager.execute_update(sql, (q_id,))
                logger.info(f"归一化状态更新成功: q_id={q_id}")
            else:
                logger.info(f"无需更新归一化状态: q_id={q_id}")
                
        except Exception as e:
            logger.error(f"更新归一化状态失败: q_id={q_id}, {e}")
    
    def close(self):
        """关闭资源"""
        try:
            self.db_manager.close_connections()
            logger.info("知识库增强器资源已关闭")
        except Exception as e:
            logger.error(f"关闭资源失败: {e}")
