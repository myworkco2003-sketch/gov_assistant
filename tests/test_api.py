from app.api import chat as api_chat
from tests.conftest import hit


def test_health_and_widget_are_served(client):
    assert client.get("/health").json() == {"status": "healthy"}
    response = client.get("/widget/assistant.js")
    assert response.status_code == 200
    assert "gva-root" in response.text


def test_services_list_and_sections(client):
    services = client.get("/api/services").json()
    assert services and {"id", "name", "kind"} <= set(services[0])
    ok = client.get("/api/services/0/sections/description")
    assert ok.status_code == 200 and ok.json()["mode"] == "direct"
    assert client.get("/api/services/999999/sections/fees").status_code == 404
    assert client.get("/api/services/0/sections/nonsense").status_code == 404


def test_chat_request_validation(client):
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "س" * 501}).status_code == 422
    assert client.post("/api/chat", json={}).status_code == 422


def test_chat_answers_and_ignores_legacy_history_field(client, svc):
    svc.fake.results = [hit("محلولة", "description", 0.30)]
    response = client.post("/api/chat", json={"message": "محلولة", "history": [{"role": "user", "content": "x"}]})
    assert response.status_code == 200
    assert response.json()["mode"] == "direct"


def test_chat_returns_503_when_embedding_backend_fails(client, svc, monkeypatch):
    async def boom(*args, **kwargs):
        raise RuntimeError("embedding backend unavailable")
    monkeypatch.setattr(svc.embedding, "embed", boom)
    response = client.post("/api/chat", json={"message": "سؤال جديد تماماً"})
    assert response.status_code == 503


def test_chat_rate_limit_returns_429(client, svc, monkeypatch):
    monkeypatch.setattr(api_chat.chat_limiter, "limit", 2)
    svc.fake.results = []
    codes = [client.post("/api/chat", json={"message": f"سؤال جديد {i}"}).status_code for i in range(4)]
    assert codes[:2] == [200, 200] and codes[2:] == [429, 429]
    assert "retry-after" in client.post("/api/chat", json={"message": "x"}).headers
