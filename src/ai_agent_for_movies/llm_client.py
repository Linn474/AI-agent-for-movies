import os

from openai import OpenAI

SYSTEM_PROMPT = (
    "Ты — ИИ-агент «Помощник по фильмам». Ты помогаешь пользователю "
    "выбирать фильмы, рассказываешь о них, рекомендуешь похожие. "
    "Отвечай кратко и по делу."
)


def ask_llm(client: OpenAI, messages: list) -> str:
    """Отправляет историю в LLM через Groq SDK и возвращает ответ."""
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL")
    model = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

    if not api_key or not base_url or not model:
        raise ValueError(
            "Не установлены переменные LLM_API_KEY, LLM_MODEL или LLM_BASE_URL"
        )

    # Формируем сообщения: системный промпт + история
    full_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages

    # Используем SDK, а не сырой httpx
    response = client.chat.completions.create(
        model=model,
        messages=full_messages,
    )

    content = response.choices[0].message.content if response.choices else None
    if not content or not content.strip():
        raise ValueError("Модель вернула ответ без пригодного для вывода текста")

    return content
