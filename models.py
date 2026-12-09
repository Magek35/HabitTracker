"""Модели предметной области трекера привычек."""
from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Habit:
    """Привычка.

    Attributes:
        id: идентификатор в БД.
        name: название привычки.
        frequency_type: 'daily' (ежедневно) или 'weekdays' (по дням недели).
        weekdays: номера дней недели (0 - понедельник, 6 - воскресенье)
            или None для ежедневной привычки.
        created_on: дата создания привычки.
    """
    id: int
    name: str
    frequency_type: str
    weekdays: Optional[list[int]]
    created_on: date


@dataclass
class Goal:
    """Цель по привычке.

    Attributes:
        id: идентификатор в БД.
        habit_id: идентификатор привычки.
        target_streak: целевая длина серии (в запланированных днях).
    """
    id: int
    habit_id: int
    target_streak: int