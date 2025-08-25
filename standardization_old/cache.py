import threading
from typing import Optional, List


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
                oldest_key = next(iter(self.cache))
                del self.cache[oldest_key]
            self.cache[text] = vector

    def clear(self):
        with self.lock:
            self.cache.clear()