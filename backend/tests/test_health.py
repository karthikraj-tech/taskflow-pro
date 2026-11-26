def test_health_endpoint_returns_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_unknown_api_route_returns_json_404_without_traceback(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    data = response.get_json()
    assert "error" in data
    assert data["error"]["code"] == "NOT_FOUND"
    assert "Traceback" not in response.get_data(as_text=True)
