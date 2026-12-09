"""Консольный интерфейс трекера привычек."""
from datetime import date, datetime
from typing import Optional

import psycopg

import db
import services
from models import Habit

WEEKDAY_NAMES = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]


def parse_weekdays(text: str) -> list[int]:
    """Разбирает строку с днями недели.

    Args:
        text: дни через пробел или запятую, например 'пн ср пт'.

    Returns:
        Отсортированный список номеров дней (0 - понедельник).

    Raises:
        ValueError: если строка пустая или есть неизвестный день.
    """
    parts = text.replace(",", " ").split()
    if not parts:
        raise ValueError("Не указаны дни недели")
    result = []
    for part in parts:
        key = part.lower()
        if key not in WEEKDAY_NAMES:
            raise ValueError(f"Неизвестный день недели: {part}")
        result.append(WEEKDAY_NAMES.index(key))
    return sorted(set(result))


def format_weekdays(weekdays: list[int]) -> str:
    """Преобразует номера дней недели в строку.

    Args:
        weekdays: номера дней (0 - понедельник).

    Returns:
        Строка вида 'пн, ср'.
    """
    return ", ".join(WEEKDAY_NAMES[d] for d in weekdays)


def parse_date(text: str, default: Optional[date] = None) -> date:
    """Разбирает дату в формате ДД.ММ.ГГГГ.

    Args:
        text: введённая строка; пустая означает значение по умолчанию.
        default: дата для пустой строки, по умолчанию сегодня.

    Returns:
        Объект date.

    Raises:
        ValueError: если формат даты неверный.
    """
    text = text.strip()
    if not text:
        return default or date.today()
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        raise ValueError("Дата должна быть в формате ДД.ММ.ГГГГ") from None


def parse_int(text: str, field: str) -> int:
    """Преобразует строку в целое число.

    Args:
        text: введённая строка.
        field: название поля для сообщения об ошибке.

    Returns:
        Целое число.

    Raises:
        ValueError: если строка не является числом.
    """
    try:
        return int(text.strip())
    except ValueError:
        raise ValueError(f"{field} должно быть числом") from None


def format_habit(habit: Habit) -> str:
    """Форматирует привычку для вывода.

    Args:
        habit: привычка.

    Returns:
        Строка вида '[1] Бег (ежедневно)'.
    """
    if habit.frequency_type == services.FREQ_DAILY:
        period = "ежедневно"
    else:
        period = format_weekdays(habit.weekdays or [])
    return f"[{habit.id}] {habit.name} ({period})"


def cmd_add_habit(conn: psycopg.Connection) -> None:
    """Запрашивает данные и создаёт привычку.

    Args:
        conn: подключение к БД.

    Raises:
        ValueError: при некорректном вводе.
    """
    name = input("Название: ")
    kind = input("Периодичность (1 - ежедневно, 2 - по дням недели): ").strip()
    if kind == "1":
        habit = services.create_habit(conn, name)
    elif kind == "2":
        days = parse_weekdays(input("Дни недели (пн вт ср чт пт сб вс): "))
        habit = services.create_habit(conn, name, services.FREQ_WEEKDAYS, days)
    else:
        raise ValueError("Выберите 1 или 2")
    conn.commit()
    print(f"Создана привычка: {format_habit(habit)}")


def cmd_list_habits(conn: psycopg.Connection) -> None:
    """Выводит список привычек.

    Args:
        conn: подключение к БД.
    """
    habits = services.list_habits(conn)
    if not habits:
        print("Привычек пока нет.")
    for habit in habits:
        print(format_habit(habit))


def cmd_mark_done(conn: psycopg.Connection) -> None:
    """Отмечает выполнение привычки за выбранный день.

    Args:
        conn: подключение к БД.

    Raises:
        ValueError: при некорректном вводе или неизвестной привычке.
    """
    habit_id = parse_int(input("ID привычки: "), "ID")
    day = parse_date(input("Дата ДД.ММ.ГГГГ (Enter - сегодня): "))
    if services.mark_done(conn, habit_id, day):
        conn.commit()
        print(f"Выполнение отмечено за {day:%d.%m.%Y}")
    else:
        print("За эту дату отметка уже есть")


def cmd_show_streaks(conn: psycopg.Connection) -> None:
    """Выводит текущие серии всех привычек и их цели.

    Args:
        conn: подключение к БД.
    """
    rows = services.get_all_streaks(conn)
    if not rows:
        print("Привычек пока нет.")
    for habit, streak in rows:
        line = f"{format_habit(habit)}: серия {streak}"
        goals = services.get_goals(conn, habit.id)
        if goals:
            line += ", цель: " + ", ".join(str(g.target_streak) for g in goals)
        print(line)


def cmd_add_goal(conn: psycopg.Connection) -> None:
    """Создаёт цель по длине серии для привычки.

    Args:
        conn: подключение к БД.

    Raises:
        ValueError: при некорректном вводе или неизвестной привычке.
    """
    habit_id = parse_int(input("ID привычки: "), "ID")
    target = parse_int(input("Целевая длина серии: "), "Цель")
    services.add_goal(conn, habit_id, target)
    conn.commit()
    print("Цель добавлена")


COMMANDS = {
    "1": ("Создать привычку", cmd_add_habit),
    "2": ("Список привычек", cmd_list_habits),
    "3": ("Отметить выполнение", cmd_mark_done),
    "4": ("Текущие серии", cmd_show_streaks),
    "5": ("Добавить цель", cmd_add_goal),
}


def run(conn: psycopg.Connection) -> None:
    """Запускает цикл главного меню.

    Args:
        conn: подключение к БД.
    """
    while True:
        print("\n=== Трекер привычек ===")
        for key, (title, _) in COMMANDS.items():
            print(f"{key}. {title}")
        print("0. Выход")
        choice = input("> ").strip()
        if choice == "0":
            break
        if choice not in COMMANDS:
            print("Неизвестная команда")
            continue
        try:
            COMMANDS[choice][1](conn)
        except ValueError as error:
            conn.rollback()
            print(f"Ошибка: {error}")


def main() -> None:
    """Подключается к основной БД и запускает меню."""
    conn = db.get_connection()
    try:
        db.init_schema(conn)
        run(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()