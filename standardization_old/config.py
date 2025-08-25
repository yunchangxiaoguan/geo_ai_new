from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class StandardizationConfig:
    """标准化配置类"""
    # Qdrant配置
    qdrant_host: str = "192.168.67.131"
    qdrant_port: int = 6333
    brand_collection: str = "brand_aliases"
    product_collection: str = "brand_products"
    vector_size: int = 768

    # 模型配置
    model_name: str = "http://intrest.llm.mediaforce.cn/llm/getTextEmbed"
    model_cache_size: int = 1000

    # 匹配阈值
    brand_threshold: float = 0.85
    product_threshold: float = 0.85

    # 文件配置
    output_format: str = "jsonl"  # jsonl, csv, json
    output_file: str = "standardization_results"
    backup_enabled: bool = True
    max_file_size_mb: int = 100

    # CSV列名映射配置
    brand_column_mapping: Optional[Dict[str, str]] = None
    product_column_mapping: Optional[Dict[str, str]] = None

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
                'aliases': ['别称1', '别称2', '别称3', '别称4',
                            '别称5', '别称6', '别称7', '别称8',
                            '别称9', '别称10', '别称11']
            }

        if self.product_column_mapping is None:
            self.product_column_mapping = {
                'product_name': 'standard_name',
                'aliases': 'aliases',
                'brand_name': 'brand'
            }