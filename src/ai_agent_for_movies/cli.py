import os
import sqlite3

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from rich.console import Console
from rich.markdown import Markdown

from .api_client import search_movie
from .database import init_db
from .llm_client import ask_llm
from .logic import add_movie, delete_movie, done_movie, get_help, list_movies

console = Console()


class StorageError(Exception):
    """Базовая ошибка хранилища."""


def run() -> None:
    try:
        init_db()
    except sqlite3.DatabaseError as e:
        print(f"Критическая ошибка: не удалось открыть базу данных. {e}")
        print("Проверьте файл movies.db.")
        return  # Завершаем работу функции, программа закроется

    print("Добро пожаловать в ИИ-агент 'Помощник по фильмам'!")
    print(get_help())

    while True:
        try:
            command = input("> ").strip().lower()

            if command == "add":
                title = input("Введите название фильма > ").strip()
                try:
                    add_movie(title)
                    print(f"Фильм '{title}' добавлен.")
                except ValueError as e:
                    print(f"Ошибка: {e}")

            elif command == "list":
                movies = list_movies()
                if not movies:
                    print("Список фильмов пуст.")
                else:
                    print("\nСписок фильмов:")
                    for m in movies:
                        print(f"{m[0]}. {m[1]} [{m[2]}]")
                    print()

            elif command == "done":
                try:
                    movie_id = int(input("Введите ID фильма > "))
                    done_movie(movie_id)
                    print("Статус изменен на 'Просмотрено'.")
                except ValueError as e:
                    print(
                        f"Ошибка: {e}"
                    )  # Ловит и буквы вместо ID, и отрицательные числа
                except IndexError as e:
                    print(f"Ошибка: {e}")  # Ловит несуществующий ID
                except OverflowError:
                    print(
                        "Ошибка: Число слишком большое для базы данных. Введите ID поменьше."
                    )  # Ловит неподходящее значение для базы данных

            elif command == "delete":
                try:
                    movie_id = int(input("Введите ID фильма для удаления > "))
                    delete_movie(movie_id)
                    print(f"Фильм с ID {movie_id} удален.")
                except ValueError as e:
                    print(f"Ошибка: {e}")
                except IndexError as e:
                    print(f"Ошибка: {e}")
                except OverflowError:
                    print("Ошибка: Число слишком большое для базы данных.")

            elif command == "search":
                title = input("Введите название фильма (на английском) > ").strip()
                if not title:
                    print("Ошибка: название фильма не может быть пустым.")
                    continue
                try:
                    with httpx.Client() as client:
                        result = search_movie(client, title)
                    print(f"\n{result['title']} ({result['year']})")
                    print(f"Жанр: {result['genre']}")
                    print(f"Рейтинг IMDb: {result['rating']}\n")
                except TypeError as e:
                    print(f"Ошибка: {e}")
                except ValueError as e:
                    print(f"Ошибка: {e}")
                    if "не найден" in str(e).lower():
                        print(
                            "Совет: попробуйте ввести название фильма на английском языке."
                        )
                except httpx.TimeoutException:
                    print("Ошибка: таймаут при запросе к OMDB API.")
                except httpx.HTTPStatusError as e:
                    print(f"Ошибка: сервер вернул статус {e.response.status_code}.")
                except httpx.RequestError as e:
                    print(f"Ошибка сети: {e}")

            elif command == "chat":
                if not os.getenv("LLM_API_KEY") or not os.getenv("LLM_BASE_URL"):
                    print("Ошибка: не заданы LLM_API_KEY или LLM_BASE_URL (см. .env).")
                    continue
                print("Режим чата с ИИ. /clear — очистить историю, /exit — выход.")
                history = []
                try:
                    with OpenAI(
                        api_key=os.getenv("LLM_API_KEY"),
                        base_url=os.getenv("LLM_BASE_URL"),
                        timeout=60.0,
                    ) as llm_client:
                        # Приветственное сообщение от ИИ (не добавляем в history)
                        try:
                            intro = ask_llm(
                                llm_client,
                                [
                                    {
                                        "role": "user",
                                        "content": "Представься как помощник по фильмам и предложи помочь с выбором. Ответь в 1-2 предложениях.",
                                    }
                                ],
                            )
                            print(f"{intro}\n")
                        except (
                            APIConnectionError,
                            APITimeoutError,
                            APIStatusError,
                        ) as e:
                            print(
                                f"Не удалось получить приветствие от ИИ (проблема с подключением: {e})."
                            )
                            print(
                                "Вы можете попробовать задать вопрос, но ответ может не прийти.\n"
                            )
                        except ValueError:
                            print(
                                "Привет! Я — помощник по фильмам. О чем хочешь узнать?\n"
                            )

                        while True:
                            user_msg = input("Вы > ").strip()
                            if user_msg == "/exit":
                                print("Выход из чата.")
                                break
                            if user_msg == "/clear":
                                history = []
                                print("История чата очищена.")
                                continue
                            if not user_msg:
                                continue

                            history.append({"role": "user", "content": user_msg})
                            try:
                                answer = ask_llm(llm_client, history)
                                # Добавляем пустую строку перед ответом
                                print("\n")
                                console.print(Markdown(answer))
                                print()
                                history.append({"role": "assistant", "content": answer})
                            except (
                                APIConnectionError,
                                APITimeoutError,
                                APIStatusError,
                            ) as e:
                                print(f"Ошибка при обращении к ИИ: {e}")
                                history.pop()
                            except ValueError as e:
                                print(f"Ошибка: {e}")
                                history.pop()
                except KeyboardInterrupt:
                    print("\nВыход из чата.")

            elif command == "help":
                print(get_help())

            elif command == "exit":
                print("До свидания!")
                break

            else:
                # Тоже можно сделать через raise, но проще просто вывести ошибку
                print("Ошибка: Неизвестная команда. Введите 'help' для справки.")

        except KeyboardInterrupt:
            print("\nВыход из программы.")
            break

        except (sqlite3.Error, StorageError) as e:
            # Ловит ошибки базы данных и кастомные ошибки
            print(f"Ошибка работы с хранилищем: {e}")
            print("Программа продолжает работу.")
