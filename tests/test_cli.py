"""Юнит-тесты для cli.py."""
from datetime import date

import pytest

import cli
import services
from models import Habit


def feed(monkeypatch, answers):
    """Подменяет input() заранее заданными ответами."""
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(it))


def test_parse_weekdays():
    assert cli.parse_weekdays("пн, ср пт") == [0, 2, 4]
    assert cli.parse_weekdays("ПН пн") == [0]


@pytest.mark.parametrize("text", ["", "   ", "xx"])
def test_parse_weekdays_invalid(text):
    with pytest.raises(ValueError):
        cli.parse_weekdays(text)


def test_format_weekdays():
    assert cli.format_weekdays([0, 2]) == "пн, ср"


def test_parse_date():
    assert cli.parse_date("09.12.2026") == date(2026, 12, 9)
    assert cli.parse_date("") == date.today()
    assert cli.parse_date("", default=date(2026, 1, 1)) == date(2026, 1, 1)


def test_parse_date_invalid():
    with pytest.raises(ValueError):
        cli.parse_date("2026-12-09")


def test_parse_int():
    assert cli.parse_int(" 5 ", "ID") == 5
    with pytest.raises(ValueError):
        cli.parse_int("abc", "ID")


def test_format_habit():
    daily = Habit(1, "Бег", "daily", None, date(2026, 12, 1))
    days = Habit(2, "Зал", "weekdays", [0, 2], date(2026, 12, 1))
    assert cli.format_habit(daily) == "[1] Бег (ежедневно)"
    assert cli.format_habit(days) == "[2] Зал (пн, ср)"


def test_cmd_add_habit_daily(conn, monkeypatch, capsys):
    feed(monkeypatch, ["Бег", "1"])
    cli.cmd_add_habit(conn)
    assert [h.name for h in services.list_habits(conn)] == ["Бег"]
    assert "Создана привычка" in capsys.readouterr().out


def test_cmd_add_habit_weekdays(conn, monkeypatch):
    feed(monkeypatch, ["Зал", "2", "пн ср"])
    cli.cmd_add_habit(conn)
    assert services.list_habits(conn)[0].weekdays == [0, 2]


def test_cmd_add_habit_invalid_choice(conn, monkeypatch):
    feed(monkeypatch, ["A", "3"])
    with pytest.raises(ValueError):
        cli.cmd_add_habit(conn)


def test_cmd_list_habits_empty(conn, capsys):
    cli.cmd_list_habits(conn)
    assert "Привычек пока нет" in capsys.readouterr().out


def test_cmd_list_habits(conn, capsys):
    services.create_habit(conn, "Чтение")
    cli.cmd_list_habits(conn)
    assert "Чтение" in capsys.readouterr().out


def test_cmd_mark_done(conn, monkeypatch, capsys):
    habit = services.create_habit(conn, "A")
    feed(monkeypatch, [str(habit.id), "", str(habit.id), ""])
    cli.cmd_mark_done(conn)
    cli.cmd_mark_done(conn)
    out = capsys.readouterr().out
    assert "Выполнение отмечено" in out
    assert "уже есть" in out


def test_cmd_show_streaks_empty(conn, capsys):
    cli.cmd_show_streaks(conn)
    assert "Привычек пока нет" in capsys.readouterr().out


def test_cmd_show_streaks(conn, capsys):
    habit = services.create_habit(conn, "A")
    services.mark_done(conn, habit.id)
    services.add_goal(conn, habit.id, 21)
    cli.cmd_show_streaks(conn)
    out = capsys.readouterr().out
    assert "серия 1" in out
    assert "цель: 21" in out


def test_cmd_add_goal(conn, monkeypatch):
    habit = services.create_habit(conn, "A")
    feed(monkeypatch, [str(habit.id), "21"])
    cli.cmd_add_goal(conn)
    assert len(services.get_goals(conn, habit.id)) == 1


def test_run_exit(conn, monkeypatch, capsys):
    feed(monkeypatch, ["0"])
    cli.run(conn)
    assert "Трекер привычек" in capsys.readouterr().out


def test_run_unknown_command(conn, monkeypatch, capsys):
    feed(monkeypatch, ["9", "0"])
    cli.run(conn)
    assert "Неизвестная команда" in capsys.readouterr().out


def test_run_handles_error(conn, monkeypatch, capsys):
    feed(monkeypatch, ["1", "", "1", "0"])
    cli.run(conn)
    assert "Ошибка:" in capsys.readouterr().out