import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_conn() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL", "postgresql://rag:rag@localhost:5432/rag")
    return psycopg.connect(url)
