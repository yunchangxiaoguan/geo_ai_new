from dataclasses import dataclass
from typing import Optional, List, Dict
import threading


@dataclass
class StandardizationResult:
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


class VectorCache:
    def __init__(self, max_size: int = 1000):
        self.cache = {}
        self.max_size = max_size
        self.lock = threading.Lock()

    def get(self, text: str):
        with self.lock:
            return self.cache.get(text)

    def set(self, text: str, vector: List[float]):
        with self.lock:
            if len(self.cache) >= self.max_size:
                oldest_key = next(iter(self.cache))
                del self.cache[oldest_key]
            self.cache[text] = vector