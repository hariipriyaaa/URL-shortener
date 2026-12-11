import redis
import pytest
from unittest.mock import MagicMock
import app as url_app


@pytest.fixture
def client(monkeypatch):
    mock_redis = MagicMock()
    monkeypatch.setattr(url_app, "r", mock_redis)

    url_app.app.config["TESTING"] = True

    with url_app.app.test_client() as client:
        yield client, mock_redis


def test_homepage(client):
    response = client[0].get("/")
    assert response.status_code == 200

def test_valid_url_shortening(client):
    test_client, mock_redis = client
    mock_redis.set.return_value = True

    response = test_client.post(
        "/shorten",
        json={"url": "https://example.com"}
    )

    assert response.status_code == 201
    assert "short_url" in response.json

    short_id = response.json["short_url"].rstrip("/").split("/")[-1]

    assert len(short_id) == 6
    assert all(char in url_app.ALPHABET for char in short_id)

    mock_redis.set.assert_called_once_with(
        f"url:{short_id}",
        "https://example.com",
        nx=True,
        ex=url_app.DEFAULT_TTL
    )



@pytest.mark.parametrize("invalid_url", [
    "",
    "ftp://example.com",
    "https://",
    "https://example.com:99999",
    "https://example.com/path with spaces"
])
def test_invalid_url_rejected(client, invalid_url):
    response = client[0].post(
        "/shorten",
        json={"url": invalid_url}
    )

    assert response.status_code == 400


def test_missing_url_rejected(client):
    response = client[0].post("/shorten", json={})
    assert response.status_code == 400


def test_custom_alias_creation(client):
    test_client, mock_redis = client
    mock_redis.set.return_value = True

    response = test_client.post(
        "/shorten/custom",
        json={
            "url": "https://example.com",
            "alias": "my-search"
        }
    )

    assert response.status_code == 201
    assert response.json["short_url"].endswith("/custom/my-search")

    mock_redis.set.assert_called_once_with(
        "custom/my-search",
        "https://example.com",
        nx=True,
        ex=url_app.DEFAULT_TTL
    )


def test_duplicate_custom_alias_rejected(client):
    test_client, mock_redis = client
    mock_redis.set.return_value = False

    response = test_client.post(
        "/shorten/custom",
        json={
            "url": "https://example.com",
            "alias": "my-search"
        }
    )

    assert response.status_code == 409


@pytest.mark.parametrize("invalid_alias", [
    "",
    "ab",
    "my alias",
    "my@alias",
    "a" * 31
])
def test_invalid_custom_alias_rejected(client, invalid_alias):
    response = client[0].post(
        "/shorten/custom",
        json={
            "url": "https://example.com",
            "alias": invalid_alias
        }
    )

    assert response.status_code == 400


def test_custom_alias_redirect(client):
    test_client, mock_redis = client
    mock_redis.get.return_value = "https://example.com"

    response = test_client.get("/custom/my-search")

    assert response.status_code == 302
    assert response.location == "https://example.com"


def test_unknown_custom_alias_returns_404(client):
    test_client, mock_redis = client
    mock_redis.get.return_value = None

    response = test_client.get("/custom/unknown")

    assert response.status_code == 404


def test_random_shortening_handles_redis_failure(client):
    test_client, mock_redis = client

    mock_redis.set.side_effect = url_app.redis.exceptions.ConnectionError(
        "Redis unavailable"
    )

    response = test_client.post(
        "/shorten",
        json={"url": "https://example.com"}
    )

    assert response.status_code == 503
    assert response.json["error"] == "URL storage is temporarily unavailable"


def test_custom_alias_handles_redis_failure(client):
    test_client, mock_redis = client

    mock_redis.set.side_effect = url_app.redis.exceptions.ConnectionError(
        "Redis unavailable"
    )

    response = test_client.post(
        "/shorten/custom",
        json={
            "url": "https://example.com",
            "alias": "my-search"
        }
    )

    assert response.status_code == 503
    assert response.json["error"] == "URL storage is temporarily unavailable"


def test_custom_redirect_handles_redis_failure(client):
    test_client, mock_redis = client

    mock_redis.get.side_effect = url_app.redis.exceptions.ConnectionError(
        "Redis unavailable"
    )

    response = test_client.get("/custom/my-search")

    assert response.status_code == 503
    assert response.json["error"] == "URL storage is temporarily unavailable"


def test_random_redirect_handles_redis_failure(client):
    test_client, mock_redis = client

    mock_redis.get.side_effect = url_app.redis.exceptions.ConnectionError(
        "Redis unavailable"
    )

    response = test_client.get("/www.example.com/abc123")

    assert response.status_code == 503
    assert response.json["error"] == "URL storage is temporarily unavailable"



def test_healthz_returns_200_when_redis_available(client):
    test_client, mock_redis = client
    mock_redis.ping.return_value = True

    response = test_client.get("/healthz")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}
    mock_redis.ping.assert_called_once()


def test_healthz_returns_503_when_redis_unavailable(client):
    test_client, mock_redis = client

    mock_redis.ping.side_effect = url_app.redis.exceptions.ConnectionError(
        "Redis unavailable"
    )

    response = test_client.get("/healthz")

    assert response.status_code == 503
    assert response.json == {"status": "redis unavailable"}



def test_random_shortening_retries_on_collision(client, monkeypatch):
    test_client, mock_redis = client

    generated_chars = iter("abc123xyz789")

    monkeypatch.setattr(
        url_app.secrets,
        "choice",
        lambda alphabet: next(generated_chars)
    )

    mock_redis.set.side_effect = [False, True]

    response = test_client.post(
        "/shorten",
        json={"url": "https://example.com"}
    )

    assert response.status_code == 201
    assert response.json["short_url"].endswith("/xyz789")

    assert mock_redis.set.call_count == 2

    mock_redis.set.assert_any_call(
        "url:abc123",
        "https://example.com",
        nx=True,
        ex=url_app.DEFAULT_TTL
    )

    mock_redis.set.assert_any_call(
        "url:xyz789",
        "https://example.com",
        nx=True,
        ex=url_app.DEFAULT_TTL
    )
