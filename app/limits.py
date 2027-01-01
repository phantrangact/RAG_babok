"""Giới hạn số câu hỏi của mỗi người trong 60 giây gần nhất. Đếm trong bộ nhớ, nên chỉ đúng khi chạy một tiến trình."""
import math
import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, limit: int, window: float = 60, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self.hits: dict[str, deque] = {}
        self.lock = threading.Lock()

    def wait(self, user: str) -> int:
        """0 là được phép. Khác 0 là số giây phải chờ. limit = 0 là tắt giới hạn."""
        if not self.limit:
            return 0
        now = self.clock()
        with self.lock:
            if len(self.hits) > 10000:  # bỏ người đã hết hạn để bộ nhớ không phình
                self.hits = {u: h for u, h in self.hits.items() if h and now - h[-1] < self.window}
            h = self.hits.setdefault(user, deque())
            while h and now - h[0] >= self.window:
                h.popleft()
            if len(h) >= self.limit:
                return max(1, math.ceil(self.window - (now - h[0])))
            h.append(now)
            return 0
