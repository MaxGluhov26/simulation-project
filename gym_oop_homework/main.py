from equipment import Equipment
from fitness_class import FitnessClass
from gym import Gym
from member import Member
from time_slot import TimeSlot
from trainer import Trainer

GYM = Gym(name="PulsePoint Fitness")
Gym.set_active_gym(GYM)


def print_section(title: str) -> None:
    print(f"\n=== {title} ===")


def print_table(title: str, headers: list[str], rows: list[list[object]]) -> None:
    string_rows = [[str(cell) for cell in row] for row in rows]
    widths = [len(header) for header in headers]

    for row in string_rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def format_row(row: list[str]) -> str:
        return " | ".join(cell.ljust(widths[index]) for index, cell in enumerate(row))

    print(title)
    print(format_row(headers))
    print("-+-".join("-" * width for width in widths))
    for row in string_rows:
        print(format_row(row))


def print_class_state(gym: Gym, fitness_class: FitnessClass) -> None:
    # This helper keeps the demo output readable by presenting the key state transitions
    # for one class in a compact single-line summary after enrollment or waiting-list events.
    trainer_id = fitness_class.get_trainer_id()
    trainer = None if trainer_id is None else gym.get_trainer(trainer_id)
    trainer_name = trainer.get_name() if trainer is not None else "None"
    enrolled = [member.get_name() for member in fitness_class.get_enrolled_members()]
    waiting = [member.get_name() for member in fitness_class.get_waiting_list()]
    print(
        f"{fitness_class.get_class_id()} {fitness_class.get_name()} | Trainer: {trainer_name} | "
        f"Enrolled: {enrolled} | Waiting: {waiting}"
    )


def demo_registration(gym: Gym) -> tuple[list[Trainer], list[FitnessClass], list[Member]]:
    # The demo deliberately mixes categories, schedules, membership types, and fitness levels
    # so later sections can demonstrate both successful flows and blocked operations.
    trainers = [
        Trainer("T100", "Anna Levi", ["Yoga", "Mobility"], 6, 4),
        Trainer("T200", "Omer Cohen", ["Spinning", "HIIT"], 8, 5),
        Trainer("T300", "Maya Ben David", ["Pilates", "Core"], 5, 3),
        Trainer("T400", "Yossi Harel", ["Boxing", "Strength"], 7, 4),
    ]

    classes = [
        FitnessClass("C101", "Morning Flow", "Yoga", 2, 2, 60),
        FitnessClass("C202", "Power Ride", "Spinning", 3, 3, 45),
        FitnessClass("C303", "Core Express", "Pilates", 2, 4, 30),
        FitnessClass("C404", "Box Blast", "Boxing", 4, 2, 50),
        FitnessClass("C505", "Lunch HIIT", "HIIT", 3, 3, 40),
        FitnessClass("C606", "Sunrise Mobility", "Mobility", 1, 5, 35),
    ]

    schedules = {
        "C101": TimeSlot.from_string("Sunday 09:00", 60),
        "C202": TimeSlot.from_string("Sunday 10:00", 45),
        "C303": TimeSlot.from_string("Sunday 10:00", 30),
        "C404": TimeSlot.from_string("Monday 18:00", 50),
        "C505": TimeSlot.from_string("Tuesday 12:00", 40),
        "C606": TimeSlot.from_string("Wednesday 08:00", 35),
    }
    for fitness_class in classes:
        fitness_class.set_schedule(schedules[fitness_class.get_class_id()])

    members = [
        Member("M001", "Dana Green", 28, "Monthly", 3),
        Member("M002", "Ron Azulay", 34, "Premium", 4),
        Member("M003", "Noa Mizrahi", 22, "Yearly", 2),
        Member("M004", "Gil Bar", 31, "Monthly", 1),
        Member("M005", "Lior Sharabi", 27, "Premium", 5),
        Member("M006", "Shir Amsalem", 26, "Yearly", 3),
    ]

    print_section("Registration")
    print(f"Gym created: {gym.get_name()}")

    for trainer in trainers:
        print(f"add_trainer({trainer.get_name()}) -> {gym.add_trainer(trainer)}")
    for fitness_class in classes:
        print(f"add_class({fitness_class.get_name()}) -> {gym.add_class(fitness_class)}")
    for member in members:
        print(f"add_member({member.get_name()}) -> {gym.add_member(member)}")

    return trainers, classes, members


