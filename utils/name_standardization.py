from cgi import print_environ
import asyncio
import httpx
import json
# import numpy as np
# from qdrant_client import QdrantClient
# from qdrant_client.grpc import PayloadSchemaType
# from qdrant_client.http.models import ScalarQuantizationConfig, ScalarType, ScalarQuantization
# from qdrant_client.models import Distance, VectorParams
import pandas as pd
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer
import json
import os
import csv
from typing import Optional, Tuple, Dict, List, Union, Any
from datetime import datetime
import logging
from dataclasses import dataclass, asdict
from pathlib import Path
from functools import lru_cache
import time
from concurrent.futures import ThreadPoolExecutor
import threading
import requests
import logging
url = "http://10.0.32.225:10010/standardize"

async def name_stand_from_ol(brand, production):
    headers = {"Content-Type": "application/json"}
    payload = {
        "brand": brand,
        "product": production
    }
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()  # HTTP 非 2xx 会抛异常
            return response.json()
        except (httpx.HTTPError, json.JSONDecodeError):
            return {
                "final_brand": brand,
                "final_product": production
            }

@dataclass
class StandardizationConfig:
    """标准化配置类"""
    # Qdrant配置
    qdrant_host: str = "192.168.67.131"
    qdrant_port: int = 6333
    brand_collection: str = "brand_aliases"
    product_collection: str = "brand_products"
    
    # 模型配置
    model_name: str = "http://intrest.llm.mediaforce.cn/llm/getTextEmbed"  # 中文优化模型
    model_cache_size: int = 1000  # 向量缓存大小
    
    # 匹配阈值
    brand_threshold: float = 0.85
    product_threshold: float = 0.85
    
    # 文件配置
    output_format: str = "jsonl"  # jsonl, csv, json
    output_file: str = "standardization_results"
    backup_enabled: bool = True
    max_file_size_mb: int = 100  # 文件大小超过此值时自动轮转
    
    # CSV列名映射配置
    brand_column_mapping: Dict[str, str] = None
    product_column_mapping: Dict[str, str] = None
    
    # 性能配置
    batch_size: int = 100
    max_workers: int = 4
    
    # 监控配置
    enable_metrics: bool = True
    log_level: str = "INFO"

    def __post_init__(self):
        if self.brand_column_mapping is None:
            self.brand_column_mapping = {
                'brand_name': '品牌名',
                'standard_brand': '标准品牌名',
                'aliases': ['别称1', '别称2', '别称3', '别称4', '别称5', '别称6','别称7','别称8','别称9','别称10','别称11']
            }
        
        if self.product_column_mapping is None:
            self.product_column_mapping = {
                'product_name': 'standard_name',
                'aliases':'aliases',
                'brand_name':'brand'
            }


@dataclass
class StandardizationResult:
    """标准化结果类"""
    input_brand: Optional[str]
    input_product: Optional[str]
    final_brand: str
    final_product: str
    final_result: str
    process_steps: List[Dict]
    timestamp: str
    processing_time: float
    confidence_scores: Dict[str, float]


@dataclass
class Metrics:
    """性能指标类"""
    total_requests: int = 0
    successful_matches: int = 0
    failed_matches: int = 0
    avg_processing_time: float = 0.0
    brand_match_rate: float = 0.0
    product_match_rate: float = 0.0
    
    def update(self, success: bool, processing_time: float):
        self.total_requests += 1
        if success:
            self.successful_matches += 1
        else:
            self.failed_matches += 1
        
        # 更新平均处理时间
        self.avg_processing_time = (
            (self.avg_processing_time * (self.total_requests - 1) + processing_time) 
            / self.total_requests
        )


class VectorCache:
    """向量缓存类"""
    def __init__(self, max_size: int = 1000):
        self.cache = {}
        self.max_size = max_size
        self.lock = threading.Lock()
    
    def get(self, text: str) -> Optional[List[float]]:
        with self.lock:
            return self.cache.get(text)
    
    def set(self, text: str, vector: List[float]):
        with self.lock:
            if len(self.cache) >= self.max_size:
                # 简单的LRU：删除最旧的一个
                oldest_key = next(iter(self.cache))
                del self.cache[oldest_key]
            self.cache[text] = vector


