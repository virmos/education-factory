from khtn.api import algorithm_lab
from .conftest import login


def test_live_demo_auth_bounds_and_nonproduction(pg_app, monkeypatch):
    client, app, _ = pg_app
    calls = []
    monkeypatch.setattr(
        algorithm_lab.live_retriever,
        "search",
        lambda text: calls.append(text) or {"mode": "LIVE_EXPERIMENTAL", "answer": None},
    )
    client.headers["Origin"] = "http://127.0.0.1:8872"
    assert client.post("/api/v1/demo/retrieve", json={"text": "áp suất chất lỏng"}).status_code == 401
    login(client)
    assert client.post("/api/v1/demo/retrieve", json={"text": "x" * 501}).status_code == 422
    assert client.post("/api/v1/demo/retrieve", json={"text": "     "}).status_code == 422
    response = client.post("/api/v1/demo/retrieve", json={"text": "  áp suất chất lỏng  "})
    assert response.json()["answer"] is None and calls == ["áp suất chất lỏng"]
    app.state.settings.mode = "production"
    try:
        assert client.post("/api/v1/demo/retrieve", json={"text": "áp suất chất lỏng"}).status_code == 404
    finally:
        app.state.settings.mode = "synthetic"
