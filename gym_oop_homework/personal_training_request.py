import sys
import os


from time_slot import TimeSlot

class PersonalTrainingRequest:
    def __init__(
        self,
        request_id: str,
        member_id: str,
        trainer_id: str,
        time_slot: TimeSlot,
        class_type: str,
        status: str = "pending",
        class_id: str | None = None,
    ) -> None:
        self.request_id = request_id
        self.member_id = member_id
        self.trainer_id = trainer_id
        self.time_slot = time_slot
        self.class_type = class_type
        self.status = status
        self.class_id = class_id

    def get_request_id(self) -> str:
        return self.request_id

    def get_member_id(self) -> str:
        return self.member_id

    def get_trainer_id(self) -> str:
        return self.trainer_id

    def get_time_slot(self) -> TimeSlot:
        return self.time_slot

    def get_class_type(self) -> str:
        return self.class_type

    def get_status(self) -> str:
        return self.status

    def get_class_id(self) -> str | None:
        return self.class_id

    def set_status(self, status: str) -> None:
        self.status = status

    def set_class_id(self, class_id: str | None) -> None:
        self.class_id = class_id
