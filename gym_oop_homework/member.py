from __future__ import annotations

from datetime import datetime
from typing import Any
from typing import TYPE_CHECKING

from fitness_class import FitnessClass
from personal_training_request import PersonalTrainingRequest
from time_slot import TimeSlot
from workout_plan import WorkoutPlan

if TYPE_CHECKING:
    from gym import Gym
    from trainer import Trainer


class Member:
    """Represents a gym member and tracks their enrollments, attendance, and charges."""

    def __init__(
        self,
        member_id: str,
        name: str,
        age: int,
        membership_type: str,
        fitness_level: int,
    ) -> None:
        """Initialize the member profile and empty participation/payment history."""
        valid_membership_types = {"monthly", "yearly", "premium", "premium monthly", "premium yearly"}
        if not member_id.strip():
            raise ValueError("member_id cannot be empty")
        if not name.strip():
            raise ValueError("name cannot be empty")
        if age <= 0:
            raise ValueError("age must be positive")
        if membership_type.strip().lower() not in valid_membership_types:
            raise ValueError("membership_type is not supported")
        if fitness_level <= 0:
            raise ValueError("fitness_level must be positive")

        self.member_id = member_id
        self.name = name
        self.age = age
        self.membership_type = membership_type
        self.fitness_level = fitness_level

        self.current_enrollments: list[FitnessClass] = []
        self.completed_classes: list[str] = []
        self.missed_classes = 0
        self.late_cancellations = 0
        self.completed_class_history: list[dict[str, str]] = []
        self.monthly_missed_classes: dict[str, int] = {}
        self.monthly_late_cancellations: dict[str, int] = {}
        self.personal_training_requests: list[PersonalTrainingRequest] = []
        self.workout_plans: list[WorkoutPlan] = []

    def get_member_id(self) -> str:
        return self.member_id

    def get_name(self) -> str:
        return self.name

    def get_membership_type(self) -> str:
        return self.membership_type

    def get_fitness_level(self) -> int:
        return self.fitness_level

    def get_completed_classes(self) -> list[str]:
        return list(self.completed_classes)

    def get_current_enrollments(self) -> list[FitnessClass]:
        return list(self.current_enrollments)

    def has_active_enrollments(self) -> bool:
        return bool(self.current_enrollments)

    def enroll_to_class(self, fitness_class: FitnessClass) -> bool:
        """Enroll this member into a class through the active gym coordinator."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        if active_gym is None:
            return False
        return active_gym.enroll_member_in_class(self.member_id, fitness_class.get_class_id())

    def cancel_enrollment(self, class_id: str) -> bool:
        """Cancel this member's enrollment or waiting-list entry for a class."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        if active_gym is None:
            return False
        return active_gym.cancel_member_enrollment(self.member_id, class_id)

    def add_completed_class(self, class_id: str, month: str | None = None) -> bool:
        """Record a completed class once per month, preserving monthly billing history."""
        month_key = self._normalize_month(month)
        # The same class can appear in more than one month if the member repeats it across
        # billing cycles, but it should not be duplicated within the same month history.
        if any(
            record["class_id"] == class_id and record["month"] == month_key
            for record in self.completed_class_history
        ):
            return False
        self.completed_classes.append(class_id)
        self.completed_class_history.append({"class_id": class_id, "month": month_key})
        return True

    def request_personal_training(
        self,
        trainer: Trainer,
        time_slot: TimeSlot,
    ) -> PersonalTrainingRequest | None:
        """Create a personal-training request if the member is free during the requested slot."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        if active_gym is None:
            return None
        # Members reject impossible requests early so the gym only receives requests that
        # are at least compatible with the member's current schedule.
        if not self.can_attend(time_slot):
            return None

        return active_gym.create_personal_training_request(
            member_id=self.member_id,
            trainer_id=trainer.get_trainer_id(),
            time_slot=time_slot,
            class_type="Personal Training",
        )

    def can_attend(self, slot: TimeSlot | None) -> bool:
        """Check whether the given slot overlaps with any currently enrolled class."""
        if slot is None:
            return True

        for fitness_class in self.current_enrollments:
            existing_slot = fitness_class.get_schedule_slot()
            # The member's live enrollments are treated as the source of truth for schedule conflicts.
            if existing_slot is not None and existing_slot.overlaps_with(slot):
                return False
        return True

    def add_current_enrollment(self, fitness_class: FitnessClass) -> bool:
        if any(existing_class.get_class_id() == fitness_class.get_class_id() for existing_class in self.current_enrollments):
            return False
        self.current_enrollments.append(fitness_class)
        return True

    def remove_current_enrollment(self, class_id: str) -> bool:
        for fitness_class in list(self.current_enrollments):
            if fitness_class.get_class_id() == class_id:
                self.current_enrollments.remove(fitness_class)
                return True
        return False

    def add_personal_training_request(self, request: PersonalTrainingRequest) -> None:
        self.personal_training_requests.append(request)

    def record_missed_class(self, amount: int = 1, month: str | None = None) -> None:
        self.missed_classes += amount
        month_key = self._normalize_month(month)
        self.monthly_missed_classes[month_key] = self.monthly_missed_classes.get(month_key, 0) + amount

    def record_late_cancellation(self, amount: int = 1, month: str | None = None) -> None:
        self.late_cancellations += amount
        month_key = self._normalize_month(month)
        self.monthly_late_cancellations[month_key] = self.monthly_late_cancellations.get(month_key, 0) + amount

    def generate_payment_report(self, month: str | None = None) -> dict[str, Any]:
        """Calculate membership fees, class charges, penalties, and the total due for one month."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        month_key = self._normalize_month(month)
        if active_gym is None:
            membership_price = 0.0
            classes_charge = 0.0
            completed_class_fees: list[dict[str, Any]] = []
            late_penalty = 0.0
            missed_penalty = 0.0
            classes_taken = 0
            late_cancellations = 0
            missed_classes = 0
        else:
            membership_price = active_gym.get_membership_price(self.membership_type)
            completed_class_fees = []
            classes_charge = 0.0

            # Payment reports are monthly. We therefore filter historical attendance records
            # to the requested billing month before resolving class prices and penalties.
            monthly_records = [record for record in self.completed_class_history if record["month"] == month_key]
            for record in monthly_records:
                class_id = record["class_id"]
                fitness_class = active_gym.get_class(class_id)
                if fitness_class is None:
                    continue

                class_price = active_gym.get_class_price(fitness_class.get_category())
                completed_class_fees.append(
                    {
                        "class_id": class_id,
                        "class_name": fitness_class.get_name(),
                        "class_type": fitness_class.get_category(),
                        "price": class_price,
                    }
                )
                classes_charge += class_price

            late_cancellations = self.monthly_late_cancellations.get(month_key, 0)
            missed_classes = self.monthly_missed_classes.get(month_key, 0)
            late_penalty = late_cancellations * active_gym.LATE_CANCELLATION_PENALTY
            missed_penalty = missed_classes * active_gym.MISSED_CLASS_PENALTY
            classes_taken = len(monthly_records)

        penalties = late_penalty + missed_penalty
        total_due = membership_price + classes_charge + penalties

        return {
            "billing_month": month_key,
            "member_id": self.member_id,
            "member_name": self.name,
            "membership_type": self.membership_type,
            "membership_price": membership_price,
            "classes_taken": classes_taken,
            "completed_class_fees": completed_class_fees,
            "class_charge": classes_charge,
            "late_cancellations": late_cancellations,
            "missed_classes": missed_classes,
            "late_penalty": late_penalty,
            "missed_penalty": missed_penalty,
            "penalties": penalties,
            "total_due": total_due,
        }

    def Generate_payment_report(self, month: str | None = None) -> dict[str, Any]:
        """Backward-compatible alias for callers using the original method name casing."""
        return self.generate_payment_report(month)

    def assign_workout_plan(self, workout_plan: WorkoutPlan) -> bool:
        """Attach a workout plan to the member if it is not already present."""
        # A member should never receive a plan that explicitly belongs to another member.
        if workout_plan.get_member_id() not in {None, self.member_id}:
            return False
        if any(existing_plan.get_plan_id() == workout_plan.get_plan_id() for existing_plan in self.workout_plans):
            return False
        self.workout_plans.append(workout_plan)
        return True

    @staticmethod
    def _normalize_month(month: str | None) -> str:
        # The billing/reporting layer uses YYYY-MM strings throughout the project so that
        # demo data stays simple and monthly aggregation does not need a full calendar model.
        if month is None:
            return datetime.now().strftime("%Y-%m")
        return month.strip()
