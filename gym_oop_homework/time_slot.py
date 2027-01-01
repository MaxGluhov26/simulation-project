from __future__ import annotations

from datetime import datetime
from datetime import timedelta

class TimeSlot:
    DAY_OFFSETS: dict[str, int] = {
        "sunday": 0,
        "monday": 1,
        "tuesday": 2,
        "wednesday": 3,
        "thursday": 4,
        "friday": 5,
        "saturday": 6,
    }
    BASE_WEEK_START = datetime(2026, 1, 4, 0, 0)

    def __init__(self, start_at: datetime, end_at: datetime) -> None:
        if start_at >= end_at:
            raise ValueError("start_at must be earlier than end_at")
        self.start_at = start_at
        self.end_at = end_at

    @classmethod
    def from_string(cls, value: str, duration_minutes: int) -> "TimeSlot":
        day_text, time_text = value.strip().split(maxsplit=1)
        day_key = day_text.strip().lower()
        if day_key not in cls.DAY_OFFSETS:
            raise ValueError(f"Unsupported day: {day_text}")

        start_clock = datetime.strptime(time_text.strip(), "%H:%M")
        start_at = cls.BASE_WEEK_START + timedelta(
            days=cls.DAY_OFFSETS[day_key],
            hours=start_clock.hour,
            minutes=start_clock.minute,
        )
        end_at = start_at + timedelta(minutes=duration_minutes)
        return cls(start_at, end_at)

    def overlaps_with(self, other: "TimeSlot") -> bool:
        return self.start_at < other.end_at and other.start_at < self.end_at

    def contains(self, moment: datetime) -> bool:
        return self.start_at <= moment < self.end_at

    def duration_minutes(self) -> int:
        return int((self.end_at - self.start_at).total_seconds() // 60)

    @property
    def day_name(self) -> str:
        return self.start_at.strftime("%A")

    @property
    def start_label(self) -> str:
        return self.start_at.strftime("%H:%M")

    @property
    def end_label(self) -> str:
        return self.end_at.strftime("%H:%M")

    def to_dict(self) -> dict[str, datetime]:
        return {
            "start_at": self.start_at,
            "end_at": self.end_at,
        }

    def __str__(self) -> str:
        return f"{self.day_name} {self.start_label}-{self.end_label}"