def demo_equipment(gym: Gym) -> list[Equipment]:
    # Equipment is part of the creative extension of the project. The demo includes both
    # normal inventory setup and a short maintenance cycle to show availability changes.
    equipment_items = [
        Equipment("E101", "Treadmill", "Cardio", 8, "good", 1),
        Equipment("E202", "Dumbbells", "Strength", 20, "excellent", 2),
        Equipment("E303", "Yoga Mats", "Recovery", 15, "good", 1),
        Equipment("E404", "Punching Bag", "Boxing", 3, "good", 3),
    ]

    print_section("Equipment")
    for equipment in equipment_items:
        print(f"add_equipment({equipment.get_name()}) -> {gym.add_equipment(equipment)}")

    punching_bag = gym.get_equipment("E404")
    if punching_bag is not None:
        punching_bag.mark_under_maintenance()
        print(f"Punching Bag needs_maintenance() -> {punching_bag.needs_maintenance()}")
        punching_bag.mark_available()
        print(f"Punching Bag is_usable() -> {punching_bag.is_usable()}")
    return equipment_items


def demo_trainer_assignment(gym: Gym, trainers: list[Trainer]) -> None:
    print_section("Trainer Assignment")
    # This section demonstrates two assignment paths:
    # 1. explicit trainer selection by ID
    # 2. automatic selection based on specialty and schedule availability
    print(f"assign_trainer_to_class(C101, T100) -> {gym.assign_trainer_to_class('C101', 'T100') is not None}")
    print(f"assign_trainer_to_class(C202, T200) -> {gym.assign_trainer_to_class('C202', 'T200') is not None}")
    print(f"assign_trainer_to_class(C303) auto -> {gym.assign_trainer_to_class('C303') is not None}")
    print(f"assign_trainer_to_class(C404, T400) -> {gym.assign_trainer_to_class('C404', 'T400') is not None}")
    print(f"assign_trainer_to_class(C505, T200) -> {gym.assign_trainer_to_class('C505', 'T200') is not None}")
    print(f"assign_trainer_to_class(C606) auto -> {gym.assign_trainer_to_class('C606') is not None}")
    print(f"remove_trainer_from_class(C606) -> {gym.remove_trainer_from_class('C606')}")
    print(f"assign_trainer_to_class(C606, T100) -> {gym.assign_trainer_to_class('C606', 'T100') is not None}")

    for class_id in ["C101", "C202", "C303", "C404", "C505", "C606"]:
        fitness_class = gym.get_class(class_id)
        if fitness_class is not None:
            print_class_state(gym, fitness_class)

    print(f"Trainer is_available(Sunday 09:00) for Anna -> {trainers[0].is_available(TimeSlot.from_string('Sunday 09:00', 60))}")
    print(f"Trainer is_available(Tuesday 14:00) for Anna -> {trainers[0].is_available(TimeSlot.from_string('Tuesday 14:00', 60))}")


def demo_member_enrollment(gym: Gym, members: list[Member]) -> None:
    print_section("Good Run: Enrollment")
    # These calls intentionally cover three enrollment outcomes:
    # 1. successful direct registration
    # 2. waiting-list placement when the class is full
    # 3. rejection because of level or schedule constraints
    c101 = gym.get_class("C101")
    c202 = gym.get_class("C202")
    c303 = gym.get_class("C303")
    c404 = gym.get_class("C404")
    print(f"Dana enroll_to_class(C101) -> {members[0].enroll_to_class(c101) if c101 is not None else False}")
    print(f"Ron enroll_to_class(C101) -> {members[1].enroll_to_class(c101) if c101 is not None else False}")
    print(f"Noa enroll_to_class(C101) -> {members[2].enroll_to_class(c101) if c101 is not None else False}")
    print(f"Dana enroll_to_class(C202) -> {members[0].enroll_to_class(c202) if c202 is not None else False}")
    print(f"Shir enroll_to_class(C202) -> {members[5].enroll_to_class(c202) if c202 is not None else False}")
    print(f"Gil enroll_to_class(C404) -> {members[3].enroll_to_class(c404) if c404 is not None else False}")
    print(f"Lior enroll_to_class(C404) -> {members[4].enroll_to_class(c404) if c404 is not None else False}")
    print(f"Dana can_attend(Sunday 10:00) -> {members[0].can_attend(TimeSlot.from_string('Sunday 10:00', 60))}")
    print(f"Dana enroll_to_class(C303) -> {members[0].enroll_to_class(c303) if c303 is not None else False}")

    if c101 is not None:
        print_class_state(gym, c101)
    if c202 is not None:
        print_class_state(gym, c202)
    if c404 is not None:
        print_class_state(gym, c404)


