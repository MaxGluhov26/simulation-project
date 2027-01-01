from __future__ import annotations

from typing import TYPE_CHECKING

from time_slot import TimeSlot

if TYPE_CHECKING:
    from member import Member
    from trainer import Trainer


class FitnessClass:
    """Represents a scheduled class, including trainer assignment and enrollment queues."""

    def __init__(
        self,
        class_id: str,
        name: str,
        category: str,
        difficulty_level: int,
        capacity: int,
        duration: int,
    ) -> None:
        """Initialize the class metadata and the enrollment/waiting-list state."""
        if not class_id.strip():
            raise ValueError("class_id cannot be empty")
        if not name.strip():
            raise ValueError("name cannot be empty")
        if not category.strip():
            raise ValueError("category cannot be empty")
        if difficulty_level <= 0:
            raise ValueError("difficulty_level must be positive")
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if duration <= 0:
            raise ValueError("duration must be positive")

        self.class_id = class_id
        self.name = name
        self.category = category
        self.difficulty_level = difficulty_level
        self.capacity = capacity
        self.duration = duration
        self.schedule_slot: TimeSlot | None = None
        self.enrolled_members: list[Member] = []
        self.waiting_list: list[Member] = []
        self.trainer: str | None = None

    def get_class_id(self) -> str:
        return self.class_id

    def get_name(self) -> str:
        return self.name

    def get_category(self) -> str:
        return self.category

    def get_difficulty_level(self) -> int:
        return self.difficulty_level

    def get_capacity(self) -> int:
        return self.capacity

    def get_duration(self) -> int:
        return self.duration

    def get_schedule_slot(self) -> TimeSlot | None:
        return self.schedule_slot

    def get_trainer_id(self) -> str | None:
        return self.trainer

    def get_enrolled_members(self) -> list[Member]:
        return list(self.enrolled_members)

    def get_waiting_list(self) -> list[Member]:
        return list(self.waiting_list)

    def get_enrolled_member_ids(self) -> list[str]:
        return [member.get_member_id() for member in self.enrolled_members]

    def get_waiting_member_ids(self) -> list[str]:
        return [member.get_member_id() for member in self.waiting_list]

    def get_enrollment_count(self) -> int:
        return len(self.enrolled_members)

    def get_waiting_count(self) -> int:
        return len(self.waiting_list)

    def assign_trainer(self, trainer: Trainer) -> None:
        """Record the trainer object and its ID on the class."""
        self.trainer = trainer.get_trainer_id()

    def clear_trainer(self) -> None:
        """Remove any trainer currently attached to the class."""
        self.trainer = None

    def set_schedule(self, schedule_slot: TimeSlot) -> None:
        """Assign the time slot during which the class takes place."""
        self.schedule_slot = schedule_slot

    def has_capacity(self) -> bool:
        """Return whether another member can still be enrolled directly."""
        return len(self.enrolled_members) < self.capacity

    def is_suitable(self, member: Member) -> bool:
        """Check whether the member's fitness level is high enough for the class."""
        return member.get_fitness_level() >= self.difficulty_level

    def contains_enrolled_member(self, member_id: str) -> bool:
        return any(member.get_member_id() == member_id for member in self.enrolled_members)

    def overlaps_with(self, slot: TimeSlot | None) -> bool:
        if self.schedule_slot is None or slot is None:
            return False
        return self.schedule_slot.overlaps_with(slot)

    def enroll(self, member: Member) -> bool:
        """Delegate enrollment to the active gym so all cross-object checks stay centralized."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        if active_gym is None:
            return False
        return active_gym.enroll_member_in_class(member.get_member_id(), self.class_id)

    def drop(self, member_id: str) -> bool:
        """Delegate enrollment cancellation to the active gym."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        if active_gym is None:
            return False
        return active_gym.cancel_member_enrollment(member_id, self.class_id)

    def add_to_waiting_list(self, member: Member) -> bool:
        """Add a member to the waiting list if they are not already enrolled or waiting."""
        if self._contains_member(self.enrolled_members, member):
            return False
        if self._contains_member(self.waiting_list, member):
            return False
        # Waiting list order is meaningful, so members are appended in arrival order.
        self.waiting_list.append(member)
        return True

    def promote_from_waiting_list(self) -> Member | None:
        """Ask the active gym to promote the next valid waiting-list member into the class."""
        from gym import Gym

        active_gym = Gym.get_active_gym()
        if active_gym is None:
            return None
        return active_gym.promote_from_waiting_list(self.class_id)

    def add_enrolled_member(self, member: Member) -> bool:
        """Enroll a member locally and remove them from the waiting list if they were queued there."""
        if self._contains_member(self.enrolled_members, member):
            return False
        if not self.has_capacity():
            return False
        self.enrolled_members.append(member)
        # If the member was waiting, direct enrollment should also clean up the queue snapshot.
        self.remove_from_waiting_list(member.get_member_id())
        return True

    def remove_enrolled_member(self, member_id: str) -> Member | None:
        """Remove and return an enrolled member by ID."""
        for member in list(self.enrolled_members):
            if member.get_member_id() == member_id:
                self.enrolled_members.remove(member)
                return member
        return None

    def remove_from_waiting_list(self, member_id: str) -> Member | None:
        """Remove and return a waiting-list member by ID."""
        for member in list(self.waiting_list):
            if member.get_member_id() == member_id:
                self.waiting_list.remove(member)
                return member
        return None

    def next_waiting_member(self) -> Member | None:
        """Peek at the next waiting-list member without removing them."""
        if not self.waiting_list:
            return None
        return self.waiting_list[0]

    @staticmethod
    def _contains_member(members: list[Member], candidate: Member) -> bool:
        """Compare members by member ID so equivalent instances are treated as the same person."""
        return any(member.get_member_id() == candidate.get_member_id() for member in members)