class ImprovedBrandProductStandardizer:
    def __init__(self, config: StandardizationConfig = None):
        """
        初始化改进版品牌和产品名标准化系统
        
        Args:
            config: 配置对象
        """
        self.config = config or StandardizationConfig()
        self.client = None
        self.model = None
        self.vector_cache = VectorCache(self.config.model_cache_size)
        self.metrics = Metrics()
        self.embedding_api_url = self.config.model_name 
        # 设置日志
        logging.basicConfig(level=getattr(logging, self.config.log_level))
        self.logger = logging.getLogger(__name__)
        
        # 初始化组件
        self._initialize_client()
        # self._initialize_model()
        self._setup_collections()
        
        # 准备输出文件
        self.output_path = Path(self.config.output_file)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
    
    def _initialize_client(self):
        """初始化Qdrant客户端"""
        try:
            
            self.client = QdrantClient(url="http://192.168.67.131:6333",check_compatibility=False)
            self.logger.info("Qdrant客户端初始化成功")
        except Exception as e:
            self.logger.error(f"Qdrant客户端初始化失败: {e}")
            raise
    
    def _setup_collections(self):
        """设置Qdrant集合"""
            
        vector_size = 768
        
        collections = [
            (self.config.brand_collection, "品牌别名集合"),
            (self.config.product_collection, "品牌产品集合")
        ]
        
        for collection_name, description in collections:
            try:
                # 检查集合是否存在
                try:
                    collection_info = self.client.get_collection(collection_name)
                    self.logger.info(f"{description}已存在: {collection_name}")
                except:
                    # 集合不存在，创建新的
                    self.client.create_collection(
                        collection_name=collection_name,
                        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
                    )
                    self.logger.info(f"创建{description}: {collection_name}")
            except Exception as e:
                self.logger.error(f"设置{description}失败: {e}")
                raise
    
    @lru_cache(maxsize=1000)
    def _get_vector(self, text: str) -> List[float]:
        """
        获取文本向量 (已修改为调用远程 API)
        Args:
            text: 输入文本
        Returns:
            向量列表或 None (如果失败)
        """
        if not text or not text.strip():
            self.logger.warning("输入文本为空，无法生成向量。")
            return None

        text = text.strip()
        
        payload = {
            "input": [
                {
                    "id": "temp_id_for_single_text", # 临时 ID
                    "title": text,                   # 将文本放入 title
                    "content": ""                    # content 可以为空或也放入 text
                }
            ]
        }

        headers = {
            'Content-Type': 'application/json'
            # 如果 API 需要认证，例如 API Key，需要在这里添加
            # 'Authorization': 'Bearer YOUR_API_KEY_HERE'
        }

        try:
            response = requests.post(self.embedding_api_url, json=payload, headers=headers, timeout=30) # 设置超时
            response.raise_for_status() # 如果响应状态码不是 2xx，会抛出异常

            data = response.json()

            # 检查 API 返回的状态码
            if data.get("status_code") != 1:
                self.logger.error(f"API 返回错误状态码: {data.get('status_code')}, 消息: {data}")
                return None

            content = data.get("content")
            if not content or not isinstance(content, list) or len(content) == 0:
                self.logger.error("API 返回的 content 为空或格式不正确。")
                return None

            # 提取第一个（也是唯一一个）文本的向量
            vector = content[0]
            if not isinstance(vector, list):
                self.logger.error("API 返回的第一个向量不是列表格式。")
                return None

            self.logger.debug(f"成功通过 API 获取向量，维度: {len(vector)}")
            return vector

        except requests.exceptions.RequestException as e:
            self.logger.error(f"调用向量 API 失败: {e}")
        except json.JSONDecodeError as e:
            self.logger.error(f"解析 API 响应失败: {e}")
        except Exception as e:
            self.logger.error(f"获取向量时发生未知错误: {e}")

        return None
    
    def _validate_dataframe(self, df: pd.DataFrame, required_columns: List[str], data_type: str):
        """验证DataFrame格式"""
        if df.empty:
            raise ValueError(f"{data_type}数据为空")
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            self.logger.warning(f"{data_type}数据缺少列: {missing_columns}")
            # 提供列名建议
            available_columns = df.columns.tolist()
            self.logger.info(f"可用列名: {available_columns}")
    
    def search_brand(self, brand_name: str, threshold: float = None) -> Tuple[Optional[str], float]:
        """
        搜索标准品牌名
        
        Args:
            brand_name: 输入的品牌名
            threshold: 相似度阈值
            
        Returns:
            (标准品牌名, 置信度分数)
        """
        if not brand_name or not brand_name.strip():
            return None, 0.0
        
        threshold = threshold or self.config.brand_threshold
        
        try:
            vector = self._get_vector(brand_name.strip())
            if not vector:
                return None, 0.0
            
            search_result = self.client.search(
                collection_name=self.config.brand_collection,
                query_vector=vector,
                limit=1,
                score_threshold=threshold
            )
            
            if search_result and len(search_result) > 0:
                result = search_result[0]
                standard_brand = result.payload["standard_brand"]
                confidence = float(result.score)
                
                self.logger.debug(f"品牌匹配: {brand_name} -> {standard_brand} (置信度: {confidence:.3f})")
                return standard_brand, confidence
            
            return None, 0.0
            
        except Exception as e:
            self.logger.error(f"搜索品牌失败: {brand_name}, 错误: {e}")
            return None, 0.0
    
    def search_product(self, brand_name: str, product_name: str, threshold: float = None) -> Tuple[Optional[str], float]:
        """
        搜索标准产品名
        
        Args:
            brand_name: 品牌名
            product_name: 产品名
            threshold: 相似度阈值
            
        Returns:
            (标准产品名, 置信度分数)
        """
        if not product_name or not product_name.strip():
            return None, 0.0
        
        threshold = threshold or self.config.product_threshold
        
        try:
            combined_text = f"{brand_name} {product_name}".strip()
            vector = self._get_vector(combined_text)
            if not vector:
                return None, 0.0
            
            search_result = self.client.search(
                collection_name=self.config.product_collection,
                query_vector=vector,
                limit=1,
                score_threshold=threshold
            )
            
            if search_result and len(search_result) > 0:
                result = search_result[0]
                standard_product = result.payload["standard_product"]
                confidence = float(result.score)
                
                self.logger.debug(f"产品匹配: {combined_text} -> {standard_product} (置信度: {confidence:.3f})")
                return standard_product, confidence
            
            return None, 0.0
            
        except Exception as e:
            self.logger.error(f"搜索产品失败: {brand_name} {product_name}, 错误: {e}")
            return None, 0.0
    
    def _get_output_filename(self) -> str:
        """获取输出文件名（支持文件轮转）"""
        base_path = self.output_path
        extension = f".{self.config.output_format}"
        
        filename = f"{base_path}{extension}"
        
        # 检查文件大小，如果超过限制则轮转
        if os.path.exists(filename):
            file_size_mb = os.path.getsize(filename) / (1024 * 1024)
            if file_size_mb > self.config.max_file_size_mb:
                # 备份当前文件
                if self.config.backup_enabled:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    backup_filename = f"{base_path}_{timestamp}{extension}"
                    os.rename(filename, backup_filename)
                    self.logger.info(f"文件轮转: {filename} -> {backup_filename}")
        
        return filename
    
    def save_result(self, result: StandardizationResult):
        """
        保存结果到文件（支持多种格式）
        
        Args:
            result: 标准化结果对象
        """
        try:
            filename = self._get_output_filename()
            
            if self.config.output_format == "jsonl":
                # JSONL格式：每行一个JSON对象，追加写入
                with open(filename, 'a', encoding='utf-8') as f:
                    json.dump(asdict(result), f, ensure_ascii=False)
                    f.write('\n')
            
            elif self.config.output_format == "csv":
                # CSV格式
                fieldnames = result.__dataclass_fields__.keys()
                file_exists = os.path.exists(filename)
                
                with open(filename, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    if not file_exists:
                        writer.writeheader()
                    
                    # 处理复杂字段
                    row_data = asdict(result)
                    row_data['process_steps'] = json.dumps(row_data['process_steps'], ensure_ascii=False)
                    row_data['confidence_scores'] = json.dumps(row_data['confidence_scores'], ensure_ascii=False)
                    writer.writerow(row_data)
            
            elif self.config.output_format == "json":
                # JSON格式：全量读写（适用于少量数据）
                results = []
                if os.path.exists(filename):
                    with open(filename, 'r', encoding='utf-8') as f:
                        results = json.load(f)
                
                results.append(asdict(result))
                
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
            
            self.logger.debug(f"结果已保存到 {filename}")
            
        except Exception as e:
            self.logger.error(f"保存结果失败: {e}")
    
    def standardize(self, 
                   input_brand: Optional[str] = None, 
                   input_product: Optional[str] = None) -> StandardizationResult:
        """
        标准化品牌和产品名
        
        Args:
            input_brand: 输入的品牌名
            input_product: 输入的产品名
            
        Returns:
            StandardizationResult对象
        """
        def convert_string(text):
            # 数字到中文的映射
            digit_to_chinese = {
                '0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
                '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'
            }
        
            result = ""
            for char in text:
                if char.isdigit():  # 如果是数字
                    result += digit_to_chinese[char]
                elif char.isalpha():  # 如果是字母
                    result += char.lower()
                else:  # 其他字符保持不变
                    result += char
            
            return result
        start_time = time.time()
        
        # 初始化结果
        final_brand = input_brand.strip() if input_brand else ""
        final_product = input_product.strip() if input_product else ""
        input_product=convert_string(input_product) if input_product else input_product
        input_brand=convert_string(input_brand) if input_brand else input_brand
        process_steps = []
        confidence_scores = {}
        
        # 步骤1: 品牌标准化
        if input_brand:
            standard_brand, brand_confidence = self.search_brand(input_brand)
            confidence_scores['brand'] = brand_confidence
            
            if standard_brand:
                final_brand = standard_brand
                process_steps.append({
                    "step": "brand_standardization",
                    "input": input_brand,
                    "output": standard_brand,
                    "confidence": brand_confidence,
                    "status": "found"
                })
                
                # 步骤2: 产品标准化（使用标准品牌名）
                if input_product:
                    standard_product, product_confidence = self.search_product(final_brand, input_product)
                    confidence_scores['product'] = product_confidence
                    
                    if standard_product:
                        final_product = standard_product
                        process_steps.append({
                            "step": "product_standardization",
                            "input": f"{final_brand} {input_product}",
                            "output": standard_product,
                            "confidence": product_confidence,
                            "status": "found"
                        })
                    else:
                        process_steps.append({
                            "step": "product_standardization",
                            "input": f"{final_brand} {input_product}",
                            "output": None,
                            "confidence": 0.0,
                            "status": "not_found"
                        })
            else:
                process_steps.append({
                    "step": "brand_standardization",
                    "input": input_brand,
                    "output": None,
                    "confidence": brand_confidence,
                    "status": "not_found"
                })
        elif input_product:
            # 只有产品名的情况，尝试直接匹配
            standard_product, product_confidence = self.search_product("", input_product)
            confidence_scores['product'] = product_confidence
            
            if standard_product:
                final_product = standard_product
                process_steps.append({
                    "step": "product_only_standardization",
                    "input": input_product,
                    "output": standard_product,
                    "confidence": product_confidence,
                    "status": "found"
                })
            else:
                process_steps.append({
                    "step": "product_only_standardization",
                    "input": input_product,
                    "output": None,
                    "confidence": 0.0,
                    "status": "not_found"
                })
        
        processing_time = time.time() - start_time
        
        # 创建结果对象
        result = StandardizationResult(
            input_brand=input_brand,
            input_product=input_product,
            final_brand=final_brand,
            final_product=final_product,
            final_result=f"{final_brand} {final_product}".strip(),
            process_steps=process_steps,
            timestamp=datetime.now().isoformat(),
            processing_time=processing_time,
            confidence_scores=confidence_scores
        )
        
        # 更新指标
        if self.config.enable_metrics:
            success = any(step["status"] == "found" for step in process_steps)
            self.metrics.update(success, processing_time)
        
        # 如果有未匹配的步骤，保存结果
        if any(step["status"] == "not_found" for step in process_steps):
            self.save_result(result)
        
        self.logger.info(f"标准化完成: {result.final_result} (耗时: {processing_time:.3f}s)")
        return {
            "final_brand": result.final_brand,
            "final_product": result.final_product,
            "confidence": result.confidence_scores
        }
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取性能指标"""
        if not self.config.enable_metrics:
            return {"metrics_disabled": True}
        
        return {
            "total_requests": self.metrics.total_requests,
            "successful_matches": self.metrics.successful_matches,
            "failed_matches": self.metrics.failed_matches,
            "success_rate": self.metrics.successful_matches / max(1, self.metrics.total_requests),
            "avg_processing_time": self.metrics.avg_processing_time,
            "cache_size": len(self.vector_cache.cache),
        }
    
    def clear_cache(self):
        """清空向量缓存"""
        with self.vector_cache.lock:
            self.vector_cache.cache.clear()
        self._get_vector.cache_clear()  # 清空LRU缓存
        self.logger.info("缓存已清空")


if __name__ == "__main__":
    result = asyncio.run(name_stand_from_ol("samsung", "s24 ultra"))
    config=StandardizationConfig()
    standardizer = ImprovedBrandProductStandardizer(config)
    result = standardizer.standardize("samsung", "s24 ultra")
    print(result)