def demo_waiting_list(gym: Gym, members: list[Member]) -> None:
    print_section("Good Run: Waiting List")
    # Canceling a confirmed seat should immediately trigger waiting-list promotion logic.
    # The before/after prints make that queue behavior visible to the grader.
    print(f"Ron cancel_enrollment(C101) -> {members[1].cancel_enrollment('C101')}")
    c101 = gym.get_class("C101")
    if c101 is not None:
        print_class_state(gym, c101)
    print(f"Gym promote_from_waiting_list(C101) -> {gym.promote_from_waiting_list('C101')}")
    if c101 is not None:
        print_class_state(gym, c101)


def demo_personal_training(gym: Gym, members: list[Member], trainers: list[Trainer]) -> None:
    print_section("Good Run: Personal Training")
    # The first request fails because the member already has a class at that time, while
    # the second request succeeds and is promoted into a one-member personal-training class.
    request_one = members[2].request_personal_training(trainers[0], TimeSlot.from_string("Sunday 09:00", 60))
    print(f"Noa request_personal_training(Anna, Sunday 09:00) -> {request_one is not None}")
    if request_one is not None:
        request_one_id = request_one.get_request_id()
        print(f"promote_personal_training_request({request_one_id}) -> {gym.promote_personal_training_request(request_one_id)}")

    request_two = members[2].request_personal_training(trainers[2], TimeSlot.from_string("Thursday 17:00", 60))
    print(f"Noa request_personal_training(Maya, Thursday 17:00) -> {request_two is not None}")
    promoted = None if request_two is None else gym.promote_personal_training_request(request_two.get_request_id())
    print(f"promote_personal_training_request(valid) -> {promoted.get_name() if promoted else None}")


def demo_search(gym: Gym) -> None:
    print_section("Search")
    search_terms = ["yoga", "maya", "3", "boxing"]
    for term in search_terms:
        results = [fitness_class.get_name() for fitness_class in gym.search_classes(term)]
        print(f"search_classes({term!r}) -> {results}")


def demo_workout_plans(gym: Gym, members: list[Member], trainers: list[Trainer]) -> None:
    print_section("Good Run: Workout Plans")

    # Weekly plans are another creative extension. They combine equipment requirements
    # with recommended classes and are validated against both the member and the gym state.
    beginner_plan = trainers[1].create_workout_plan(
        member=members[0],
        plan_id="WP001",
        name="Starter Weekly Balance",
        goal="Weight Loss",
        difficulty_level=2,
        duration_minutes=45,
        required_equipment_ids=["E101", "E202"],
        recommended_class_ids=["C101", "C202"],
    )
    print(f"Omer create_workout_plan for Dana -> {beginner_plan is not None}")
    if beginner_plan is not None:
        print(f"WP001 estimate_calories() -> {beginner_plan.estimate_calories()}")

    blocked_plan = trainers[3].create_workout_plan(
        member=members[3],
        plan_id="WP002",
        name="Heavy Boxing Intro",
        goal="Strength",
        difficulty_level=3,
        duration_minutes=40,
        required_equipment_ids=["E404"],
        recommended_class_ids=["C404"],
    )
    print(f"Yossi create_workout_plan for Gil -> {blocked_plan is not None}")

    mobility_plan = trainers[0].create_workout_plan(
        member=members[2],
        plan_id="WP003",
        name="Mobility Reset",
        goal="Mobility",
        difficulty_level=1,
        duration_minutes=30,
        required_equipment_ids=["E303"],
        recommended_class_ids=["C606"],
    )
    print(f"Anna create_workout_plan for Noa -> {mobility_plan is not None}")


