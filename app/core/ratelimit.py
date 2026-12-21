import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import TRUST_PROXY


def client_ip(request: Request) -> str:
    """عنوان العميل. خلف proxy موثوق نأخذ آخر عنوان أضافه الـ proxy (يصعب تزويره)."""
    if TRUST_PROXY:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


class RateLimiter:
    """حد طلبات لكل عنوان IP بنافذة زمنية منزلقة (في ذاكرة العملية)."""

    def __init__(self, limit: int, window_seconds: int = 60):
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)
        self._last_cleanup = time.monotonic()

    def __call__(self, request: Request) -> None:
        if self.limit <= 0:
            return

        now = time.monotonic()
        ip = client_ip(request)
        hits = self._hits[ip]

        while hits and now - hits[0] > self.window:
            hits.popleft()

        if len(hits) >= self.limit:
            retry_after = max(1, int(self.window - (now - hits[0])))
            raise HTTPException(
                status_code=429,
                detail="عدد الطلبات كبير، يرجى المحاولة بعد قليل.",
                headers={"Retry-After": str(retry_after)},
            )

        hits.append(now)
        self._cleanup(now)

    def _cleanup(self, now: float) -> None:
        # تنظيف العناوين القديمة كل دقيقة حتى لا تكبر الذاكرة
        if now - self._last_cleanup < self.window:
            return
        self._last_cleanup = now
        for ip in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
            del self._hits[ip]