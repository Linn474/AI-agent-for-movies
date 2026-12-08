import json
import os

import httpx


def search_movie(client: httpx.Client, title: str) -> dict:
    """Получает информацию о фильме через OMDB API.

    Args:
        client: HTTP-клиент (создаётся в CLI, подменяется в тестах).
        title: Название фильма для поиска.

    Returns:
        Словарь с полями title, year, genre, rating.

    Raises:
        ValueError: Если нет API-ключа, фильм не найден или ответ без нужных полей.
        httpx.TimeoutException: Если сервер не ответил вовремя.
        httpx.HTTPStatusError: Если сервер вернул ошибочный статус.
        httpx.RequestError: При сетевых проблемах.
    """
    # Загружаем ключ ВНУТРИ функции, а не на уровне модуля
    api_key = os.getenv("OMDB_API_KEY")
    if not api_key:
        raise ValueError("Переменная окружения OMDB_API_KEY не установлена")

    # Делаем GET-запрос по HTTPS
    response = client.get(
        "https://www.omdbapi.com/",
        params={"apikey": api_key, "t": title},
        timeout=10.0,
    )

    # Проверяем HTTP-статус ДО разбора JSON
    response.raise_for_status()

    # Разбираем JSON
    try:
        data = response.json()
    except json.JSONDecodeError:
        raise ValueError("API вернул некорректный JSON")

    # 1. Проверяем, что ответ — это словарь (а не список [])
    if not isinstance(data, dict):
        raise TypeError("API вернул некорректный формат данных (ожидался словарь)")

    # 2. Проверяем, что API нашёл фильм
    if data.get("Response") == "False":
        raise ValueError(
            f"Фильм '{title}' не найден: {data.get('Error', 'Неизвестная ошибка')}"
        )

    # 3. Проверяем обязательные поля и их значения (должны быть непустыми строками)
    title_value = data.get("Title")
    year_value = data.get("Year")

    if (
        not isinstance(title_value, str)
        or not isinstance(year_value, str)
        or not title_value.strip()
        or not year_value.strip()
    ):
        raise ValueError(
            "API вернул ответ с некорректными типами обязательных полей (Title, Year)"
        )

    return {
        "title": data["Title"],
        "year": data["Year"],
        "genre": data.get("Genre") or "Неизвестно",
        "rating": data.get("imdbRating") or "Нет рейтинга",
    }
