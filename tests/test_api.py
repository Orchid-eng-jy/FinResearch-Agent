from fastapi.testclient import TestClient

from backend.main import app


def test_api(tmp_path, monkeypatch):
    monkeypatch.setenv("FIN_DB", str(tmp_path / "data.db"))
    client = TestClient(app)
    assert client.get("/health").is_success
    assert client.get("/memory").status_code == 401
    client.headers["Authorization"] = "Bearer " + "a" * 32
    assert client.put("/memory", json=dict(key="focus", value="现金流")).is_success
    assert client.post("/research", json=dict(question="token=private")).status_code == 422
    a = client.post("/research", json=dict(question="分析苹果", llm=False)).json()
    assert a["verified"] and a["focus"] == "现金流"
    b = client.post("/research", json=dict(question="它的波动率呢", llm=False)).json()
    assert b["symbol"] == "AAPL" and b["intent"] == "query"
    assert len(client.get("/memory").json()["turns"]) == 2
    assert (
        client.get(
            "/history/" + b["run_id"], headers={"Authorization": "Bearer " + "b" * 32}
        ).status_code
        == 404
    )
    client.delete("/sessions/default")
    assert client.get("/memory").json()["history"] == []
