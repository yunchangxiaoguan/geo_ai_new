from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class StandardizationConfig:
    """标准化配置类"""
    # Qdrant配置
    qdrant_host: str = "192.168.67.131"
    qdrant_port: int = 6333
    brand_collection: str = "brand_aliases_test"
    product_collection: str = "product_aliases_test"

    # Doris配置
    doris_host: str = "192.168.67.140"
    doris_port: int = 9030
    user: str = "data_product"
    passwd: str = "data_product@create"
    database: str = "mf_data_product_test"

    # 模型配置
    vector_api_url: str = "http://intrest.llm.mediaforce.cn/llm/getTextEmbed"
    model_cache_size: int = 1000

    # 匹配阈值
    brand_threshold: float = 0.6
    product_threshold: float = 0.85

    # 文件配置
    output_format: str = "jsonl"
    output_file: str = "standardization_results"
    backup_enabled: bool = True
    max_file_size_mb: int = 100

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
                'aliases': [
                    f'别名{i}' for i in range(1, 31)
                ]
            }
        if self.product_column_mapping is None:
            self.product_column_mapping = {
                'product_name': 'standard_name',
                'aliases': 'aliases',
                'brand_name': 'brand'
            }