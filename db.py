"""Подключение к PostgreSQL и инициализация схемы."""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv()
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection(test: bool = False) -> psycopg.Connection:
    """Создаёт подключение к основной или тестовой базе.

    Args:
        test: если True, подключается к базе DB_TEST_NAME.

    Returns:
        Открытое подключение psycopg.
    """
    name = os.getenv("DB_TEST_NAME" if test else "DB_NAME")
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"),
        dbname=name,
    )


def init_schema(conn: psycopg.Connection) -> None:
    """Выполняет schema.sql и создаёт таблицы, если их нет.

    Args:
        conn: открытое подключение к БД.
    """
    with conn.cursor() as cur:
        cur.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()