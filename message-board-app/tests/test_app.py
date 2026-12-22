import app as app_module


def test_health():
    client = app_module.app.test_client()
    assert client.get("/health").status_code == 200


def test_metrics_exposed():
    client = app_module.app.test_client()
    client.get("/health")
    assert b"http_requests_total" in client.get("/metrics").data


def test_ready_fails_without_db(monkeypatch):
    def boom():
        raise RuntimeError("no db")
    monkeypatch.setattr(app_module, "get_conn", boom)
    assert app_module.app.test_client().get("/ready").status_code == 503