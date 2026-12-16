from unittest.mock import Mock

import pytest
from openai import APIConnectionError

from src.ai_agent_for_movies.chat_session import ChatSession
from src.ai_agent_for_movies.llm_client import SYSTEM_PROMPT, ask_llm


@pytest.fixture(autouse=True)
def set_env(monkeypatch):
    # Тестовые ENV для всех тестов — monkeypatch откатит сам
    monkeypatch.setenv("LLM_API_KEY", "test_key")
    monkeypatch.setenv("LLM_MODEL", "test_model")
    monkeypatch.setenv("LLM_BASE_URL", "https://test.api/v1")


def make_response(content):
    # Хелпер: собирает мок-ответ модели с нужным текстом
    response_mock = Mock()
    response_mock.choices = [Mock()]
    response_mock.choices[0].message.content = content
    return response_mock


def test_ask_llm_success():
    """Успешный запрос: проверяем ответ и состав messages."""
    client = Mock()
    client.chat.completions.create.return_value = make_response("Ответ от LLM")

    history = [{"role": "user", "content": "Привет"}]
    result = ask_llm(client, history)

    assert result == "Ответ от LLM"
    # Проверяем, что ушёл system + history
    client.chat.completions.create.assert_called_once_with(
        model="test_model",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Привет"},
        ],
    )


def test_ask_llm_missing_env(monkeypatch):
    """Нет LLM_API_KEY — должно упасть с ValueError."""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    client = Mock()
    with pytest.raises(ValueError, match="Не установлены переменные"):
        ask_llm(client, [])


def test_ask_llm_no_content():
    """Пустой список choices — модель не вернула текст."""
    client = Mock()
    response_mock = Mock()
    response_mock.choices = []
    client.chat.completions.create.return_value = response_mock
    with pytest.raises(ValueError, match="без пригодного для вывода текста"):
        ask_llm(client, [])


def test_ask_llm_whitespace_only():
    """Ответ из пробелов тоже считаем непригодным."""
    client = Mock()
    client.chat.completions.create.return_value = make_response("   ")
    with pytest.raises(ValueError, match="без пригодного для вывода"):
        ask_llm(client, [])


def test_second_request_includes_history():
    """Второй запрос: system + user + assistant + новый user."""
    client = Mock()
    client.chat.completions.create.return_value = make_response("Первый ответ")

    session = ChatSession()
    session.add_user_message("Привет")
    ask_llm(client, session.get_messages())
    session.add_assistant_message("Первый ответ")

    # Второй запрос с новой репликой
    client.chat.completions.create.return_value = make_response("Второй ответ")
    session.add_user_message("Ещё вопрос")
    ask_llm(client, session.get_messages())

    # Проверяем именно второй вызов
    second_call = client.chat.completions.create.call_args_list[1]
    assert second_call.kwargs["messages"] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Привет"},
        {"role": "assistant", "content": "Первый ответ"},
        {"role": "user", "content": "Ещё вопрос"},
    ]


def test_clear_resets_history():
    """После /clear в запросе только system + новая user."""
    client = Mock()
    client.chat.completions.create.return_value = make_response("Ответ")

    session = ChatSession()
    session.add_user_message("Старый вопрос")
    session.add_assistant_message("Старый ответ")
    session.clear()  # имитируем /clear
    session.add_user_message("Новый вопрос")
    ask_llm(client, session.get_messages())

    call = client.chat.completions.create.call_args
    assert call.kwargs["messages"] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Новый вопрос"},
    ]


def test_rollback_after_error():
    """После сбоя неудачная пара не попадает в следующий запрос."""
    import httpx  # ← нужен для создания реального request

    client = Mock()
    client.chat.completions.create.return_value = make_response("Успешный ответ")

    session = ChatSession()
    session.add_user_message("Первый вопрос")
    ask_llm(client, session.get_messages())
    session.add_assistant_message("Успешный ответ")

    # Имитируем сбой сети — request должен быть реальным httpx.Request
    client.chat.completions.create.side_effect = APIConnectionError(
        request=httpx.Request("GET", "https://test.api/v1")
    )
    session.add_user_message("Вопрос, который упадёт")
    try:
        ask_llm(client, session.get_messages())
    except APIConnectionError:
        session.rollback_last_user()  # откатываем неудачный вопрос

    # Новый успешный запрос
    client.chat.completions.create.side_effect = None
    client.chat.completions.create.return_value = make_response("Новый ответ")
    session.add_user_message("Новый вопрос")
    ask_llm(client, session.get_messages())

    last_call = client.chat.completions.create.call_args
    assert last_call.kwargs["messages"] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Первый вопрос"},
        {"role": "assistant", "content": "Успешный ответ"},
        {"role": "user", "content": "Новый вопрос"},
    ]
