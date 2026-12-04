import sqlite3

import httpx

from .api_client import search_movie
from .database import init_db
from .logic import add_movie, delete_movie, done_movie, get_help, list_movies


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
                except ValueError as e:
                    print(f"Ошибка: {e}")
                except TypeError as e:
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
