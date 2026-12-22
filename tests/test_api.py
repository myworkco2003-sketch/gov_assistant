import asyncio

from app.api import chat as api_chat
from app.main import RequestSecurityMiddleware
from tests.conftest import hit


def test_health_and_widget_are_served(client):
    assert client.get("/health").json() == {"status": "healthy"}
    response = client.get("/widget/assistant.js")
    assert response.status_code == 200
    assert "gva-root" in response.text

    demo = client.get("/widget/demo.html")
    assert demo.status_code == 200
    assert "/widget/assistant.js" in demo.text


def test_services_list_and_sections(client):
    services = client.get("/api/services").json()
    assert services and {"id", "name", "kind"} <= set(services[0])
    ok = client.get("/api/services/0/sections/description")
    assert ok.status_code == 200 and ok.json()["mode"] == "direct"
    assert client.get("/api/services/999999/sections/fees").status_code == 404
    assert client.get("/api/services/0/sections/nonsense").status_code == 404


def test_chat_request_validation(client):
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "   "}).status_code == 422
    assert client.post("/api/chat", json={"message": "س" * 501}).status_code == 422
    assert client.post("/api/chat", json={}).status_code == 422
    assert client.post("/api/chat", json={"message": 123}).status_code == 422


def test_chat_trims_message_before_processing(client, svc):
    svc.fake.results = [hit("محلولة", "description", 0.30)]
    response = client.post("/api/chat", json={"message": "  محلولة  "})
    assert response.status_code == 200
    assert response.json()["mode"] == "direct"


def test_chat_rejects_unknown_fields(client):
    response = client.post("/api/chat", json={"message": "مرحبا", "admin": True})
    assert response.status_code == 422

    legacy = client.post(
        "/api/chat",
        json={"message": "مرحبا", "history": [{"role": "user", "content": "x"}]},
    )
    assert legacy.status_code == 422


def test_chat_returns_503_without_leaking_backend_error_and_recovers(
    client, svc, monkeypatch
):
    async def boom(*args, **kwargs):
        raise RuntimeError("ollama down: internal-secret-detail")

    monkeypatch.setattr(svc.ollama, "embed", boom)

    failed = client.post(
        "/api/chat",
        json={"message": "سؤال جديد تماماً عن تعطل الخدمة"},
    )

    assert failed.status_code == 503
    assert "ollama down" not in failed.text
    assert "internal-secret-detail" not in failed.text
    assert "RuntimeError" not in failed.text

    async def recovered(texts):
        return [[0.1] * 1024 for _ in texts]

    monkeypatch.setattr(svc.ollama, "embed", recovered)
    svc.fake.results = []

    recovered_response = client.post(
        "/api/chat",
        json={"message": "سؤال مختلف بعد عودة الخدمة"},
    )

    assert recovered_response.status_code == 200


def test_chat_rate_limit_returns_429(client, svc, monkeypatch):
    monkeypatch.setattr(api_chat.chat_limiter, "limit", 2)
    svc.fake.results = []
    codes = [client.post("/api/chat", json={"message": f"سؤال {i}"}).status_code for i in range(4)]
    assert codes[:2] == [200, 200] and codes[2:] == [429, 429]
    assert "retry-after" in client.post("/api/chat", json={"message": "x"}).headers



def test_security_headers_are_added_to_api_and_widget(client):
    health = client.get("/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert health.headers["x-frame-options"] == "DENY"

    api = client.get("/api/services")
    assert api.status_code == 200
    assert api.headers["x-content-type-options"] == "nosniff"

    widget = client.get("/widget/demo.html")
    assert widget.status_code == 200
    # Cross-origin sites must remain able to embed the widget.
    assert "x-frame-options" not in widget.headers


def test_api_request_body_limit_rejects_oversized_content_length(client):
    response = client.post(
        "/api/chat",
        content=b'{"message":"x"}',
        headers={"content-type": "application/json", "content-length": "16385"},
    )
    assert response.status_code == 413
    assert response.json() == {"detail": "Request body too large"}
    assert response.headers["x-content-type-options"] == "nosniff"



def test_api_body_limit_enforces_streamed_size_without_content_length():
    async def run():
        received = [
            {"type": "http.request", "body": b"123456", "more_body": True},
            {"type": "http.request", "body": b"78901", "more_body": False},
        ]
        sent = []

        async def receive():
            return received.pop(0)

        async def send(message):
            sent.append(message)

        async def app(scope, receive, send):
            raise AssertionError("Oversized request must not reach the application")

        middleware = RequestSecurityMiddleware(app, max_body_bytes=10)
        await middleware(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/chat",
                "headers": [(b"content-type", b"application/json")],
            },
            receive,
            send,
        )
        assert sent[0]["status"] == 413
        assert sent[1]["body"] == b'{"detail":"Request body too large"}'

    asyncio.run(run())
