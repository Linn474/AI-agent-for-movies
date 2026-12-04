from dotenv import load_dotenv  # добавлено для удобства, чтобы каждый раз не вызывать

from .cli import run

if __name__ == "__main__":
    load_dotenv()
    run()
