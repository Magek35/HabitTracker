"""Бизнес-логика трекера привычек. Функции не вызывают commit()."""
from datetime import date, timedelta
from typing import Optional

import psycopg

from models import Goal, Habit

FREQ_DAILY = "daily"
FREQ_WEEKDAYS = "weekdays"
_COLUMNS = "id, name, frequency_type, weekdays, created_on"


def _row_to_habit(row: tuple) -> Habit:
    """Преобразует строку таблицы habits в объект Habit.

    Args:
        row: кортеж (id, name, frequency_type, weekdays, created_on).

    Returns:
        Объект Habit.
    """
    weekdays = list(row[3]) if row[3] is not None else None
    return Habit(row[0], row[1], row[2], weekdays, row[4])


def create_habit(
    conn: psycopg.Connection,
    name: str,
    frequency_type: str = FREQ_DAILY,
    weekdays: Optional[list[int]] = None,
    created_on: Optional[date] = None,
) -> Habit:
    """Создаёт привычку с периодичностью.

    Args:
        conn: подключение к БД.
        name: название (не пустое, до 100 символов).
        frequency_type: 'daily' или 'weekdays'.
        weekdays: для 'weekdays' - список дней недели 0..6.
        created_on: дата создания, по умолчанию сегодня.

    Returns:
        Созданная привычка.

    Raises:
        ValueError: если название или периодичность некорректны.
    """
    name = (name or "").strip()
    if not name:
        raise ValueError("Название привычки не может быть пустым")
    if len(name) > 100:
        raise ValueError("Название привычки длиннее 100 символов")

    if frequency_type == FREQ_DAILY:
        weekdays = None
    elif frequency_type == FREQ_WEEKDAYS:
        if not weekdays:
            raise ValueError("Укажите дни недели для привычки")
        if any(not isinstance(d, int) or d < 0 or d > 6 for d in weekdays):
            raise ValueError("Дни недели должны быть числами от 0 до 6")
        weekdays = sorted(set(weekdays))
    else:
        raise ValueError("Неизвестный тип периодичности")

    created_on = created_on or date.today()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO habits (name, frequency_type, weekdays, created_on) "
            f"VALUES (%s, %s, %s::integer[], %s) RETURNING {_COLUMNS}",
            (name, frequency_type, weekdays, created_on),
        )
        return _row_to_habit(cur.fetchone())


def get_habit(conn: psycopg.Connection, habit_id: int) -> Optional[Habit]:
    """Возвращает привычку по идентификатору.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.

    Returns:
        Habit или None, если привычки нет.
    """
    with conn.cursor() as cur:
        cur.execute(f"SELECT {_COLUMNS} FROM habits WHERE id = %s", (habit_id,))
        row = cur.fetchone()
    return _row_to_habit(row) if row else None


def list_habits(conn: psycopg.Connection) -> list[Habit]:
    """Возвращает все привычки, отсортированные по id.

    Args:
        conn: подключение к БД.

    Returns:
        Список привычек.
    """
    with conn.cursor() as cur:
        cur.execute(f"SELECT {_COLUMNS} FROM habits ORDER BY id")
        return [_row_to_habit(r) for r in cur.fetchall()]


def delete_habit(conn: psycopg.Connection, habit_id: int) -> bool:
    """Удаляет привычку вместе с отметками и целями.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.

    Returns:
        True, если привычка была удалена, иначе False.
    """
    with conn.cursor() as cur:
        cur.execute("DELETE FROM habits WHERE id = %s", (habit_id,))
        return cur.rowcount > 0


def mark_done(
    conn: psycopg.Connection, habit_id: int, day: Optional[date] = None
) -> bool:
    """Отмечает выполнение привычки за день.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.
        day: дата выполнения, по умолчанию сегодня.

    Returns:
        True, если отметка добавлена; False, если за этот день уже была.

    Raises:
        ValueError: если привычки нет или дата в будущем.
    """
    day = day or date.today()
    if day > date.today():
        raise ValueError("Нельзя отметить выполнение на будущую дату")
    if get_habit(conn, habit_id) is None:
        raise ValueError("Привычка не найдена")
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO completions (habit_id, completed_on) VALUES (%s, %s) "
            "ON CONFLICT (habit_id, completed_on) DO NOTHING",
            (habit_id, day),
        )
        return cur.rowcount == 1


