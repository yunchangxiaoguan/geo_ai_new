import os
import json
import csv
import time
import requests
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple, Dict, List

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from dataclasses import asdict

from config import StandardizationConfig
from models import StandardizationResult, Metrics
from cache import VectorCache


class ImprovedBrandProductStandardizer:
    def __init__(self, config: StandardizationConfig = None):
        self.config = config or StandardizationConfig()
        self.client = None
        self.vector_cache = VectorCache(self.config.model_cache_size)
        self.metrics = Metrics()
        self.embedding_api_url = self.config.model_name

        logging.basicConfig(level=getattr(logging, self.config.log_level))
        self.logger = logging.getLogger(__name__)

        self._initialize_client()
        self._setup_collections()

        self.output_path = Path(self.config.output_file)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def _initialize_client(self):
        try:
            self.client = QdrantClient(
                host=self.config.qdrant_host,
                port=self.config.qdrant_port,
                prefer_grpc=False
            )
            self.logger.info("Qdrant客户端初始化成功")
        except Exception as e:
            self.logger.error(f"Qdrant客户端初始化失败: {e}")
            raise

    def _setup_collections(self):
        collections = [
            (self.config.brand_collection, "品牌别名集合"),
            (self.config.product_collection, "品牌产品集合")
        ]
        for name, desc in collections:
            try:
                try:
                    self.client.get_collection(name)
                    self.logger.info(f"{desc}已存在: {name}")
                except:
                    self.client.create_collection(
                        collection_name=name,
                        vectors_config=VectorParams(
                            size=self.config.vector_size,
                            distance=Distance.COSINE
                        )
                    )
                    self.logger.info(f"创建{desc}: {name}")
            except Exception as e:
                self.logger.error(f"设置{desc}失败: {e}")
                raise

    def _get_vector(self, text: str) -> Optional[List[float]]:
        if not text or not text.strip():
            return None

        cached = self.vector_cache.get(text)
        if cached:
            return cached

        payload = {"input": [{"id": "temp", "title": text, "content": ""}]}
        headers = {"Content-Type": "application/json"}

        try:
            r = requests.post(self.embedding_api_url, json=payload, headers=headers, timeout=30)
            r.raise_for_status()
            data = r.json()

            if data.get("status_code") != 1:
                return None
            vector = data.get("content", [])[0]
            if isinstance(vector, list):
                self.vector_cache.set(text, vector)
                return vector
        except Exception as e:
            self.logger.error(f"获取向量失败: {e}")

        return None

    def search_brand(self, brand_name: str, threshold: float = None) -> Tuple[Optional[str], float]:
        if not brand_name:
            return None, 0.0
        threshold = threshold or self.config.brand_threshold
        vector = self._get_vector(brand_name)
        if not vector:
            return None, 0.0

        try:
            res = self.client.search(
                collection_name=self.config.brand_collection,
                query_vector=vector,
                limit=1,
                score_threshold=threshold
            )
            if res:
                return res[0].payload["standard_brand"], float(res[0].score)
        except Exception as e:
            self.logger.error(f"搜索品牌失败: {e}")
        return None, 0.0

    def search_product(self, brand: str, product: str, threshold: float = None) -> Tuple[Optional[str], float]:
        if not product:
            return None, 0.0
        threshold = threshold or self.config.product_threshold
        vector = self._get_vector(f"{brand} {product}".strip())
        if not vector:
            return None, 0.0

        try:
            res = self.client.search(
                collection_name=self.config.product_collection,
                query_vector=vector,
                limit=1,
                score_threshold=threshold
            )
            if res:
                return res[0].payload["standard_product"], float(res[0].score)
        except Exception as e:
            self.logger.error(f"搜索产品失败: {e}")
        return None, 0.0

    def _convert_string(self, text: str) -> str:
        mapping = {'0': '零','1': '一','2': '二','3': '三','4': '四',
                   '5': '五','6': '六','7': '七','8': '八','9': '九'}
        result = ""
        for ch in text:
            if ch.isdigit():
                result += mapping[ch]
            elif ch.isalpha():
                result += ch.lower()
            else:
                result += ch
        return result

    def standardize(self, input_brand: Optional[str], input_product: Optional[str]) -> StandardizationResult:
        start = time.time()
        brand = self._convert_string(input_brand) if input_brand else None
        product = self._convert_string(input_product) if input_product else None

        final_brand, final_product = brand or "", product or ""
        process_steps, scores = [], {}

        if brand:
            std_brand, conf_b = self.search_brand(brand)
            scores['brand'] = conf_b
            if std_brand:
                final_brand = std_brand
                process_steps.append({"step":"brand_standardization","input":brand,"output":std_brand,"confidence":conf_b,"status":"found"})
                if product:
                    std_prod, conf_p = self.search_product(final_brand, product)
                    scores['product'] = conf_p
                    if std_prod:
                        final_product = std_prod
                        process_steps.append({"step":"product_standardization","input":product,"output":std_prod,"confidence":conf_p,"status":"found"})
                    else:
                        process_steps.append({"step":"product_standardization","input":product,"output":None,"confidence":0.0,"status":"not_found"})
            else:
                process_steps.append({"step":"brand_standardization","input":brand,"output":None,"confidence":conf_b,"status":"not_found"})
        elif product:
            std_prod, conf_p = self.search_product("", product)
            scores['product'] = conf_p
            if std_prod:
                final_product = std_prod
                process_steps.append({"step":"product_only","input":product,"output":std_prod,"confidence":conf_p,"status":"found"})
            else:
                process_steps.append({"step":"product_only","input":product,"output":None,"confidence":0.0,"status":"not_found"})

        duration = time.time() - start
        result = StandardizationResult(
            input_brand=brand,
            input_product=product,
            final_brand=final_brand,
            final_product=final_product,
            final_result=f"{final_brand} {final_product}".strip(),
            process_steps=process_steps,
            timestamp=datetime.now().isoformat(),
            processing_time=duration,
            confidence_scores=scores
        )
        self.metrics.update(any(s["status"]=="found" for s in process_steps), duration)
        return result

    def get_metrics(self) -> Dict:
        return {
            "total_requests": self.metrics.total_requests,
            "successful_matches": self.metrics.successful_matches,
            "failed_matches": self.metrics.failed_matches,
            "avg_processing_time": self.metrics.avg_processing_time,
            "cache_size": len(self.vector_cache.cache),
        }