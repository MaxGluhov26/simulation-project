from __future__ import annotations

import sys
import os
from typing import ClassVar
from typing import Any


from equipment import Equipment
from fitness_class import FitnessClass
from member import Member
from personal_training_request import PersonalTrainingRequest
from time_slot import TimeSlot
from trainer import Trainer
from workout_plan import WorkoutPlan


def _trainer_can_teach_class(trainer: Trainer, fitness_class: FitnessClass) -> bool:
    """Check whether the trainer specializes in the class category and can attend the slot."""
    # Auto-assignment is intentionally conservative: it only considers trainers whose
    # specialty matches the class category and whose current weekly schedule has no
    # overlap with the target slot.
    return (
        # Auto-assignment should only consider currently unassigned classes.
        fitness_class.get_trainer_id() is None
        # Trainer specialty matching is case-insensitive because data entry is user-facing.
        and trainer.can_teach_category(fitness_class.get_category())
        and trainer.is_available(fitness_class.get_schedule_slot())
    )


def _member_is_suitable_for_class(member: Member, fitness_class: FitnessClass) -> bool:
    """Require the member's fitness level to meet or exceed the class difficulty."""
    return fitness_class.is_suitable(member)


def _member_has_schedule_conflict(member: Member, fitness_class: FitnessClass) -> bool:
    """Detect whether the class overlaps with anything the member is already enrolled in."""
    if fitness_class.get_schedule_slot() is None:
        return False
    # The member stores their current enrollments as the source of truth for schedule
    # checks, so we scan that live list rather than reconstructing availability from reports.
    return any(
        enrolled_class is not fitness_class and enrolled_class.overlaps_with(fitness_class.get_schedule_slot())
        for enrolled_class in member.get_current_enrollments()
    )