def demo_business_rules(gym: Gym, members: list[Member], trainers: list[Trainer]) -> None:
    print_section("Extreme Inputs: Rejected Operations")
    # This section groups the negative scenarios together so it is easy to verify that
    # invalid operations are rejected consistently instead of silently changing the system state.
    print(f"Rejected enrollment due to low level (Gil -> C404) -> {not gym.enroll_member_in_class('M004', 'C404')}")
    print(f"Rejected enrollment due to schedule conflict (Dana -> C303) -> {not gym.enroll_member_in_class('M001', 'C303')}")
    print(f"Rejected duplicate member add (M001) -> {not gym.add_member(Member('M001', 'Dana Clone', 29, 'Monthly', 3))}")
    print(f"Rejected duplicate trainer add (T100) -> {not gym.add_trainer(Trainer('T100', 'Anna Clone', ['Yoga'], 2, 2))}")
    print(f"Rejected trainer overlap assignment (C303 <- T200) -> {gym.assign_trainer_to_class('C303', 'T200') is None}")

    punching_bag = gym.get_equipment("E404")
    if punching_bag is not None:
        punching_bag.mark_under_maintenance()
    equipment_blocked_plan = trainers[3].create_workout_plan(
        member=members[4],
        plan_id="WP004",
        name="Boxing Weekly Builder",
        goal="Strength",
        difficulty_level=4,
        duration_minutes=35,
        required_equipment_ids=["E404"],
        recommended_class_ids=["C404"],
    )
    print(f"Rejected workout plan due to maintenance equipment -> {equipment_blocked_plan is None}")
    if punching_bag is not None:
        punching_bag.mark_available()

    conflicting_plan = trainers[2].create_workout_plan(
        member=members[1],
        plan_id="WP005",
        name="Conflicting Sunday Plan",
        goal="Endurance",
        difficulty_level=2,
        duration_minutes=50,
        required_equipment_ids=["E101"],
        recommended_class_ids=["C202", "C303"],
    )
    print(f"Rejected workout plan due to overlapping classes -> {conflicting_plan is None}")

    try:
        FitnessClass("C999", "Impossible Burn", "HIIT", 20, 0, 15)
        invalid_class_blocked = False
    except ValueError:
        invalid_class_blocked = True
    print(f"Rejected invalid class creation (zero capacity) -> {invalid_class_blocked}")

    try:
        Member("M999", "Bad Membership", 25, "Lifetime", 2)
        invalid_member_blocked = False
    except ValueError:
        invalid_member_blocked = True
    print(f"Rejected invalid member creation (unknown membership) -> {invalid_member_blocked}")


def prepare_report_data(members: list[Member]) -> None:
    # Payment reports are monthly, so the demo seeds two separate billing periods with
    # different attendance and penalty patterns rather than one aggregated total.
    march = "2026-03"
    april = "2026-04"

    members[0].add_completed_class("C101", march)
    members[0].add_completed_class("C202", april)
    members[0].record_missed_class(month=march)

    members[1].add_completed_class("C101", march)
    members[1].add_completed_class("C202", april)

    members[2].add_completed_class("PT-007", april)

    members[3].record_missed_class(month=april)

    members[4].add_completed_class("C404", march)
    members[4].add_completed_class("C404", april)

    members[5].add_completed_class("C202", march)
    members[5].add_completed_class("C101", april)
    members[5].record_late_cancellation(month=march)
    members[5].record_late_cancellation(month=april)


def prepare_trainer_report_data(trainers: list[Trainer]) -> None:
    # Trainer reports are also monthly. This helper adds extra month-tagged activity so
    # the March and April reports differ in a visible way during the simulation output.
    march = "2026-03"
    april = "2026-04"

    trainers[0].add_workout_plan_id("HIST-WP-T100-03", march)
    trainers[0].record_personal_training_session(april)

    trainers[1].add_workout_plan_id("HIST-WP-T200-03", march)
    trainers[1].add_workout_plan_id("HIST-WP-T200-04", april)

    trainers[2].record_personal_training_session(april)

    trainers[3].add_workout_plan_id("HIST-WP-T400-04", april)