def unmark_done(conn: psycopg.Connection, habit_id: int, day: date) -> bool:
    """Снимает отметку выполнения за день.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.
        day: дата отметки.

    Returns:
        True, если отметка была удалена, иначе False.
    """
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM completions WHERE habit_id = %s AND completed_on = %s",
            (habit_id, day),
        )
        return cur.rowcount > 0


def get_completion_dates(conn: psycopg.Connection, habit_id: int) -> list[date]:
    """Возвращает даты выполнения привычки по возрастанию.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.

    Returns:
        Список дат.
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT completed_on FROM completions "
            "WHERE habit_id = %s ORDER BY completed_on",
            (habit_id,),
        )
        return [r[0] for r in cur.fetchall()]


def is_scheduled(habit: Habit, day: date) -> bool:
    """Проверяет, запланирована ли привычка на указанный день.

    Args:
        habit: привычка.
        day: проверяемая дата.

    Returns:
        True, если в этот день привычку нужно выполнять.
    """
    if habit.frequency_type == FREQ_DAILY:
        return True
    return day.weekday() in (habit.weekdays or [])


def calculate_current_streak(
    habit: Habit, completed_dates: list[date], today: date
) -> int:
    """Считает текущую серию выполненных запланированных дней.

    Незапланированные дни серию не прерывают и не увеличивают её.
    Сегодняшний невыполненный день серию ещё не обрывает.

    Args:
        habit: привычка.
        completed_dates: даты выполнения.
        today: текущая дата.

    Returns:
        Длина текущей серии.
    """
    done = set(completed_dates)
    earliest = min([habit.created_on, *done])
    streak = 0
    day = today
    while day >= earliest:
        if is_scheduled(habit, day):
            if day in done:
                streak += 1
            elif day != today:
                break
        day -= timedelta(days=1)
    return streak


def get_current_streak(
    conn: psycopg.Connection, habit_id: int, today: Optional[date] = None
) -> int:
    """Возвращает текущую серию привычки из БД.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.
        today: текущая дата, по умолчанию сегодня.

    Returns:
        Длина текущей серии.

    Raises:
        ValueError: если привычки нет.
    """
    habit = get_habit(conn, habit_id)
    if habit is None:
        raise ValueError("Привычка не найдена")
    dates = get_completion_dates(conn, habit_id)
    return calculate_current_streak(habit, dates, today or date.today())


def get_all_streaks(
    conn: psycopg.Connection, today: Optional[date] = None
) -> list[tuple[Habit, int]]:
    """Возвращает текущие серии всех привычек.

    Args:
        conn: подключение к БД.
        today: текущая дата, по умолчанию сегодня.

    Returns:
        Список пар (привычка, длина серии).
    """
    return [(h, get_current_streak(conn, h.id, today)) for h in list_habits(conn)]


def add_goal(conn: psycopg.Connection, habit_id: int, target_streak: int) -> Goal:
    """Создаёт цель по длине серии для привычки.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.
        target_streak: целевая длина серии (больше нуля).

    Returns:
        Созданная цель.

    Raises:
        ValueError: если цель некорректна или привычки нет.
    """
    if not isinstance(target_streak, int) or target_streak <= 0:
        raise ValueError("Цель должна быть положительным числом")
    if get_habit(conn, habit_id) is None:
        raise ValueError("Привычка не найдена")
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO goals (habit_id, target_streak) VALUES (%s, %s) "
            "RETURNING id, habit_id, target_streak",
            (habit_id, target_streak),
        )
        return Goal(*cur.fetchone())


def get_goals(conn: psycopg.Connection, habit_id: int) -> list[Goal]:
    """Возвращает цели привычки.

    Args:
        conn: подключение к БД.
        habit_id: идентификатор привычки.

    Returns:
        Список целей по возрастанию id.
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, habit_id, target_streak FROM goals "
            "WHERE habit_id = %s ORDER BY id",
            (habit_id,),
        )
        return [Goal(*r) for r in cur.fetchall()]