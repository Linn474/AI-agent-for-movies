from unittest.mock import Mock

import pytest

from src.ai_agent_for_movies.llm_client import SYSTEM_PROMPT, ask_llm


@pytest.fixture(autouse=True)
def set_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test_key")
    monkeypatch.setenv("LLM_MODEL", "test_model")
    monkeypatch.setenv("LLM_BASE_URL", "https://test.api/v1")


def test_ask_llm_success():
    client = Mock()
    response_mock = Mock()
    response_mock.choices = [Mock()]
    response_mock.choices[0].message.content = "Ответ от LLM"
    client.chat.completions.create.return_value = response_mock

    history = [{"role": "user", "content": "Привет"}]
    result = ask_llm(client, history)

    assert result == "Ответ от LLM"
    # Проверяем, что в запрос ушел системный промпт + история
    client.chat.completions.create.assert_called_once_with(
        model="test_model",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Привет"},
        ],
    )


def test_ask_llm_missing_env(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    client = Mock()
    with pytest.raises(ValueError, match="Не установлены переменные"):
        ask_llm(client, [])


def test_ask_llm_no_content():
    client = Mock()
    response_mock = Mock()
    response_mock.choices = []
    client.chat.completions.create.return_value = response_mock
    with pytest.raises(ValueError, match="без текста"):
        ask_llm(client, [])