class Gym:
    """Coordinates members, trainers, classes, and report generation for one gym."""

    active_gym: ClassVar[Gym | None] = None
    MEMBERSHIP_PRICES: ClassVar[dict[str, float]] = {
        "monthly": 300.0,
        "yearly": 3000.0,
        "premium": 400.0,
        "premium monthly": 400.0,
        "premium yearly": 4000.0,
    }
    CLASS_PRICES: ClassVar[dict[str, float]] = {
        "yoga": 20.0,
        "spinning": 25.0,
        "pilates": 22.0,
        "boxing": 30.0,
        "personal training": 50.0,
    }
    LATE_CANCELLATION_PENALTY: ClassVar[float] = 5.0
    MISSED_CLASS_PENALTY: ClassVar[float] = 10.0

    def __init__(self, name: str) -> None:
        """Initialize empty registries for the gym's core entities."""
        if not name.strip():
            raise ValueError("name cannot be empty")
        self.name = name
        self.members: dict[str, Member] = {}
        self.trainers: dict[str, Trainer] = {}
        self.classes: dict[str, FitnessClass] = {}
        self.equipment: dict[str, Equipment] = {}
        self.workout_plans: dict[str, WorkoutPlan] = {}
        self.Members = self.members
        self.Trainers = self.trainers
        self.Classes = self.classes
        self.personal_training_requests: list[PersonalTrainingRequest] = []

    def get_name(self) -> str:
        return self.name

    @classmethod
    def set_active_gym(cls, gym: Gym) -> None:
        """Store the globally active gym instance used by helper methods in other classes."""
        cls.active_gym = gym

    @classmethod
    def get_active_gym(cls) -> Gym | None:
        """Return the currently active gym, if one has been configured."""
        return cls.active_gym

    @classmethod
    def get_membership_price(cls, membership_type: str) -> float:
        """Look up a membership price using a normalized membership type string."""
        membership_key = membership_type.strip().lower()
        return cls.MEMBERSHIP_PRICES.get(membership_key, 0.0)

    @classmethod
    def get_class_price(cls, class_type: str) -> float:
        """Look up the per-class charge using a normalized class category string."""
        class_key = class_type.strip().lower()
        return cls.CLASS_PRICES.get(class_key, 0.0)

    def add_member(self, member: Member) -> bool:
        """Register a member unless another member already uses the same ID."""
        if member.get_member_id() in self.members:
            return False
        self.members[member.get_member_id()] = member
        return True

    def add_trainer(self, trainer: Trainer) -> bool:
        """Register a trainer unless another trainer already uses the same ID."""
        if trainer.get_trainer_id() in self.trainers:
            return False
        self.trainers[trainer.get_trainer_id()] = trainer
        return True

    def add_class(self, fitness_class: FitnessClass) -> bool:
        """Register a class unless another class already uses the same ID."""
        if fitness_class.get_class_id() in self.classes:
            return False
        self.classes[fitness_class.get_class_id()] = fitness_class
        return True

    def add_equipment(self, equipment: Equipment) -> bool:
        """Register equipment unless another record already uses the same ID."""
        if equipment.get_equipment_id() in self.equipment:
            return False
        self.equipment[equipment.get_equipment_id()] = equipment
        return True

    def get_class(self, class_id: str) -> FitnessClass | None:
        return self.classes.get(class_id)

    def get_equipment(self, equipment_id: str) -> Equipment | None:
        return self.equipment.get(equipment_id)

    def get_trainer(self, trainer_id: str) -> Trainer | None:
        return self.trainers.get(trainer_id)

    def get_member(self, member_id: str) -> Member | None:
        return self.members.get(member_id)

    def add_workout_plan(self, workout_plan: WorkoutPlan) -> bool:
        """Store a workout plan and attach it to the referenced member and trainer."""
        if workout_plan.get_plan_id() in self.workout_plans:
            return False

        member = self.members.get(workout_plan.get_member_id()) if workout_plan.get_member_id() is not None else None
        trainer = self.trainers.get(workout_plan.get_trainer_id()) if workout_plan.get_trainer_id() is not None else None

        # A workout plan is only meaningful if it can be tied to both a real member and a real trainer.
        if member is None or trainer is None:
            return False
        # The plan itself can be valid syntactically but still be too advanced for the member.
        if not workout_plan.is_suitable_for(member):
            return False
        # Equipment requirements are checked before storing the plan so reports never contain unusable plans.
        if not self._required_equipment_is_usable(member, workout_plan.get_required_equipment_ids()):
            return False
        # Weekly class recommendations must be valid for the member for the same reason.
        if not self._recommended_classes_are_suitable(member, workout_plan.get_recommended_class_ids()):
            return False
        # A weekly plan should not recommend two classes that happen at the same time.
        if self._recommended_classes_have_conflicts(workout_plan.get_recommended_class_ids()):
            return False

        self.workout_plans[workout_plan.get_plan_id()] = workout_plan
        # Keep the bidirectional links in sync so later reports can start from the member,
        # the trainer, or the gym registry and still see the same plan association.
        if not member.assign_workout_plan(workout_plan):
            return False
        trainer.add_workout_plan_id(workout_plan.get_plan_id())
        return True

    def create_workout_plan(
        self,
        plan_id: str,
        name: str,
        goal: str,
        difficulty_level: int,
        duration_minutes: int,
        member_id: str,
        trainer_id: str,
        required_equipment_ids: list[str] | None = None,
        recommended_class_ids: list[str] | None = None,
    ) -> WorkoutPlan | None:
        """Create and register a workout plan if the member, trainer, classes, and equipment are valid."""
        workout_plan = WorkoutPlan(
            plan_id=plan_id,
            name=name,
            goal=goal,
            difficulty_level=difficulty_level,
            duration_minutes=duration_minutes,
            required_equipment_ids=required_equipment_ids,
            recommended_class_ids=recommended_class_ids,
            member_id=member_id,
            trainer_id=trainer_id,
        )
        if not self.add_workout_plan(workout_plan):
            return None
        return workout_plan

    def enroll_member_in_class(self, member_id: str, class_id: str) -> bool:
        """Enroll a member directly or place them on the waiting list when the class is full."""
        member = self.members.get(member_id)
        fitness_class = self.classes.get(class_id)
        if member is None or fitness_class is None:
            return False
        # Duplicate enrollment attempts should be ignored rather than duplicated.
        if fitness_class.contains_enrolled_member(member_id):
            return False
        if not _member_is_suitable_for_class(member, fitness_class):
            return False
        if _member_has_schedule_conflict(member, fitness_class):
            return False

        if fitness_class.has_capacity():
            # Enrollment is modeled as a bidirectional relationship. The class must know the
            # member is enrolled, and the member must also know the class is occupying time
            # in their weekly schedule.
            if not fitness_class.add_enrolled_member(member):
                return False
            member.add_current_enrollment(fitness_class)
            return True

        # If there is no seat, the business rule is to queue the member instead of rejecting them outright.
        return fitness_class.add_to_waiting_list(member)

    def cancel_member_enrollment(self, member_id: str, class_id: str) -> bool:
        """Cancel an enrollment or waiting-list entry and promote the next eligible member if needed."""
        member = self.members.get(member_id)
        fitness_class = self.classes.get(class_id)
        if member is None or fitness_class is None:
            return False

        removed_member = fitness_class.remove_enrolled_member(member_id)
        if removed_member is not None:
            removed_member.remove_current_enrollment(class_id)
            self._promote_waiting_member(fitness_class)
            return True

        return fitness_class.remove_from_waiting_list(member_id) is not None

    def assign_trainer_to_class(self, class_id: str, trainer_id: str | None = None) -> Trainer | None:
        """Attach a trainer to a class, using a specific trainer or the first compatible available trainer."""
        fitness_class = self.classes.get(class_id)
        if fitness_class is None:
            return None

        if trainer_id is not None:
            trainer = self.trainers.get(trainer_id)
            if trainer is None or not trainer.is_available(fitness_class.get_schedule_slot()):
                return None
            self._attach_trainer_to_class(trainer, fitness_class)
            return trainer

        for trainer in self.trainers.values():
            if not _trainer_can_teach_class(trainer, fitness_class):
                continue
            self._attach_trainer_to_class(trainer, fitness_class)
            return trainer

        return None

    def remove_trainer_from_class(self, class_id: str) -> bool:
        """Detach the current trainer from a class and clean up both sides of the relationship."""
        fitness_class = self.classes.get(class_id)
        if fitness_class is None or fitness_class.get_trainer_id() is None:
            return False

        trainer = self.trainers.get(fitness_class.get_trainer_id())
        if trainer is None:
            fitness_class.clear_trainer()
            return False
        if not trainer.remove_class(class_id):
            return False
        fitness_class.clear_trainer()
        return True

    def create_personal_training_request(
        self,
        member_id: str,
        trainer_id: str,
        time_slot: TimeSlot,
        class_type: str = "Personal Training",
    ) -> PersonalTrainingRequest | None:
        """Create and store a pending personal-training request for a member and trainer."""
        member = self.members.get(member_id)
        trainer = self.trainers.get(trainer_id)
        if member is None or trainer is None:
            return None

        # Personal training starts as a pending request rather than an immediate booking
        # so that the same validation/promotion flow can be demonstrated in the simulation.
        request = PersonalTrainingRequest(
            request_id=f"PTR-{len(self.personal_training_requests) + 1:03d}",
            member_id=member_id,
            trainer_id=trainer_id,
            time_slot=time_slot,
            class_type=class_type,
        )
        self.personal_training_requests.append(request)
        member.add_personal_training_request(request)
        return request

    def promote_personal_training_request(self, request_id: str) -> FitnessClass | None:
        """Convert an approved personal-training request into a one-member scheduled class."""
        request = self._find_request(request_id)
        if request is None or request.get_status() != "pending":
            return None

        member = self.members.get(request.get_member_id())
        trainer = self.trainers.get(request.get_trainer_id())
        if member is None or trainer is None:
            request.set_status("rejected")
            return None
        # Personal training uses the same schedule-conflict rules as regular classes.
        if not member.can_attend(request.get_time_slot()):
            request.set_status("rejected")
            return None
        if not trainer.is_available(request.get_time_slot()):
            request.set_status("rejected")
            return None

        # Personal training is intentionally modeled as a regular class with capacity 1.
        # That keeps scheduling, trainer assignment, enrollment, and reporting inside one
        # unified class-management flow instead of inventing a second parallel booking system.
        class_id = f"PT-{len(self.classes) + 1:03d}"
        personal_training_class = FitnessClass(
            class_id=class_id,
            name=f"{request.get_class_type()} with {trainer.get_name()}",
            category="Personal Training",
            difficulty_level=member.get_fitness_level(),
            capacity=1,
            duration=60,
        )
        personal_training_class.set_schedule(request.get_time_slot())
        self.add_class(personal_training_class)
        self.assign_trainer_to_class(class_id, trainer.get_trainer_id())
        self.enroll_member_in_class(member.get_member_id(), class_id)

        request.set_status("approved")
        request.set_class_id(class_id)
        return personal_training_class

    def generate_schedule_report(self) -> dict[str, Any]:
        """Build a slot-by-slot schedule view and flag trainer overlaps in the resulting timetable."""
        schedule: dict[str, list[dict[str, Any]]] = {}
        conflicts: list[dict[str, Any]] = []

        for fitness_class in self.classes.values():
            slot = fitness_class.get_schedule_slot() or "Unscheduled"
            entry = {
                "class_id": fitness_class.get_class_id(),
                "name": fitness_class.get_name(),
                "trainer": self._trainer_name(fitness_class.get_trainer_id()),
            }
            schedule.setdefault(str(slot), []).append(entry)

        # The report does not try to fix conflicts. It only surfaces them so the
        # timetable can be inspected after assignments are made.
        for slot, entries in schedule.items():
            seen_pairs: set[tuple[str, str]] = set()
            for entry in entries:
                trainer_name = entry["trainer"]
                if trainer_name is None:
                    continue
                pair = (slot, trainer_name)
                if pair in seen_pairs:
                    conflicts.append(
                        {
                            "slot": slot,
                            "trainer": trainer_name,
                            "class_id": entry["class_id"],
                            "issue": "Trainer overlap",
                        }
                    )
                else:
                    seen_pairs.add(pair)

        return {"gym_name": self.name, "schedule": schedule, "conflicts": conflicts}

    def generate_class_summary_report(self) -> dict[str, Any]:
        """Summarize the current state of every class for display or reporting."""
        rows: list[dict[str, Any]] = []

        # Reports intentionally expose plain dictionaries so the presentation layer in
        # main.py can format tables without depending on internal object state.
        for fitness_class in self.classes.values():
            rows.append(
                {
                    "class_id": fitness_class.get_class_id(),
                    "name": fitness_class.get_name(),
                    "category": fitness_class.get_category(),
                    "difficulty_level": fitness_class.get_difficulty_level(),
                    "trainer": self._trainer_name(fitness_class.get_trainer_id()) or "Unassigned",
                    "schedule_slot": str(fitness_class.get_schedule_slot()) if fitness_class.get_schedule_slot() is not None else "Unscheduled",
                    "capacity": fitness_class.get_capacity(),
                    "enrolled": fitness_class.get_enrollment_count(),
                    "waiting": fitness_class.get_waiting_count(),
                }
            )

        return {"gym_name": self.name, "rows": rows}

    def search_classes(self, search_term: str) -> list[FitnessClass]:
        """Return classes whose name, category, difficulty, or trainer matches the search term."""
        normalized = search_term.strip().lower()
        results: list[FitnessClass] = []

        for fitness_class in self.classes.values():
            trainer_name = self._trainer_name(fitness_class.get_trainer_id()) or ""
            searchable_values = [
                fitness_class.get_name(),
                fitness_class.get_category(),
                str(fitness_class.get_difficulty_level()),
                trainer_name,
            ]
            if any(normalized in str(value).lower() for value in searchable_values):
                results.append(fitness_class)

        return results

    def generate_membership_report(self) -> dict[str, Any]:
        """Report member totals, active members, and the membership-type breakdown."""
        membership_counts: dict[str, int] = {}
        active_members = 0

        for member in self.members.values():
            membership_key = member.get_membership_type().strip().lower()
            membership_counts[membership_key] = membership_counts.get(membership_key, 0) + 1
            if member.has_active_enrollments():
                active_members += 1

        return {"gym_name": self.name, "total_members": len(self.members), "active_members": active_members, "membership_breakdown": membership_counts}

    def generate_trainer_statistics_report(self, month: str | None = None) -> dict[str, Any]:
        """Aggregate the per-trainer statistics provided by each trainer object."""
        # The month parameter is optional so the same method can support both all-time
        # and monthly views without duplicating the report pipeline.
        rows = [trainer.analyze_training_statistics(month) for trainer in self.trainers.values()]
        return {"gym_name": self.name, "report_month": month, "rows": rows}

    def generate_member_payment_report(self, month: str) -> dict[str, Any]:
        """Aggregate payment reports for all members in the gym for one billing month."""
        rows = [member.generate_payment_report(month) for member in self.members.values()]
        return {"gym_name": self.name, "billing_month": month, "rows": rows}

    def generate_equipment_report(self) -> dict[str, Any]:
        """Summarize the current equipment inventory and serviceability."""
        rows = [equipment.to_dict() for equipment in self.equipment.values()]
        return {"gym_name": self.name, "rows": rows}

    def generate_workout_plan_report(self) -> dict[str, Any]:
        """Summarize all stored workout plans with resolved names."""
        rows: list[dict[str, Any]] = []
        for workout_plan in self.workout_plans.values():
            summary = workout_plan.generate_summary(self.equipment, self.classes)
            member_id = workout_plan.get_member_id()
            trainer_id = workout_plan.get_trainer_id()
            summary["member_name"] = self.members[member_id].get_name() if member_id in self.members else "Unknown"
            summary["trainer_name"] = self.trainers[trainer_id].get_name() if trainer_id in self.trainers else "Unknown"
            rows.append(summary)
        return {"gym_name": self.name, "rows": rows}

    def _find_request(self, request_id: str) -> PersonalTrainingRequest | None:
        """Locate a personal-training request by ID."""
        for request in self.personal_training_requests:
            if request.get_request_id() == request_id:
                return request
        return None

    def _attach_trainer_to_class(self, trainer: Trainer, fitness_class: FitnessClass) -> None:
        """Synchronize trainer assignment on both the class and trainer objects."""
        if fitness_class.get_trainer_id() == trainer.get_trainer_id():
            return
        if fitness_class.get_trainer_id() is not None:
            self.remove_trainer_from_class(fitness_class.get_class_id())
        # The trainer object decides whether it can accept the class; Gym only coordinates
        # the two sides of the relationship and records the result on the class if successful.
        if trainer.assign_class(fitness_class):
            fitness_class.assign_trainer(trainer)

    def _promote_waiting_member(self, fitness_class: FitnessClass) -> None:
        """Move the first eligible waiting member into the class when a seat becomes available."""
        while fitness_class.has_capacity():
            waiting_member = fitness_class.next_waiting_member()
            if waiting_member is None:
                return

            # Waiting-list entries can become invalid over time. A member might lose eligibility,
            # disappear from the registry, or create a schedule conflict after joining the queue,
            # so promotion always re-checks the rules instead of trusting the original request.
            registered_member = self.members.get(waiting_member.get_member_id())
            if registered_member is None:
                fitness_class.remove_from_waiting_list(waiting_member.get_member_id())
                continue
            if not _member_is_suitable_for_class(registered_member, fitness_class):
                fitness_class.remove_from_waiting_list(waiting_member.get_member_id())
                continue
            if _member_has_schedule_conflict(registered_member, fitness_class):
                fitness_class.remove_from_waiting_list(waiting_member.get_member_id())
                continue

            if fitness_class.add_enrolled_member(registered_member):
                # Promotion is not complete until the member's own schedule snapshot is updated too.
                registered_member.add_current_enrollment(fitness_class)
            return

    def _trainer_name(self, trainer_id: str | None) -> str | None:
        """Resolve a trainer ID to the trainer's display name."""
        if trainer_id is None:
            return None
        trainer = self.trainers.get(trainer_id)
        if trainer is None:
            return None
        return trainer.get_name()

    def _required_equipment_is_usable(self, member: Member, equipment_ids: list[str]) -> bool:
        """Ensure each required equipment item exists and is safe for the member."""
        for equipment_id in equipment_ids:
            equipment = self.equipment.get(equipment_id)
            if equipment is None:
                return False
            # Fitness level is checked here so an advanced plan cannot quietly rely on unsafe equipment.
            if not equipment.can_be_used_by(member):
                return False
        return True

    def _recommended_classes_are_suitable(self, member: Member, class_ids: list[str]) -> bool:
        """Ensure each class recommendation exists and matches the member's level."""
        for class_id in class_ids:
            fitness_class = self.classes.get(class_id)
            if fitness_class is None:
                return False
            if not _member_is_suitable_for_class(member, fitness_class):
                return False
        return True

    def _recommended_classes_have_conflicts(self, class_ids: list[str]) -> bool:
        """Reject weekly plans that recommend overlapping scheduled classes."""
        scheduled_classes = [self.classes[class_id] for class_id in class_ids if class_id in self.classes]
        for index, fitness_class in enumerate(scheduled_classes):
            if fitness_class.get_schedule_slot() is None:
                continue
            for other_class in scheduled_classes[index + 1:]:
                if other_class.get_schedule_slot() is None:
                    continue
                # A weekly plan should be realistically followable. If two recommended classes
                # overlap, the member could never complete the plan as written.
                if fitness_class.overlaps_with(other_class.get_schedule_slot()):
                    return True
        return False

    def promote_from_waiting_list(self, class_id: str) -> Member | None:
        """Promote one member from a class waiting list and return the promoted member, if any."""
        fitness_class = self.classes.get(class_id)
        if fitness_class is None:
            return None

        waiting_member = fitness_class.next_waiting_member()
        if waiting_member is None:
            return None

        # Compare enrollment snapshots before and after promotion to identify who actually got the seat.
        before = set(fitness_class.get_enrolled_member_ids())
        self._promote_waiting_member(fitness_class)
        after = set(fitness_class.get_enrolled_member_ids())
        promoted_ids = after - before
        if not promoted_ids:
            return None
        promoted_id = promoted_ids.pop()
        return self.members.get(promoted_id)