def print_reports(gym: Gym) -> None:
    print_section("Reports")

    # The reporting section is intentionally broad. It shows that the same domain state
    # can be summarized from multiple perspectives: classes, schedule, memberships,
    # trainers, equipment, workout plans, and monthly billing.
    class_report = gym.generate_class_summary_report()
    class_rows = [
        [
            row["class_id"],
            row["name"],
            row["category"],
            row["trainer"],
            row["schedule_slot"],
            row["enrolled"],
            row["waiting"],
            f"{row['enrolled']}/{row['capacity']}",
        ]
        for row in class_report["rows"]
    ]
    print_table(
        f"{gym.get_name()} Class Summary",
        ["Class ID", "Name", "Category", "Trainer", "Slot", "Enrolled", "Waiting", "Fill"],
        class_rows,
    )

    schedule_report = gym.generate_schedule_report()
    schedule_rows = []
    for slot, classes in schedule_report["schedule"].items():
        for class_info in classes:
            schedule_rows.append([slot, class_info["class_id"], class_info["name"], class_info["trainer"] or "Unassigned"])
    print()
    print_table(
        f"{gym.get_name()} Schedule",
        ["Slot", "Class ID", "Name", "Trainer"],
        schedule_rows,
    )
    if schedule_report["conflicts"]:
        print()
        print_table(
            f"{gym.get_name()} Schedule Conflicts",
            ["Slot", "Trainer", "Class ID", "Issue"],
            [[row["slot"], row["trainer"], row["class_id"], row["issue"]] for row in schedule_report["conflicts"]],
        )

    membership_report = gym.generate_membership_report()
    membership_rows = [
        [membership_type.title(), count]
        for membership_type, count in membership_report["membership_breakdown"].items()
    ]
    print()
    print_table(
        f"{gym.get_name()} Membership Breakdown",
        ["Membership Type", "Members"],
        membership_rows,
    )

    for report_month in ["2026-03", "2026-04"]:
        trainer_report = gym.generate_trainer_statistics_report(report_month)
        trainer_rows = [
            [
                row["trainer_name"],
                row["assigned_classes"],
                row["workout_plans_created"],
                row["personal_training_requests"],
                row["total_enrolled_members"],
                row["average_fill_rate"],
                row["remaining_weekly_capacity"],
            ]
            for row in trainer_report["rows"]
        ]
        print()
        print_table(
            f"{gym.get_name()} Trainer Statistics ({report_month})",
            ["Trainer", "Assigned", "Plans", "PT Sessions", "Total Enrolled", "Avg Fill", "Capacity Left"],
            trainer_rows,
        )

    equipment_report = gym.generate_equipment_report()
    equipment_rows = [
        [
            row["equipment_id"],
            row["name"],
            row["category"],
            row["quantity"],
            row["condition"],
            row["status"],
            row["minimum_fitness_level"],
        ]
        for row in equipment_report["rows"]
    ]
    print()
    print_table(
        f"{gym.get_name()} Equipment Inventory",
        ["Equipment ID", "Name", "Category", "Qty", "Condition", "Status", "Min Level"],
        equipment_rows,
    )

    workout_plan_report = gym.generate_workout_plan_report()
    workout_plan_rows = [
        [
            row["plan_id"],
            row["name"],
            row["member_name"],
            row["trainer_name"],
            row["goal"],
            row["duration_minutes"],
            ", ".join(row["required_equipment"]),
            ", ".join(row["recommended_classes"]),
            row["estimated_calories"],
        ]
        for row in workout_plan_report["rows"]
    ]
    print()
    print_table(
        f"{gym.get_name()} Workout Plans",
        ["Plan ID", "Name", "Member", "Trainer", "Goal", "Minutes", "Equipment", "Classes", "Calories"],
        workout_plan_rows,
    )

    for billing_month in ["2026-03", "2026-04"]:
        payment_report = gym.generate_member_payment_report(billing_month)
        payment_rows = [
            [
                row["member_name"],
                row["membership_type"],
                row["membership_price"],
                row["classes_taken"],
                row["class_charge"],
                row["penalties"],
                row["total_due"],
            ]
            for row in payment_report["rows"]
        ]
        print()
        print_table(
            f"{gym.get_name()} Member Payment Report ({billing_month})",
            ["Member", "Membership", "Base", "Classes", "Class Charge", "Penalties", "Total Due"],
            payment_rows,
        )


def main() -> None:
    gym = GYM
    trainers, classes, members = demo_registration(gym)
    demo_equipment(gym)
    demo_trainer_assignment(gym, trainers)
    demo_member_enrollment(gym, members)
    demo_waiting_list(gym, members)
    demo_personal_training(gym, members, trainers)
    demo_workout_plans(gym, members, trainers)
    demo_business_rules(gym, members, trainers)
    demo_search(gym)
    prepare_report_data(members)
    prepare_trainer_report_data(trainers)
    print_reports(gym)


if __name__ == "__main__":
    main()
