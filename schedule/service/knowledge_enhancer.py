import logging
import uuid
import time
from typing import List, Dict, Any, Optional
from datetime import datetime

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
        self.llm_service = LLMService(environment=environment)
        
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
                # 即使跳过处理，也要更新扫描状态，避免重复查询
                try:
                    self.db_manager.update_scan_status(q_id, brand, phone_model, data.get('answer_id'), is_scan=1)
                    logger.info(f"更新扫描状态成功: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={data.get('answer_id')}")
                except Exception as e:
                    logger.error(f"更新扫描状态失败: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={data.get('answer_id')}, {e}")
                
                return {
                    "success": True,
                    "enhanced": False,
                    "method": "already_standardized"
                }
            
            # 分别处理品牌和产品的向量知识库增强逻辑
            standardized_brand = ""
            standardized_product = ""
            brand_similar = False
            product_similar = False
            needs_brand_llm_enhancement = False
            needs_product_llm_enhancement = False
            inferred_brand = ""
            
            # 1. 品牌向量知识库增强逻辑
            if brand_needs_enhancement:
                if not brand or brand.strip() == "":
                    logger.info(f"品牌为空，跳过品牌处理: q_id={q_id}")
                    brand_needs_enhancement = False
                else:
                    # 品牌不为空，先检查是否有相似向量
                    brand_vector = self.llm_service.get_text_embedding(brand)
                    if brand_vector:
                        similar_brands = self.db_manager.search_similar_brands(brand_vector, limit=1)
                        if similar_brands and self._is_similar_enough(similar_brands[0], brand):
                            brand_similar = True
                            # 找到相似向量，使用向量库中的标准化品牌名称
                            standardized_brand = similar_brands[0].get("payload", {}).get("standard_brand", brand)
                            logger.info(f"找到相似品牌向量，直接归一: {brand} -> {standardized_brand}")
                            # 品牌向量库不更新，只更新表
                        else:
                            logger.info(f"未找到相似品牌向量，需要大模型联网归一: {brand}")
                            needs_brand_llm_enhancement = True
                            # 未找到相似向量，进行标准化
                            standardized_brand = self.llm_service.standardize_brand_name(brand)
                            logger.info(f"品牌标准化: {brand} -> {standardized_brand}")
                    else:
                        logger.warning(f"品牌向量生成失败: {brand}")
                        needs_brand_llm_enhancement = True
                        # 向量生成失败，进行标准化
                        standardized_brand = self.llm_service.standardize_brand_name(brand)
                        logger.info(f"品牌标准化: {brand} -> {standardized_brand}")
            
            # 2. 产品向量知识库增强逻辑
            if product_needs_enhancement:
                if not phone_model or phone_model.strip() == "":
                    logger.info(f"产品为空，跳过产品处理: q_id={q_id}")
                    product_needs_enhancement = False
                else:
                    # 产品不为空，先检查是否有相似向量
                    product_vector = self.llm_service.get_text_embedding(phone_model)
                    if product_vector:
                        similar_products = self.db_manager.search_similar_products(product_vector, limit=1)
                        if similar_products and self._is_similar_enough(similar_products[0], phone_model):
                            product_similar = True
                            # 找到相似向量，使用向量库中的标准化产品名称
                            standardized_product = similar_products[0].get("payload", {}).get("standard_product", phone_model)
                            logger.info(f"找到相似产品向量，直接归一: {phone_model} -> {standardized_product}")
                            
                            # 从产品向量库获取归一品牌
                            if similar_products[0].get("payload", {}).get("brand"):
                                inferred_brand = similar_products[0]["payload"]["brand"]
                                logger.info(f"从产品向量推断品牌: {inferred_brand}")
                                standardized_brand = inferred_brand
                                brand_similar = True
                        else:
                            logger.info(f"未找到相似产品向量，需要大模型联网归一: {phone_model}")
                            needs_product_llm_enhancement = True
                            # 未找到相似向量，进行标准化
                            standardized_product = self.llm_service.standardize_product_name(phone_model)
                            logger.info(f"产品标准化: {phone_model} -> {standardized_product}")
                    else:
                        logger.warning(f"产品向量生成失败: {phone_model}")
                        needs_product_llm_enhancement = True
                        # 向量生成失败，进行标准化
                        standardized_product = self.llm_service.standardize_product_name(phone_model)
                        logger.info(f"产品标准化: {phone_model} -> {standardized_product}")
            
            # 3. 大模型联网增强
            enhanced_info = None
            if needs_brand_llm_enhancement:
                logger.info(f"开始品牌大模型联网归一和增强: {standardized_brand}")
                enhanced_info = self._enhance_brand_knowledge(standardized_brand, reason)
                if enhanced_info:
                    self._upload_brand_enhanced_knowledge(enhanced_info, data)
            
            if needs_product_llm_enhancement:
                logger.info(f"开始产品大模型联网归一和增强: {standardized_product}")
                # 确保有品牌信息
                enhancement_brand = standardized_brand or brand
                if not enhancement_brand or enhancement_brand.strip() == "":
                    logger.warning(f"产品向量库增强需要品牌信息，但品牌为空: phone_model={phone_model}")
                else:
                    enhanced_info = self._enhance_product_knowledge(enhancement_brand, standardized_product, reason)
                    if enhanced_info:
                        self._upload_product_enhanced_knowledge(enhanced_info, data)
            
            # 5. 插入归一化状态和归一化后的品牌产品名称
            self._update_standardization_status(
                q_id=q_id,
                original_brand=brand,
                original_product=phone_model,
                brand_needs_enhancement=brand_needs_enhancement, 
                product_needs_enhancement=product_needs_enhancement, 
                brand_similar=brand_similar, 
                product_similar=product_similar,
                standardized_brand=standardized_brand,
                standardized_product=standardized_product,
                enhanced_info=enhanced_info,
                original_data=data  # 传递完整的原始数据
            )
            
            # 6. 更新扫描状态，标记为已扫描，避免重复处理
            try:
                self.db_manager.update_scan_status(q_id, brand, phone_model, data.get('answer_id'), is_scan=1)
                logger.info(f"更新扫描状态成功: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={data.get('answer_id')}")
            except Exception as e:
                logger.error(f"更新扫描状态失败: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={data.get('answer_id')}, {e}")
            
            return {
                "success": True,
                "enhanced": bool(enhanced_info),
                "method": "enhancement" if (needs_brand_llm_enhancement or needs_product_llm_enhancement) else "vector_match",
                "brand_enhanced": brand_needs_enhancement and (brand_similar or needs_brand_llm_enhancement),
                "product_enhanced": product_needs_enhancement and (product_similar or needs_product_llm_enhancement),
                "inferred_brand": inferred_brand,
                "brand_vector_updated": needs_brand_llm_enhancement,
                "product_vector_updated": needs_product_llm_enhancement
            }
            
        except Exception as e:
            logger.error(f"处理单条记录失败: q_id={q_id}, {e}")
            # 即使处理失败，也要更新扫描状态，避免重复处理
            try:
                self.db_manager.update_scan_status(q_id, brand, phone_model, data.get('answer_id'), is_scan=1)
                logger.info(f"处理失败后更新扫描状态成功: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={data.get('answer_id')}")
            except Exception as scan_error:
                logger.error(f"处理失败后更新扫描状态失败: q_id={q_id}, brand={brand}, phone_model={phone_model}, answer_id={data.get('answer_id')}, {scan_error}")
            
            return {
                "success": False,
                "enhanced": False,
                "error": str(e)
            }
    
    def _enhance_brand_knowledge(self, brand: str, reason: str) -> Optional[Dict[str, Any]]:
        """
        增强品牌知识库
        
        Args:
            brand: 品牌名称
            reason: 原始原因文本
            
        Returns:
            增强的品牌知识信息
        """
        try:
            # 验证输入：品牌不能为空
            if not brand or brand.strip() == "":
                logger.warning(f"品牌为空，无法进行品牌知识增强")
                return None
            
            # 使用大模型增强品牌知识
            enhanced_info = self.llm_service.enhance_brand_knowledge(brand, "")
            
            if not enhanced_info or not enhanced_info.get("enhanced_content"):
                logger.warning(f"品牌知识增强失败: brand={brand}")
                return None
            
            # 提取关键词
            keywords = self.llm_service.extract_keywords(enhanced_info["enhanced_content"])
            
            # 合并信息
            enhanced_info.update({
                "keywords": keywords,
                "original_reason": reason,
                "vector_id": str(uuid.uuid4()),
                "type": "brand"
            })
            
            logger.info(f"品牌知识增强成功: brand={brand}")
            return enhanced_info
            
        except Exception as e:
            logger.error(f"品牌知识增强失败: brand={brand}, {e}")
            return None
    
    def _enhance_product_knowledge(self, brand: str, product: str, reason: str) -> Optional[Dict[str, Any]]:
        """
        增强产品知识库
        
        Args:
            brand: 品牌名称
            product: 产品名称
            reason: 原始原因文本
            
        Returns:
            增强的产品知识信息
        """
        try:
            # 验证输入：产品向量库增强时必须有产品和品牌
            if not product or product.strip() == "":
                logger.warning(f"产品为空，无法进行产品知识增强: brand={brand}")
                return None
            
            if not brand or brand.strip() == "":
                logger.warning(f"品牌为空，无法进行产品知识增强: product={product}")
                return None
            
            # 使用大模型增强产品知识
            enhanced_info = self.llm_service.enhance_brand_knowledge(brand, product)
            
            if not enhanced_info or not enhanced_info.get("enhanced_content"):
                logger.warning(f"产品知识增强失败: brand={brand}, product={product}")
                return None
            
            # 提取关键词
            keywords = self.llm_service.extract_keywords(enhanced_info["enhanced_content"])
            
            # 合并信息
            enhanced_info.update({
                "keywords": keywords,
                "original_reason": reason,
                "vector_id": str(uuid.uuid4()),
                "type": "product"
            })
            
            logger.info(f"产品知识增强成功: brand={brand}, product={product}")
            return enhanced_info
            
        except Exception as e:
            logger.error(f"产品知识增强失败: brand={brand}, product={product}, {e}")
            return None
    
    def _upload_brand_enhanced_knowledge(self, enhanced_info: Dict[str, Any], original_data: Dict[str, Any]):
        """
        上传增强的品牌知识到Qdrant品牌向量库
        
        Args:
            enhanced_info: 增强的品牌知识信息
            original_data: 原始数据
        """
        try:
            brand = enhanced_info.get("brand", "")
            
            if brand:
                brand_vector = self.llm_service.get_text_embedding(brand)
                if brand_vector:
                    brand_payload = {
                        "standard_brand": brand,
                        "is_standard": 0,
                        "enhanced_content": enhanced_info.get("enhanced_content", ""),
                        "keywords": enhanced_info.get("keywords", [])
                    }
                    
                    self.db_manager.upload_brand_vectors(
                        vectors=[brand_vector],
                        payloads=[brand_payload],
                        ids=[enhanced_info.get('vector_id', str(uuid.uuid4()))]
                    )
                    logger.info(f"品牌向量库增强成功: {brand}")
                else:
                    logger.error(f"品牌向量生成失败: {brand}")
            else:
                logger.warning(f"品牌信息为空，无法上传到品牌向量库")
            
        except Exception as e:
            logger.error(f"上传品牌增强知识失败: {e}")
    
    def _upload_product_enhanced_knowledge(self, enhanced_info: Dict[str, Any], original_data: Dict[str, Any]):
        """
        上传增强的产品知识到Qdrant产品向量库
        
        Args:
            enhanced_info: 增强的产品知识信息
            original_data: 原始数据
        """
        try:
            brand = enhanced_info.get("brand", "")
            product = enhanced_info.get("product", "")
            
            # 产品向量库必须要有产品和品牌，否则不更新
            if not product or not brand:
                logger.warning(f"产品向量库增强需要产品和品牌信息，但产品={product}, 品牌={brand}")
                return
            
            product_vector = self.llm_service.get_text_embedding(product)
            if product_vector:
                product_payload = {
                    "is_standard": 0,
                    "brand": brand,
                    "standard_product": product,
                    "enhanced_content": enhanced_info.get("enhanced_content", ""),
                    "keywords": enhanced_info.get("keywords", [])
                }
                
                self.db_manager.upload_product_vectors(
                    vectors=[product_vector],
                    payloads=[product_payload],
                    ids=[enhanced_info.get('vector_id', str(uuid.uuid4()))]
                )
                logger.info(f"产品向量库增强成功: brand={brand}, product={product}")
            else:
                logger.error(f"产品向量生成失败: {product}")
            
        except Exception as e:
            logger.error(f"上传产品增强知识失败: {e}")
    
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
            result = self.process_unstandardized_data(batch_size=1000)
            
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
    
    def _update_standardization_status(self, q_id: str, original_brand: str, original_product: str, brand_needs_enhancement: bool, product_needs_enhancement: bool, brand_similar: bool, product_similar: bool, standardized_brand: str = "", standardized_product: str = "", enhanced_info: Optional[Dict[str, Any]] = None, original_data: Optional[Dict[str, Any]] = None):
        """
        插入归一化状态和归一化后的品牌产品名称
        
        Args:
            q_id: 问题ID
            original_brand: 原始品牌名称
            original_product: 原始产品名称
            brand_needs_enhancement: 品牌是否需要增强
            product_needs_enhancement: 产品是否需要增强
            brand_similar: 品牌是否找到相似向量
            product_similar: 产品是否找到相似向量
            standardized_brand: 归一化后的品牌名称
            standardized_product: 归一化后的产品名称
            enhanced_info: 大模型增强的信息
        """
        try:
            # 确定最终的品牌和产品名称
            final_brand = original_brand
            final_product = original_product
            is_standard_brand = 0
            is_standard_product = 0
            
            # 品牌处理逻辑
            if brand_needs_enhancement:
                if brand_similar:
                    # 向量匹配成功，使用标准化后的品牌名称
                    final_brand = standardized_brand
                    is_standard_brand = 1
                    logger.info(f"品牌向量匹配成功，设置归一化状态: q_id={q_id}, brand={final_brand}")
                elif enhanced_info and enhanced_info.get("brand"):
                    # 大模型增强成功，使用增强后的品牌名称
                    final_brand = enhanced_info["brand"]
                    is_standard_brand = 1
                    logger.info(f"品牌大模型增强成功，设置归一化状态: q_id={q_id}, brand={final_brand}")
            
            # 产品处理逻辑
            if product_needs_enhancement:
                if product_similar:
                    # 向量匹配成功，使用标准化后的产品名称
                    final_product = standardized_product
                    is_standard_product = 1
                    logger.info(f"产品向量匹配成功，设置归一化状态: q_id={q_id}, product={final_product}")
                elif enhanced_info and enhanced_info.get("product"):
                    # 大模型增强成功，使用增强后的产品名称
                    final_product = enhanced_info["product"]
                    is_standard_product = 1
                    logger.info(f"产品大模型增强成功，设置归一化状态: q_id={q_id}, product={final_product}")
            
            # 1. 先删除原记录
            delete_sql = """
            DELETE FROM geo_answer_label 
            WHERE q_id = %s AND phone_model = %s AND answer_id = %s AND brand = %s
            """
            try:
                # 准备删除参数
                delete_params = [
                    q_id,
                    original_data.get('phone_model', '') if original_data else '',
                    original_data.get('answer_id') if original_data else None,
                    original_data.get('brand', '') if original_data else ''
                ]
                self.db_manager.execute_update(delete_sql, tuple(delete_params))
                logger.info(f"删除原记录成功: q_id={q_id}, phone_model={delete_params[1]}, answer_id={delete_params[2]}, brand={delete_params[3]}")
            except Exception as e:
                logger.warning(f"删除原记录失败或记录不存在: q_id={q_id}, phone_model={original_data.get('phone_model', '') if original_data else ''}, answer_id={original_data.get('answer_id') if original_data else None}, brand={original_data.get('brand', '') if original_data else ''}, {e}")
            
            # 2. 再插入新记录
            insert_sql = """
            INSERT INTO geo_answer_label_test_standard (
                q_id, phone_model, answer_id, brand, layer, reason, 
                create_time, update_time, model_platform, 
                tag_1, tag_2, tag_3, tag_4, tag_5, tag_6, 
                sentiment, is_standard_brand, is_standard_product, is_scan
            ) VALUES (
                %s, %s, %s, %s, %s, %s, 
                %s, %s, %s, 
                %s, %s, %s, %s, %s, %s, 
                %s, %s, %s, %s
            )
            """
            
            # 准备插入参数，使用原始数据中的字段值
            insert_params = [
                q_id,                    # q_id
                final_product,           # phone_model (使用最终的产品名称)
                original_data.get('answer_id') if original_data else None,  # answer_id
                final_brand,             # brand (使用最终的品牌名称)
                original_data.get('layer', 0) if original_data else 0,      # layer
                original_data.get('reason', '') if original_data else '',   # reason
                None,                    # create_time (使用数据库默认值)
                None,                    # update_time (使用数据库默认值)
                original_data.get('model_platform') if original_data else None,  # model_platform
                original_data.get('tag_1') if original_data else None,      # tag_1
                original_data.get('tag_2') if original_data else None,      # tag_2
                original_data.get('tag_3') if original_data else None,      # tag_3
                original_data.get('tag_4') if original_data else None,      # tag_4
                original_data.get('tag_5') if original_data else None,      # tag_5
                original_data.get('tag_6') if original_data else None,      # tag_6
                original_data.get('sentiment') if original_data else None,  # sentiment
                is_standard_brand,       # is_standard_brand
                is_standard_product,     # is_standard_product
                1                        # is_scan (标记为已扫描)
            ]
            
            # 执行插入
            self.db_manager.execute_update(insert_sql, tuple(insert_params))
            logger.info(f"归一化状态和名称删除后插入成功: q_id={q_id}, brand={final_brand}, product={final_product}")
                
        except Exception as e:
            logger.error(f"插入归一化状态失败: q_id={q_id}, {e}")
    
    def close(self):
        """关闭资源"""
        try:
            self.db_manager.close_connections()
            logger.info("知识库增强器资源已关闭")
        except Exception as e:
            logger.error(f"关闭资源失败: {e}")
