"""Общие фикстуры тестов."""
import pytest

import db


def _clear(connection) -> None:
    """Очищает таблицы тестовой базы."""
    with connection.cursor() as cur:
        cur.execute("TRUNCATE habits RESTART IDENTITY CASCADE")
    connection.commit()


@pytest.fixture
def conn():
    """Подключение к тестовой БД; до и после теста таблицы очищаются."""
    connection = db.get_connection(test=True)
    db.init_schema(connection)
    _clear(connection)
    yield connection
    connection.rollback()
    _clear(connection)
    connection.close()