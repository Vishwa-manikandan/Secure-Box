def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Securebox API Active"}


def test_health(client):
    assert client.get("/health").json() == {"status": "healthy"}


def test_only_the_frontend_may_call_from_a_browser(client):
    def allowed(origin):
        return client.get("/health", headers={"Origin": origin}).headers.get("access-control-allow-origin")

    assert allowed("http://localhost:3000") == "http://localhost:3000"
    assert allowed("https://elsewhere.test") is None
