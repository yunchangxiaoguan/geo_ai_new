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
        
        # 确保Qdrant集合和索引存在
        self.db_manager.create_qdrant_collection()
        self.db_manager.create_qdrant_payload_indexes()
    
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
        
        logger.info(f"处理记录: q_id={q_id}, brand={brand}, phone_model={phone_model}")
        
        try:
            # 1. 标准化品牌和产品名称
            standardized_brand = self.llm_service.standardize_brand_name(brand) if brand else ""
            standardized_product = self.llm_service.standardize_product_name(phone_model) if phone_model else ""
            
            # 2. 检查是否已有相似向量
            search_text = f"{standardized_brand} {standardized_product}".strip()
            if search_text:
                query_vector = self.llm_service.get_text_embedding(search_text)
                if query_vector:
                    similar_vectors = self.db_manager.search_similar_vectors(query_vector, limit=3)
                    
                    # 如果找到相似向量，直接更新状态
                    if similar_vectors and self._is_similar_enough(similar_vectors[0], search_text):
                        logger.info(f"找到相似向量，直接更新状态: q_id={q_id}")
                        self.db_manager.update_standardization_status(q_id, 1)
                        return {
                            "success": True,
                            "enhanced": False,
                            "method": "vector_match"
                        }
            
            # 3. 知识库增强
            enhanced_info = self._enhance_knowledge(standardized_brand, standardized_product, reason)
            
            # 4. 创建向量并上传到Qdrant
            if enhanced_info:
                self._upload_enhanced_knowledge(enhanced_info, data)
            
            # 5. 更新归一化状态
            self.db_manager.update_standardization_status(q_id, 1)
            
            return {
                "success": True,
                "enhanced": bool(enhanced_info),
                "method": "enhancement"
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
        上传增强的知识到Qdrant
        
        Args:
            enhanced_info: 增强的知识信息
            original_data: 原始数据
        """
        try:
            # 生成向量
            content_for_embedding = f"{enhanced_info['enhanced_content']} {' '.join(enhanced_info.get('keywords', []))}"
            vector = self.llm_service.get_text_embedding(content_for_embedding)
            
            if not vector:
                logger.error("生成向量失败")
                return
            
            # 准备payload
            payload = {
                "brand": enhanced_info.get("brand", ""),
                "phone_model": enhanced_info.get("product", ""),
                "enhanced_content": enhanced_info.get("enhanced_content", ""),
                "keywords": enhanced_info.get("keywords", []),
                "sentiment": enhanced_info.get("sentiment", {}).get("sentiment", "neutral"),
                "sentiment_confidence": enhanced_info.get("sentiment", {}).get("confidence", 0.0),
                "source": "knowledge_enhancement",
                "original_q_id": original_data.get("q_id", ""),
                "original_reason": enhanced_info.get("original_reason", ""),
                "create_time": datetime.now().isoformat(),
                "url": "",  # 可以后续添加相关URL
                "author": "system",
                "titleSimHash": enhanced_info.get("vector_id", ""),
                "emotion": enhanced_info.get("sentiment", {}).get("confidence", 0.0)
            }
            
            # 上传到Qdrant
            self.db_manager.upload_vectors(
                vectors=[vector],
                payloads=[payload],
                ids=[enhanced_info.get("vector_id", str(uuid.uuid4()))]
            )
            
            logger.info(f"增强知识上传成功: vector_id={enhanced_info.get('vector_id')}")
            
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
    
    def close(self):
        """关闭资源"""
        try:
            self.db_manager.close_connections()
            logger.info("知识库增强器资源已关闭")
        except Exception as e:
            logger.error(f"关闭资源失败: {e}")
