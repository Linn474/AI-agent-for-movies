from .cli import run
from dotenv import load_dotenv #добавлено для удобства, чтобы каждый раз не вызывать

if __name__ == "__main__":
    load_dotenv()
    run()
