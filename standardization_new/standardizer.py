import time
import logging
import uuid
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from qdrant_client.http.models import PointStruct
from models import StandardizationResult, Metrics, VectorCache
from utils import convert_string, validate_dataframe, save_result, normalize_text
from vector_service import VectorService
from qdrant_service import QdrantHandler


class ImprovedBrandProductStandardizer:
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.vector_cache = VectorCache(self.config.model_cache_size)
        self.metrics = Metrics()
        self.vector_service = VectorService(self.config.vector_api_url, self.logger)
        self.qdrant_service = QdrantHandler(self.config.qdrant_host, self.config.qdrant_port, self.logger)
        self.qdrant_service.setup_collections(self.config.brand_collection, self.config.product_collection)

    def _get_vector(self, text: str):
        # text = normalize_text(text)
        cached = self.vector_cache.get(text)
        if cached:
            return cached
        vec = self.vector_service.get_vector(text)
        if vec:
            self.vector_cache.set(text, vec)
        return vec

    def _load_data(self, csv_path, mapping, collection_name, point_generator):
        df = pd.read_csv(csv_path)
        points = point_generator(df, mapping)
        if points:
            self.qdrant_service.batch_upsert(collection_name, points, self.config.batch_size)
        return len(points)

    def _brand_point_generator(self, df, mapping):
        points = []
        # 校验必要列
        required_cols = [mapping.get('brand_name'), mapping.get('standard_brand')]
        validate_dataframe(df, required_cols, self.logger, "品牌")
        for _, row in df.iterrows():
            standard_brand = row.get(mapping['standard_brand'])
            if pd.isna(standard_brand) or not str(standard_brand).strip():
                continue
            aliases = []
            # 主品牌名
            if mapping.get('brand_name') in row and pd.notna(row[mapping['brand_name']]):
                aliases.append(str(row[mapping['brand_name']]).strip())
            # 别名列
            alias_cols = mapping.get('aliases', [])
            if isinstance(alias_cols, str):
                alias_cols = [alias_cols]
            for alias_col in alias_cols:
                if alias_col in row and pd.notna(row[alias_col]):
                    alias = str(row[alias_col]).strip()
                    if alias and alias not in aliases:
                        aliases.append(alias)
            for alias in aliases:
                vector = self._get_vector(alias)
                if vector:
                    points.append(PointStruct(id=str(uuid.uuid4()), vector=vector, payload={
                        "standard_brand": str(standard_brand).strip(),
                        "is_standard": 0
                    }))

        return points

    def _product_point_generator(self, df, mapping):
        points = []

        for _, row in df.iterrows():
            aliases_name = row.get(mapping['aliases'])
            if pd.isna(aliases_name) or not str(aliases_name).strip():
                continue
            brand_name = str(row.get(mapping.get('brand_name'), '')).strip()
            combined_text = f"{brand_name} {str(aliases_name).strip()}".strip()
            vector = self._get_vector(combined_text)
            if vector:
                points.append(PointStruct(id=str(uuid.uuid4()), vector=vector, payload={
                    "brand": brand_name,
                    "standard_product": row.get(mapping['product_name'], ""),
                    "is_standard": 0
                }))

        return points

    def load_brand_data(self, csv_path: str, mapping=None):
        mapping = mapping or self.config.brand_column_mapping
        return self._load_data(csv_path, mapping, self.config.brand_collection, self._brand_point_generator)

    def load_product_data(self, csv_path: str, mapping=None):
        mapping = mapping or self.config.product_column_mapping
        return self._load_data(csv_path, mapping, self.config.product_collection, self._product_point_generator)

    def search_brand(self, brand_name: str, threshold=None):
        threshold = threshold or self.config.brand_threshold
        vector = self._get_vector(brand_name.strip())
        if not vector:
            return None, 0.0
        result = self.qdrant_service.search(self.config.brand_collection, vector, 1, threshold)
        if result:
            return result[0].payload["standard_brand"], float(result[0].score)
        return None, 0.0

    def search_product(self, brand_name: str, product_name: str, threshold=None):
        threshold = threshold or self.config.product_threshold
        combined_text = f"{brand_name} {product_name}".strip()
        vector = self._get_vector(combined_text)
        if not vector:
            return None, 0.0
        result = self.qdrant_service.search(self.config.product_collection, vector, 1, threshold)
        if result:
            return result[0].payload["standard_product"], float(result[0].score)
        return None, 0.0

    def standardize(self, input_brand=None, input_product=None):
        start_time = time.time()
        final_brand = input_brand.strip() if input_brand else ""
        final_product = input_product.strip() if input_product else ""
        if input_product:
            input_product = convert_string(input_product)
        process_steps, confidence_scores = [], {}
        if input_brand:
            standard_brand, brand_conf = self.search_brand(input_brand)
            confidence_scores['brand'] = brand_conf
            if standard_brand:
                final_brand = standard_brand
                process_steps.append({"step": "brand_standardization", "input": input_brand, "output": standard_brand,
                                      "confidence": brand_conf, "status": "found"})
                if input_product:
                    standard_product, product_conf = self.search_product(final_brand, input_product)
                    confidence_scores['product'] = product_conf
                    if standard_product:
                        final_product = standard_product
                        process_steps.append(
                            {"step": "product_standardization", "input": f"{final_brand} {input_product}",
                             "output": standard_product, "confidence": product_conf, "status": "found"})
                    else:
                        process_steps.append(
                            {"step": "product_standardization", "input": f"{final_brand} {input_product}",
                             "output": None, "confidence": 0.0, "status": "not_found"})
            else:
                process_steps.append(
                    {"step": "brand_standardization", "input": input_brand, "output": None, "confidence": brand_conf,
                     "status": "not_found"})
        elif input_product:
            standard_product, product_conf = self.search_product("", input_product)
            confidence_scores['product'] = product_conf
            process_steps.append({"step": "product_only_standardization", "input": input_product,
                                  "output": standard_product if standard_product else None,
                                  "confidence": product_conf if standard_product else 0.0,
                                  "status": "found" if standard_product else "not_found"})
        processing_time = time.time() - start_time
        result = StandardizationResult(input_brand, input_product, final_brand, final_product,
                                       f"{final_brand} {final_product}".strip(), process_steps,
                                       datetime.now().isoformat(), processing_time, confidence_scores)
        if self.config.enable_metrics:
            self.metrics.update(any(s["status"] == "found" for s in process_steps), processing_time)
        if any(s["status"] == "not_found" for s in process_steps):
            save_result(result, self.config, self.logger)
        return result

    def batch_standardize(self, data, max_workers=None):
        max_workers = max_workers or self.config.max_workers
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            return list(executor.map(lambda item: self.standardize(*item), data))

    def get_metrics(self):
        return {
            "total_requests": self.metrics.total_requests,
            "successful_matches": self.metrics.successful_matches,
            "failed_matches": self.metrics.failed_matches,
            "success_rate": self.metrics.successful_matches / max(1, self.metrics.total_requests),
            "avg_processing_time": self.metrics.avg_processing_time,
            "cache_size": len(self.vector_cache.cache)
        }

    # 在 standardizer.py 中的 ImprovedBrandProductStandardizer 类里添加

    def add_single_brand_alias(self, alias: str, standard_brand: str):
        """
        添加单条品牌别名到品牌向量库
        :param alias: 品牌别名（如 '北京美中宜和妇儿医院'）
        :param standard_brand: 标准品牌名（如 '美中宜和'）
        """
        if not alias or not standard_brand:
            self.logger.warning("别名或标准品牌名为空，无法添加")
            return False

        alias = str(alias).strip()
        standard_brand = str(standard_brand).strip()

        vector = self._get_vector(alias)
        if not vector:
            self.logger.error(f"生成向量失败: {alias}")
            return False

        point = PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={
                "standard_brand": standard_brand,
                "is_standard": 0
            }
        )

        try:
            self.qdrant_service.batch_upsert(
                self.config.brand_collection, [point], batch_size=1
            )
            self.logger.info(f"成功添加品牌别名: {alias} -> {standard_brand}")
            return True
        except Exception as e:
            self.logger.error(f"添加品牌别名失败: {e}")
            return False

    def add_single_product_alias(self, standard_brand: str, product_alias: str, standard_product: str):
        """
        添加单条产品别名到产品向量库
        :param standard_brand: 标准品牌名
        :param product_alias: 产品别名
        :param standard_product: 标准产品名
        """
        if not standard_brand or not product_alias or not standard_product:
            self.logger.warning("标准品牌名、产品别名或标准产品名为空，无法添加")
            return False

        standard_brand = str(standard_brand).strip()
        product_alias = str(product_alias).strip()
        standard_product = str(standard_product).strip()

        # 组合品牌和产品别名
        combined_text = f"{standard_brand} {product_alias}".strip()
        vector = self._get_vector(combined_text)
        if not vector:
            self.logger.error(f"生成向量失败: {combined_text}")
            return False

        point = PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={
                "brand": standard_brand,
                "standard_product": standard_product,
                "is_standard": 0
            }
        )

        try:
            self.qdrant_service.batch_upsert(
                self.config.product_collection, [point], batch_size=1
            )
            self.logger.info(f"成功添加产品别名: {standard_brand} {product_alias} -> {standard_product}")
            return True
        except Exception as e:
            self.logger.error(f"添加产品别名失败: {e}")
            return False