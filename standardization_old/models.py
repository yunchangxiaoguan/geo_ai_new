from dataclasses import dataclass
from typing import Optional, List, Dict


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

    def update(self, success: bool, processing_time: float):
        self.total_requests += 1
        if success:
            self.successful_matches += 1
        else:
            self.failed_matches += 1

        self.avg_processing_time = (
            (self.avg_processing_time * (self.total_requests - 1) + processing_time)
            / self.total_requests
        )