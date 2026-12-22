from fastapi import Request

from app.core import ratelimit


def make_request(headers=None, client=("192.0.2.25", 12345)):
    return Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/",
            "raw_path": b"/",
            "query_string": b"",
            "headers": [
                (key.lower().encode("latin-1"), value.encode("latin-1"))
                for key, value in (headers or {}).items()
            ],
            "client": client,
            "server": ("testserver", 80),
        }
    )


def test_client_ip_ignores_forwarded_header_when_proxy_trust_is_disabled(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", False)
    request = make_request(
        {"x-forwarded-for": "198.51.100.10, 203.0.113.7"}
    )

    assert ratelimit.client_ip(request) == "192.0.2.25"


def test_client_ip_uses_rightmost_valid_forwarded_ip_when_proxy_is_trusted(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", True)
    request = make_request(
        {"x-forwarded-for": "198.51.100.10, 203.0.113.7"}
    )

    assert ratelimit.client_ip(request) == "203.0.113.7"


def test_client_ip_falls_back_to_remote_ip_for_malformed_forwarded_header(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", True)
    request = make_request({"x-forwarded-for": "198.51.100.10, "})

    assert ratelimit.client_ip(request) == "198.51.100.10"


def test_client_ip_falls_back_when_forwarded_header_has_no_valid_ip(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUST_PROXY", True)
    request = make_request({"x-forwarded-for": "not-an-ip, also-not-an-ip"})

    assert ratelimit.client_ip(request) == "192.0.2.25"
