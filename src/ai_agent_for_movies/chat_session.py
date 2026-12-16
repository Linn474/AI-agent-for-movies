from .llm_client import SYSTEM_PROMPT


class ChatSession:
    """Управляет историей диалога отдельно от консоли."""

    def __init__(self):
        self._history: list[
            dict
        ] = []  # только user/assistant, system добавляется динамически

    def clear(self):
        """Очистить историю (аналог /clear)."""
        self._history = []

    def add_user_message(self, content: str):
        """Добавить реплику пользователя."""
        self._history.append({"role": "user", "content": content})

    def add_assistant_message(self, content: str):
        """Добавить ответ ассистента после успешного запроса."""
        self._history.append({"role": "assistant", "content": content})

    def rollback_last_user(self):
        """Откатить последнюю реплику user при ошибке запроса."""
        if self._history and self._history[-1]["role"] == "user":
            self._history.pop()

    def get_messages(self) -> list[dict]:
        """Вернуть system + историю для отправки в LLM."""
        return [{"role": "system", "content": SYSTEM_PROMPT}] + self._history
