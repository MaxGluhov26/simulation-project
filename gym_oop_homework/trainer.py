from __future__ import annotations

from datetime import datetime
from typing import Any
from typing import TYPE_CHECKING

from time_slot import TimeSlot

if TYPE_CHECKING:
    from fitness_class import FitnessClass
    from member import Member
    from workout_plan import WorkoutPlan


class Trainer:
    """Represents a trainer, their specialties, and the classes assigned to them."""

    def __init__(
        self,
        trainer_id: str,
        name: str,
        specialties: list[str],
        experience_years: int,
        max_weekly_classes: int,
    ) -> None:
        """Initialize the trainer profile and empty assignment tracking."""
        if not trainer_id.strip():
            raise ValueError("trainer_id cannot be empty")
        if not name.strip():
            raise ValueError("name cannot be empty")
        if not specialties:
            raise ValueError("specialties cannot be empty")
        if experience_years < 0:
            raise ValueError("experience_years cannot be negative")
        if max_weekly_classes <= 0:
            raise ValueError("max_weekly_classes must be positive")

        self.trainer_id = trainer_id
        self.name = name
        self.specialties = specialties
        self.experience_years = experience_years
        self.max_weekly_classes = max_weekly_classes
        self.assigned_classes: list[FitnessClass] = []
        self.workout_plan_ids: list[str] = []
        self.monthly_workout_plans_created: dict[str, int] = {}
        self.monthly_personal_training_sessions: dict[str, int] = {}

    def get_trainer_id(self) -> str:
        return self.trainer_id

    def get_name(self) -> str:
        return self.name

    def get_specialties(self) -> list[str]:
        return list(self.specialties)

    def can_teach_category(self, category: str) -> bool:
        return category.strip().lower() in {specialty.strip().lower() for specialty in self.specialties}

    def add_workout_plan_id(self, plan_id: str, month: str | None = None) -> bool:
        if plan_id in self.workout_plan_ids:
            return False
        self.workout_plan_ids.append(plan_id)
        month_key = self._normalize_month(month)
        self.monthly_workout_plans_created[month_key] = self.monthly_workout_plans_created.get(month_key, 0) + 1
        return True

    def assign_class(self, fitness_class: FitnessClass) -> bool:
        """Assign a class if it is not duplicate, the trainer has capacity, and the slot is free."""
        if self._contains_class(fitness_class.get_class_id()):
            return False
        if len(self.assigned_classes) >= self.max_weekly_classes:
            return False
        # Trainer availability includes overlap detection, not just raw weekly count.
        if not self.is_available(fitness_class.get_schedule_slot()):
            return False
        self.assigned_classes.append(fitness_class)
        return True

    def remove_class(self, class_id: str) -> bool:
        """Remove a class assignment by ID."""
        for fitness_class in list(self.assigned_classes):
            if fitness_class.get_class_id() == class_id:
                self.assigned_classes.remove(fitness_class)
                return True
        return False

    def is_available(self, slot: TimeSlot | None) -> bool:
        """Check weekly capacity and time-slot overlap before assigning another class."""
        if slot is None:
            return len(self.assigned_classes) < self.max_weekly_classes
        if len(self.assigned_classes) >= self.max_weekly_classes:
            return False
        # Trainers cannot teach two classes whose time slots overlap.
        for fitness_class in self.assigned_classes:
            if fitness_class.overlaps_with(slot):
                return False
        return True

    def analyze_training_statistics(self, month: str | None = None) -> dict[str, Any]:
        """Summarize workload, attendance, and utilization statistics for this trainer."""
        # Assigned classes remain all-time relationships in the current model, while workout
        # plan creation and personal training counts can also be sliced by month for reporting.
        total_classes = len(self.assigned_classes)
        total_enrolled = sum(fitness_class.get_enrollment_count() for fitness_class in self.assigned_classes)
        total_capacity = sum(fitness_class.get_capacity() for fitness_class in self.assigned_classes)
        average_fill_rate = (total_enrolled / total_capacity) if total_capacity else 0.0
        month_key = self._normalize_month(month)
        if month is None:
            workout_plans_created = len(self.workout_plan_ids)
            personal_training_sessions = self._count_personal_training_sessions()
        else:
            workout_plans_created = self.monthly_workout_plans_created.get(month_key, 0)
            personal_training_sessions = self.monthly_personal_training_sessions.get(month_key, 0)

        return {
            "report_month": month_key if month is not None else None,
            "trainer_id": self.trainer_id,
            "trainer_name": self.name,
            "experience_years": self.experience_years,
            "assigned_classes": total_classes,
            "workout_plans_created": workout_plans_created,
            "personal_training_requests": personal_training_sessions,
            "total_enrolled_members": total_enrolled,
            "average_fill_rate": round(average_fill_rate, 2),
            "remaining_weekly_capacity": max(self.max_weekly_classes - total_classes, 0),
        }

    def create_workout_plan(
        self,
        member: Member,
        plan_id: str,
        name: str,
        goal: str,
        difficulty_level: int,
        duration_minutes: int,
        required_equipment_ids: list[str] | None = None,
        recommended_class_ids: list[str] | None = None,
    ) -> WorkoutPlan | None:
        """Create a workout plan for a member through the active gym coordinator."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        if active_gym is None:
            return None
        return active_gym.create_workout_plan(
            plan_id=plan_id,
            name=name,
            goal=goal,
            difficulty_level=difficulty_level,
            duration_minutes=duration_minutes,
            member_id=member.get_member_id(),
            trainer_id=self.trainer_id,
            required_equipment_ids=required_equipment_ids,
            recommended_class_ids=recommended_class_ids,
        )

    def _contains_class(self, class_id: str) -> bool:
        """Check whether this class ID is already assigned to the trainer."""
        return any(fitness_class.get_class_id() == class_id for fitness_class in self.assigned_classes)

    def _count_personal_training_sessions(self) -> int:
        """Count how many assigned classes are personal-training sessions."""
        return sum(1 for fitness_class in self.assigned_classes if fitness_class.get_category() == "Personal Training")

    def record_personal_training_session(self, month: str | None = None, amount: int = 1) -> None:
        # Monthly trainer reporting counts personal-training sessions separately from regular
        # assigned classes so the demo can show meaningful variation between months.
        month_key = self._normalize_month(month)
        self.monthly_personal_training_sessions[month_key] = self.monthly_personal_training_sessions.get(month_key, 0) + amount

    @staticmethod
    def _normalize_month(month: str | None) -> str:
        if month is None:
            return datetime.now().strftime("%Y-%m")
        return month.strip()
