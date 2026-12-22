from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core import ratelimit
from app.core.ratelimit import RateLimiter
from app.services import cache as cache_module
from app.services.cache import TTLCache


def fake_request(host="1.1.1.1", forwarded=None):
    headers = {"x-forwarded-for": forwarded} if forwarded else {}
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


# ---- الكاش ----
def test_cache_expires(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(cache_module.time, "monotonic", lambda: now[0])
    cache = TTLCache(max_items=10, ttl_seconds=60)
    cache.set("a", 1)
    assert cache.get("a") == 1
    now[0] += 61
    assert cache.get("a") is None


def test_cache_evicts_least_recently_used():
    cache = TTLCache(max_items=2, ttl_seconds=60)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.get("a")          # a صار الأحدث استخدامًا
    cache.set("c", 3)       # يُحذف b
    assert cache.get("b") is None and cache.get("a") == 1 and cache.get("c") == 3


def test_cache_disabled_when_ttl_is_zero():
    cache = TTLCache(max_items=10, ttl_seconds=0)
    cache.set("a", 1)
    assert cache.get("a") is None


# ---- حد الطلبات ----
def test_rate_limit_blocks_after_limit_with_retry_after():
    limiter = RateLimiter(limit=2, window_seconds=60)
    limiter(fake_request())
    limiter(fake_request())
    with pytest.raises(HTTPException) as exc:
        limiter(fake_request())
    assert exc.value.status_code == 429
    assert int(exc.value.headers["Retry-After"]) >= 1


def test_rate_limit_is_per_ip():
    limiter = RateLimiter(limit=1, window_seconds=60)
    limiter(fake_request("1.1.1.1"))
    limiter(fake_request("2.2.2.2"))   # لا يرمي استثناء


def test_rate_limit_zero_means_disabled():
    limiter = RateLimiter(limit=0)
    for _ in range(100):
        limiter(fake_request())


def test_trust_proxy_uses_last_forwarded_address(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", True)
    request = fake_request("10.0.0.1", forwarded="spoofed, 9.9.9.9")
    assert ratelimit.client_ip(request) == "9.9.9.9"
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", False)
    assert ratelimit.client_ip(request) == "10.0.0.1"