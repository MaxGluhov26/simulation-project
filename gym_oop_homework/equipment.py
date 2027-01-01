from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from member import Member


class Equipment:
    """Represents a piece of gym equipment or a pool of identical items."""

    VALID_STATUSES = {"available", "maintenance", "out_of_service"}
    VALID_CONDITIONS = {"excellent", "good", "fair", "poor", "broken", "unsafe"}

    def __init__(
        self,
        equipment_id: str,
        name: str,
        category: str,
        quantity: int,
        condition: str,
        minimum_fitness_level: int,
        status: str = "available",
    ) -> None:
        """Initialize the equipment profile and its operational state."""
        if not equipment_id.strip():
            raise ValueError("equipment_id cannot be empty")
        if not name.strip():
            raise ValueError("name cannot be empty")
        if not category.strip():
            raise ValueError("category cannot be empty")
        if quantity < 0:
            raise ValueError("quantity cannot be negative")
        if minimum_fitness_level <= 0:
            raise ValueError("minimum_fitness_level must be positive")
        if condition.strip().lower() not in self.VALID_CONDITIONS:
            raise ValueError("condition is not supported")
        if status.strip().lower() not in self.VALID_STATUSES:
            raise ValueError("status is not supported")

        self.equipment_id = equipment_id
        self.name = name
        self.category = category
        self.quantity = quantity
        self.condition = condition
        self.minimum_fitness_level = minimum_fitness_level
        self.status = status

    def get_equipment_id(self) -> str:
        return self.equipment_id

    def get_name(self) -> str:
        return self.name

    def get_category(self) -> str:
        return self.category

    def get_quantity(self) -> int:
        return self.quantity

    def get_condition(self) -> str:
        return self.condition

    def get_minimum_fitness_level(self) -> int:
        return self.minimum_fitness_level

    def get_status(self) -> str:
        return self.status

    def is_usable(self) -> bool:
        """Return whether the equipment can currently be assigned to workout plans."""
        unusable_conditions = {"broken", "unsafe"}
        return (
            self.quantity > 0
            # Availability is a business status, while condition reflects physical safety.
            and self.status.strip().lower() == "available"
            and self.condition.strip().lower() not in unusable_conditions
        )

    def can_be_used_by(self, member: Member) -> bool:
        """Check whether the member meets the equipment's minimum fitness requirement."""
        return self.is_usable() and member.get_fitness_level() >= self.minimum_fitness_level

    def needs_maintenance(self) -> bool:
        """Flag equipment that should be serviced before further use."""
        return self.status.strip().lower() == "maintenance" or self.condition.strip().lower() in {"poor", "broken", "unsafe"}

    def mark_under_maintenance(self) -> None:
        """Move the equipment out of circulation for servicing."""
        self.status = "maintenance"

    def mark_available(self) -> None:
        """Return the equipment to active service."""
        # This guard prevents code elsewhere from accidentally exposing dangerous equipment for use.
        if self.condition.strip().lower() in {"broken", "unsafe"}:
            raise ValueError("unsafe equipment cannot be marked available")
        self.status = "available"

    def mark_out_of_service(self) -> None:
        """Retire the equipment from active use until repaired or replaced."""
        self.status = "out_of_service"

    def update_quantity(self, amount: int) -> bool:
        """Adjust inventory by a signed amount while preventing negative stock."""
        new_quantity = self.quantity + amount
        if new_quantity < 0:
            return False
        self.quantity = new_quantity
        return True

    def to_dict(self) -> dict[str, str | int | bool]:
        """Return a lightweight snapshot for reporting layers."""
        return {
            "equipment_id": self.equipment_id,
            "name": self.name,
            "category": self.category,
            "quantity": self.quantity,
            "condition": self.condition,
            "minimum_fitness_level": self.minimum_fitness_level,
            "status": self.status,
            "is_usable": self.is_usable(),
        }
