import ipaddress
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import TRUST_PROXY


def client_ip(request: Request) -> str:
    """Resolve the client IP, trusting X-Forwarded-For only behind a trusted proxy."""
    remote_ip = request.client.host if request.client else "unknown"

    if TRUST_PROXY:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            # Proxies append the connecting peer to the right-hand side.
            # Ignore malformed/empty values instead of collapsing clients into one bucket.
            for candidate in reversed(forwarded.split(",")):
                candidate = candidate.strip()
                if not candidate:
                    continue
                try:
                    return str(ipaddress.ip_address(candidate))
                except ValueError:
                    continue

    return remote_ip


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
