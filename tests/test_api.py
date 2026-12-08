import httpx
import pytest

from src.ai_agent_for_movies.api_client import search_movie


@pytest.fixture(autouse=True)
def set_api_key(monkeypatch):
    """Устанавливаем тестовый API-ключ для всех тестов."""
    monkeypatch.setenv("OMDB_API_KEY", "test_key")


def make_client(handler):
    """Создаёт httpx.Client с подменённым транспортом."""
    return httpx.Client(transport=httpx.MockTransport(handler), timeout=10.0)


def test_success_checks_request_and_response():
    """Успешный запрос: проверяем метод, URL, параметры и результат."""

    def handler(request: httpx.Request) -> httpx.Response:
        # Строгая проверка URL (схема, хост, путь)
        assert request.method == "GET"
        assert request.url.scheme == "https"
        assert request.url.host == "www.omdbapi.com"
        assert request.url.path == "/"

        # Проверка параметров
        assert request.url.params["t"] == "Inception"
        assert request.url.params["apikey"] == "test_key"

        return httpx.Response(
            200,
            json={
                "Response": "True",
                "Title": "Inception",
                "Year": "2010",
                "Genre": "Action, Adventure, Sci-Fi",
                "imdbRating": "8.8",
            },
        )

    result = search_movie(make_client(handler), "Inception")
    assert result["title"] == "Inception"
    assert result["year"] == "2010"
    assert result["genre"] == "Action, Adventure, Sci-Fi"
    assert result["rating"] == "8.8"


def test_movie_not_found():
    """API вернул Response: False — фильм не найден."""

    def handler(request):
        return httpx.Response(
            200,
            json={"Response": "False", "Error": "Movie not found!"},
        )

    with pytest.raises(ValueError, match="Фильм 'Unknown' не найден"):
        search_movie(make_client(handler), "Unknown")


def test_timeout():
    """Таймаут — сервер не ответил вовремя."""

    def handler(request):
        raise httpx.ConnectTimeout("timed out", request=request)

    with pytest.raises(httpx.ConnectTimeout):
        search_movie(make_client(handler), "Inception")


def test_http_error_status():
    """Ошибочный HTTP-статус (500)."""

    def handler(request):
        return httpx.Response(500, text="Internal Server Error")

    with pytest.raises(httpx.HTTPStatusError):
        search_movie(make_client(handler), "Inception")


def test_malformed_json():
    """Сервер вернул не JSON, а текст."""

    def handler(request):
        return httpx.Response(200, text="This is not JSON")

    with pytest.raises(ValueError, match="API вернул некорректный JSON"):
        search_movie(make_client(handler), "Inception")


def test_missing_required_fields():
    """Ответ без обязательных полей Title и Year."""

    def handler(request):
        return httpx.Response(
            200,
            json={"Response": "True", "unexpected": "data"},
        )

    with pytest.raises(ValueError, match="некорректными типами обязательных полей"):
        search_movie(make_client(handler), "Inception")


def test_missing_api_key(monkeypatch):
    """Переменная OMDB_API_KEY не установлена."""
    monkeypatch.delenv("OMDB_API_KEY", raising=False)

    def handler(request):
        return httpx.Response(200, json={})

    with pytest.raises(ValueError, match="OMDB_API_KEY не установлена"):
        search_movie(make_client(handler), "Inception")


def test_response_is_array():
    """API вернул массив вместо объекта."""

    def handler(request):
        return httpx.Response(200, json=[])

    with pytest.raises(TypeError, match="ожидался словарь"):
        search_movie(make_client(handler), "Inception")


def test_null_required_fields():
    """Обязательные поля есть, но значения null."""

    def handler(request):
        return httpx.Response(
            200,
            json={"Response": "True", "Title": None, "Year": None},
        )

    with pytest.raises(ValueError, match="некорректными типами обязательных полей"):
        search_movie(make_client(handler), "Inception")


def test_invalid_field_types():
    """Ответ, где Title и Year — не строки, а словарь и список."""

    def handler(request):
        return httpx.Response(
            200,
            json={"Response": "True", "Title": {"unexpected": "value"}, "Year": [1977]},
        )

    with pytest.raises(ValueError, match="некорректными типами обязательных полей"):
        search_movie(make_client(handler), "Inception")
