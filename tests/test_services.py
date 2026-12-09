"""Юнит-тесты для services.py."""
from datetime import date, timedelta

import pytest

import services as s
from models import Habit

MON, TUE, WED = date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)
CREATED = date(2026, 12, 1)


def make_habit(freq="daily", weekdays=None):
    """Создаёт Habit в памяти для тестов чистых функций."""
    return Habit(1, "test", freq, weekdays, CREATED)


# --- чистые функции ---

def test_is_scheduled_daily():
    assert s.is_scheduled(make_habit(), MON)
    assert s.is_scheduled(make_habit(), TUE)


def test_is_scheduled_weekdays():
    h = make_habit("weekdays", [0, 2, 4])
    assert s.is_scheduled(h, MON)
    assert not s.is_scheduled(h, TUE)
    assert s.is_scheduled(h, WED)


def test_streak_empty():
    assert s.calculate_current_streak(make_habit(), [], WED) == 0


def test_streak_daily_consecutive():
    dates = [MON, TUE, WED]
    assert s.calculate_current_streak(make_habit(), dates, WED) == 3


def test_streak_today_not_done_does_not_break():
    dates = [date(2026, 12, 6), MON, TUE]
    assert s.calculate_current_streak(make_habit(), dates, WED) == 3


def test_streak_broken_by_gap():
    assert s.calculate_current_streak(make_habit(), [MON, WED], WED) == 1


def test_streak_weekdays_skips_unscheduled_days():
    h = make_habit("weekdays", [0, 2, 4])
    dates = [date(2026, 12, 4), MON, WED]
    assert s.calculate_current_streak(h, dates, WED) == 3


def test_streak_weekdays_missed_scheduled_day_breaks():
    h = make_habit("weekdays", [0, 2, 4])
    assert s.calculate_current_streak(h, [date(2026, 12, 4), WED], WED) == 1


# --- работа с БД ---

def test_create_habit_daily(conn):
    h = s.create_habit(conn, "  Бег  ")
    assert h.name == "Бег"
    assert h.frequency_type == "daily"
    assert h.weekdays is None
    assert h.created_on == date.today()


def test_create_habit_weekdays_sorted_unique(conn):
    h = s.create_habit(conn, "Зал", "weekdays", [4, 0, 0, 2])
    assert h.weekdays == [0, 2, 4]


@pytest.mark.parametrize("name,freq,days", [
    ("", "daily", None),
    ("   ", "daily", None),
    ("x" * 101, "daily", None),
    ("a", "monthly", None),
    ("a", "weekdays", None),
    ("a", "weekdays", []),
    ("a", "weekdays", [7]),
    ("a", "weekdays", [-1]),
])
def test_create_habit_invalid(conn, name, freq, days):
    with pytest.raises(ValueError):
        s.create_habit(conn, name, freq, days)


def test_get_habit(conn):
    h = s.create_habit(conn, "Чтение")
    assert s.get_habit(conn, h.id) == h
    assert s.get_habit(conn, -1) is None


def test_list_habits_sorted(conn):
    a = s.create_habit(conn, "A")
    b = s.create_habit(conn, "B")
    ids = [h.id for h in s.list_habits(conn)]
    assert ids.index(a.id) < ids.index(b.id)


def test_delete_habit_removes_completions(conn):
    h = s.create_habit(conn, "A")
    s.mark_done(conn, h.id)
    assert s.delete_habit(conn, h.id) is True
    assert s.get_habit(conn, h.id) is None
    assert s.get_completion_dates(conn, h.id) == []
    assert s.delete_habit(conn, h.id) is False


def test_mark_done_once_per_day(conn):
    h = s.create_habit(conn, "A")
    assert s.mark_done(conn, h.id) is True
    assert s.mark_done(conn, h.id) is False
    assert s.get_completion_dates(conn, h.id) == [date.today()]


def test_mark_done_unknown_habit(conn):
    with pytest.raises(ValueError):
        s.mark_done(conn, -1)


def test_mark_done_future_date(conn):
    h = s.create_habit(conn, "A")
    with pytest.raises(ValueError):
        s.mark_done(conn, h.id, date.today() + timedelta(days=1))


def test_unmark_done(conn):
    h = s.create_habit(conn, "A")
    s.mark_done(conn, h.id)
    assert s.unmark_done(conn, h.id, date.today()) is True
    assert s.unmark_done(conn, h.id, date.today()) is False


def test_get_completion_dates_sorted(conn):
    h = s.create_habit(conn, "A", created_on=CREATED)
    s.mark_done(conn, h.id, WED)
    s.mark_done(conn, h.id, MON)
    assert s.get_completion_dates(conn, h.id) == [MON, WED]


def test_get_current_streak(conn):
    h = s.create_habit(conn, "A", created_on=CREATED)
    for d in (MON, TUE, WED):
        s.mark_done(conn, h.id, d)
    assert s.get_current_streak(conn, h.id, WED) == 3


def test_get_current_streak_unknown_habit(conn):
    with pytest.raises(ValueError):
        s.get_current_streak(conn, -1)


def test_get_all_streaks(conn):
    h = s.create_habit(conn, "A", created_on=CREATED)
    s.mark_done(conn, h.id, WED)
    result = dict((x.id, n) for x, n in s.get_all_streaks(conn, WED))
    assert result[h.id] == 1


def test_add_and_get_goals(conn):
    h = s.create_habit(conn, "A")
    g = s.add_goal(conn, h.id, 21)
    assert g.target_streak == 21
    assert s.get_goals(conn, h.id) == [g]


@pytest.mark.parametrize("value", [0, -5])
def test_add_goal_invalid_target(conn, value):
    h = s.create_habit(conn, "A")
    with pytest.raises(ValueError):
        s.add_goal(conn, h.id, value)


def test_add_goal_unknown_habit(conn):
    with pytest.raises(ValueError):
        s.add_goal(conn, -1, 10)