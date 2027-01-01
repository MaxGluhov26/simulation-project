from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from equipment import Equipment
    from fitness_class import FitnessClass
    from member import Member


class WorkoutPlan:
    """Represents a weekly training plan built around a goal, equipment, and classes."""

    GOAL_FACTORS: dict[str, float] = {
        "weight loss": 8.0,
        "endurance": 7.0,
        "strength": 6.5,
        "mobility": 4.5,
    }

    def __init__(
        self,
        plan_id: str,
        name: str,
        goal: str,
        difficulty_level: int,
        duration_minutes: int,
        required_equipment_ids: list[str] | None = None,
        recommended_class_ids: list[str] | None = None,
        trainer_id: str | None = None,
        member_id: str | None = None,
    ) -> None:
        """Initialize the workout plan metadata and weekly activity requirements."""
        if not plan_id.strip():
            raise ValueError("plan_id cannot be empty")
        if not name.strip():
            raise ValueError("name cannot be empty")
        if not goal.strip():
            raise ValueError("goal cannot be empty")
        if difficulty_level <= 0:
            raise ValueError("difficulty_level must be positive")
        if duration_minutes <= 0:
            raise ValueError("duration_minutes must be positive")

        self.plan_id = plan_id
        self.name = name
        self.goal = goal
        self.difficulty_level = difficulty_level
        self.duration_minutes = duration_minutes
        # Remove duplicates while preserving order so reports stay readable and stable.
        self.required_equipment_ids = list(dict.fromkeys(required_equipment_ids or []))
        self.recommended_class_ids = list(dict.fromkeys(recommended_class_ids or []))
        self.trainer_id = trainer_id
        self.member_id = member_id

    def get_plan_id(self) -> str:
        return self.plan_id

    def get_trainer_id(self) -> str | None:
        return self.trainer_id

    def get_member_id(self) -> str | None:
        return self.member_id

    def get_required_equipment_ids(self) -> list[str]:
        return list(self.required_equipment_ids)

    def get_recommended_class_ids(self) -> list[str]:
        return list(self.recommended_class_ids)

    def is_suitable_for(self, member: Member) -> bool:
        """Require the member's fitness level to meet the plan difficulty."""
        return member.get_fitness_level() >= self.difficulty_level

    def add_equipment(self, equipment: Equipment) -> bool:
        """Attach an equipment requirement once."""
        if equipment.get_equipment_id() in self.required_equipment_ids:
            return False
        self.required_equipment_ids.append(equipment.get_equipment_id())
        return True

    def remove_equipment(self, equipment_id: str) -> bool:
        """Detach an equipment requirement by ID."""
        if equipment_id not in self.required_equipment_ids:
            return False
        self.required_equipment_ids.remove(equipment_id)
        return True

    def add_fitness_class(self, fitness_class: FitnessClass) -> bool:
        """Attach a class recommendation once."""
        if fitness_class.get_class_id() in self.recommended_class_ids:
            return False
        self.recommended_class_ids.append(fitness_class.get_class_id())
        return True

    def remove_fitness_class(self, class_id: str) -> bool:
        """Detach a class recommendation by ID."""
        if class_id not in self.recommended_class_ids:
            return False
        self.recommended_class_ids.remove(class_id)
        return True

    def uses_equipment(self, equipment_name: str, equipment_catalog: dict[str, Equipment]) -> bool:
        """Check whether any required equipment matches the given display name."""
        normalized = equipment_name.strip().lower()
        return any(
            equipment_catalog[equipment_id].get_name().strip().lower() == normalized
            for equipment_id in self.required_equipment_ids
            if equipment_id in equipment_catalog
        )

    def estimate_calories(self) -> int:
        """Provide a simple rough estimate for reporting/demo purposes."""
        factor = self.GOAL_FACTORS.get(self.goal.strip().lower(), 5.5)
        # Recommended classes increase the weekly workload beyond the standalone duration value.
        class_bonus = len(self.recommended_class_ids) * 90
        return int(round(self.duration_minutes * self.difficulty_level * factor + class_bonus))

    def generate_summary(
        self,
        equipment_catalog: dict[str, Equipment],
        class_catalog: dict[str, FitnessClass],
    ) -> dict[str, Any]:
        """Return a plan summary with equipment and class names resolved for reporting."""
        equipment_names = [
            equipment_catalog[equipment_id].get_name()
            for equipment_id in self.required_equipment_ids
            if equipment_id in equipment_catalog
        ]
        class_names = [
            class_catalog[class_id].get_name()
            for class_id in self.recommended_class_ids
            if class_id in class_catalog
        ]
        return {
            "plan_id": self.plan_id,
            "name": self.name,
            "goal": self.goal,
            "difficulty_level": self.difficulty_level,
            "duration_minutes": self.duration_minutes,
            "required_equipment": equipment_names,
            "recommended_classes": class_names,
            "trainer_id": self.trainer_id,
            "member_id": self.member_id,
            "estimated_calories": self.estimate_calories(),
        }
