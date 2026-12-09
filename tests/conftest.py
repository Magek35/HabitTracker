"""Общие фикстуры тестов."""
import pytest

import db


@pytest.fixture
def conn():
    """Подключение к тестовой БД; после теста изменения откатываются."""
    connection = db.get_connection(test=True)
    db.init_schema(connection)
    yield connection
    connection.rollback()
    connection.close()