"""Discrete-event engine for the festival.

``Festival.run`` keeps a min-heap of future events. It repeatedly pops the
earliest one, moves the clock to its time and calls ``event.handle(festival)``,
which updates the state and schedules follow-up events. Events are never deleted
from the heap: a handler re-checks the state and does nothing if its event has
gone stale (the group already left, the day was reset, ...).

The event graph and the event-handling flowcharts in ``docs/diagrams`` follow the
event classes at the bottom of this file one to one.
"""

import heapq
import random
from collections import defaultdict

from . import config as C
from . import sampler as S
from .entities import (
    VISITOR_TYPES,
    BodyArtStation,
    ChargingStation,
    ConcertStage,
    DJStage,
    Entrance,
    MerchTent,
    PhotoStation,
    Restaurant,
    Station,
    Venue,
    Visitor,
)


def day_close(t: float) -> float:
    """20:00 on the day that time t belongs to."""
    return C.DAY1_CLOSE if t < C.DAY1_CLOSE else C.DAY2_CLOSE


def in_lunch_window(t: float) -> bool:
    return C.LUNCH_START <= t % C.DAY_LEN <= C.LUNCH_END


class Festival:
    """Venues, event heap and statistics of one two-day replication.

    Scenario settings (the knobs the improvement alternatives turn) are passed to
    the constructor; ``experiments.build_festival`` maps alternatives onto them.
    """

    def __init__(self, *, auto_gates=False, capacity_mult=1.0, photo_stations=C.PHOTO_STATIONS,
                 artists=C.BODYART_ARTISTS, band_shirt_prob=0.30, mainstage_g=3,
                 lunch_prob=C.LUNCH_PROB, unsat_prob=C.DISLIKE_DISH_PROB,
                 arrival_multiplier=1.0, start_satisfaction=C.SATISFACTION_INIT) -> None:
        self.entrance = Entrance(C.ENTRANCE_CLERKS, auto_gates)
        self.main_stage = ConcertStage(C.MAINSTAGE, C.MAINSTREAM,
                                       round(C.MAINSTAGE_CAPACITY * capacity_mult),
                                       C.MAINSTAGE_BREAK, S.mainstage_duration,
                                       far_leavers=C.MAINSTAGE_FAR_COUNT)
        self.main_stage.g_weight = mainstage_g
        self.side_stage = ConcertStage(C.SIDESTAGE, C.INDIE,
                                       round(C.SIDESTAGE_CAPACITY * capacity_mult),
                                       C.SIDESTAGE_BREAK, S.sidestage_duration)
        self.dj_stage = DJStage(round(C.DJSTAGE_CAPACITY * capacity_mult))
        self.photo_station = PhotoStation(photo_stations)
        self.charging_station = ChargingStation()
        self.merch_tent = MerchTent(band_shirt_prob=band_shirt_prob)
        self.body_art = BodyArtStation(artists)
        self.restaurants = [Restaurant(n) for n in (C.BURGER, C.PIZZA, C.ASIAN)]

        self.stages: list[Venue] = [self.main_stage, self.side_stage, self.dj_stage]
        self.stations: list[Station] = [self.photo_station, self.charging_station,
                                        self.merch_tent, self.body_art]
        self._stage_by_genre = {s.genre: s for s in self.stages}
        self._station_by_name = {s.name: s for s in self.stations}

        self.lunch_prob = lunch_prob
        self.unsat_prob = unsat_prob
        self.arrival_multiplier = arrival_multiplier
        self.start_satisfaction = start_satisfaction
        self.reset()

    # ---- lookups --------------------------------------------------------- #

    def stage_for(self, genre: str) -> Venue:
        return self._stage_by_genre[genre]

    def station(self, name: str) -> Station:
        return self._station_by_name[name]

    def all_venues(self) -> list[Venue]:
        return [self.entrance, *self.stages, *self.stations, *self.restaurants]

    # ---- state ----------------------------------------------------------- #

    def reset(self) -> None:
        self.reset_venues()
        self.events: list = []
        self.seq = 0                                 # FIFO tie-break for same-time events
        self.now = 0.0
        self.visitors: list[Visitor] = []

        # Metrics
        self.people_arrived = 0
        self.people_entered = 0
        self.people_counted = 0                      # entered and later left
        self.satisfaction_total = 0.0
        self.income = defaultdict(float)             # by stream
        self.income_by_type = defaultdict(float)     # by (visitor type, stream)
        self.sat_by_cause = defaultdict(float)       # summed person-level change
        self.sat_by_type = {cls.name: [0.0, 0] for cls in VISITOR_TYPES}
        self.entered_by_type = defaultdict(int)
        self.gate_waits: list[tuple[float, float]] = []   # (arrival time, wait)
        self.abandoned = defaultdict(int)            # groups, by station
        self.served = defaultdict(int)               # groups, by venue
        self.people_ate = 0

        # Optional time series, recorded only by run(track=True)
        self.track = False
        self.present_sat = [0.0, 0]
        self.sat_series: list = []
        self.income_series: list = []
        self.entry_series: list = []                 # (time, people admitted so far)
        self.queue_samples: list = []

    def reset_venues(self) -> None:
        for venue in self.all_venues():
            venue.reset()

    @property
    def total_income(self) -> float:
        return sum(self.income.values())

    # ---- engine ---------------------------------------------------------- #

    def schedule(self, event: "Event") -> None:
        if event.time <= C.FESTIVAL_CLOSE:
            event.seq = self.seq
            self.seq += 1
            heapq.heappush(self.events, event)

    def run(self, seed: int | None = None, track: bool = False) -> dict:
        """Simulate both festival days once and return the replication's metrics."""
        if seed is not None:
            random.seed(seed)
        S.reset()
        self.reset()
        self.track = track
        self.schedule(DayEndEvent(C.DAY1_CLOSE))
        self.schedule(FestivalEndEvent(C.FESTIVAL_CLOSE))
        for cls in VISITOR_TYPES:
            t = cls.next_arrival(0.0, self.arrival_multiplier)
            if t is not None:
                self.schedule(ArrivalEvent(t, cls()))
        if track:
            self.schedule(SnapshotEvent(0.0))
        while self.events:
            event = heapq.heappop(self.events)
            self.now = event.time
            event.handle(self)
        return self.metrics()

    def metrics(self) -> dict:
        n = self.people_counted
        return {
            "avg_satisfaction": self.satisfaction_total / n if n else 0.0,
            "total_income": self.total_income,
            "total_visitors": self.people_entered,
            "people_arrived": self.people_arrived,
            "turned_away": self.people_arrived - self.people_entered,
            "mean_gate_wait": (sum(w for _, w in self.gate_waits) / len(self.gate_waits)
                               if self.gate_waits else 0.0),
            "abandonments": sum(self.abandoned.values()),
            "people_ate": self.people_ate,
        }

    # ---- bookkeeping ----------------------------------------------------- #

    def add_income(self, amount: float, visitor: Visitor, stream: str) -> None:
        self.income[stream] += amount
        self.income_by_type[(visitor.name, stream)] += amount
        if self.track:
            self.income_series.append((self.now, self.total_income))

    def record_satisfaction(self, cause: str, realised: float) -> None:
        self.sat_by_cause[cause] += realised
        if self.track:
            self.present_sat[0] += realised
            self._sat_point()

    def _sat_point(self) -> None:
        s, n = self.present_sat
        if n:
            self.sat_series.append((self.now, s / n))

    def schedule_artist_break(self, station: BodyArtStation, artist: int, length: float) -> None:
        self.schedule(ArtistBackEvent(self.now + length, station, artist))


# =========================================================================== #
# Movement rules shared by several events
# =========================================================================== #

def start_gate_service(f: Festival, visitor: Visitor) -> bool:
    """Start ticket scan + security if a clerk is free and it can end before closing."""
    if f.entrance.idle == 0:
        return False
    service = f.entrance.service_time()
    if f.now + service >= day_close(f.now):
        return False
    f.entrance.idle -= 1
    f.gate_waits.append((visitor.arrival_time, f.now - visitor.arrival_time))
    f.schedule(EntryEvent(f.now + service, visitor))
    return True


def enter_festival(f: Festival, visitor: Visitor) -> None:
    price, with_lodging = visitor.ticket_price()
    visitor.init_satisfaction(f.start_satisfaction)
    visitor.entered = True
    visitor.paid_lodging = with_lodging
    visitor.status = "INSIDE"
    visitor.wants_lunch = S.bernoulli(f.lunch_prob)
    f.add_income(price * visitor.group_size, visitor, "Tickets & lodging")
    f.people_entered += visitor.group_size
    f.entered_by_type[visitor.name] += visitor.group_size
    if f.track:
        f.entry_series.append((f.now, f.people_entered))
        f.present_sat[0] += sum(visitor.satisfactions)
        f.present_sat[1] += visitor.group_size
        f._sat_point()


def route_next(f: Festival, visitor: Visitor) -> None:
    """After every activity: lunch if it is time, otherwise the next venue, otherwise home."""
    if visitor.exited:
        return
    if visitor.wants_lunch and not visitor.has_eaten and in_lunch_window(f.now):
        go_to_lunch(f, visitor)
        return
    venue = visitor.choose_next_activity(f)
    if venue is None:
        leave(f, visitor)
    else:
        join_queue(f, visitor, venue)


def join_queue(f: Festival, visitor: Visitor, venue: Venue) -> None:
    visitor.status = "QUEUED"
    visitor.venue = venue
    visitor.queue_token += 1
    venue.queue.push(visitor, f.now)
    if isinstance(venue, ConcertStage):
        try_start_show(f, venue)
    elif isinstance(venue, DJStage):
        admit_dj(f, venue)
    else:                                         # patience only applies at stations
        f.schedule(AbandonEvent(f.now + visitor.max_wait, visitor, venue, visitor.queue_token))
        admit_station(f, venue)


def leave(f: Festival, visitor: Visitor) -> None:
    if visitor.exited:
        return
    visitor.exited = True
    visitor.status = "LEFT"
    if not visitor.entered:
        return                                     # never got past the gate
    total = sum(visitor.satisfactions)
    f.people_counted += visitor.group_size
    f.satisfaction_total += total
    f.sat_by_type[visitor.name][0] += total
    f.sat_by_type[visitor.name][1] += visitor.group_size
    if f.track:
        f.present_sat[0] -= total
        f.present_sat[1] -= visitor.group_size
        f._sat_point()


def try_start_show(f: Festival, stage: ConcertStage) -> None:
    if stage.show_end is not None or not len(stage.queue):
        return
    if f.now < stage.next_show_at:
        return                                     # StageReadyEvent will come back
    duration = stage.duration_sampler()
    if f.now + duration >= day_close(f.now):
        return                                     # no full show fits before closing
    for visitor in stage.fill_seats():
        visitor.status = "WATCHING"
    stage.show_end = f.now + duration
    f.schedule(ShowEndEvent(stage.show_end, stage))
    if stage.far_leavers:
        f.schedule(FarSeatsLeaveEvent(f.now + C.MAINSTAGE_FAR_LEAVE_AFTER, stage, stage.show_end))


def finish_show(f: Festival, visitor: Visitor, stage: Venue) -> None:
    visitor.roll_each_member(
        lambda: S.performance_satisfaction_delta(stage.g_weight, f.now), "Shows")
    f.served[stage.name] += 1
    visitor.complete_activity(stage)
    route_next(f, visitor)


def admit_dj(f: Festival, dj: DJStage) -> None:
    while (visitor := dj.next_fitting()) is not None:
        stay = S.djstage_duration()
        if f.now + stay >= day_close(f.now):
            break
        dj.queue.remove(visitor)
        dj.occupancy += visitor.group_size
        visitor.status = "WATCHING"
        f.schedule(DJLeaveEvent(f.now + stay, visitor, dj))


def admit_station(f: Festival, station: Station) -> None:
    while len(station.queue) and station.idle:
        visitor = station.queue.peek()
        duration = station.service_time(visitor)
        if f.now + duration >= day_close(f.now):
            break
        server = station.acquire()
        station.queue.pop()
        visitor.status = "IN_SERVICE"
        f.schedule(ServiceEndEvent(f.now + duration, visitor, station, server))


def go_to_lunch(f: Festival, visitor: Visitor) -> None:
    restaurant = f.restaurants[(C.BURGER, C.PIZZA, C.ASIAN).index(S.restaurant_choice())]
    visitor.status = "AT_LUNCH"
    visitor.venue = restaurant
    visitor.has_eaten = True                       # one lunch per day, eaten or skipped
    restaurant.queue.push(visitor, f.now)
    serve_next_diner(f, restaurant)


def serve_next_diner(f: Festival, restaurant: Restaurant) -> None:
    """Start the cashier on the next group; groups that can no longer be served
    before closing give up on lunch and carry on."""
    while not restaurant.busy and len(restaurant.queue):
        visitor = restaurant.queue.pop()
        duration = restaurant.service_time()
        if f.now + duration >= day_close(f.now):
            visitor.status = "INSIDE"
            route_next(f, visitor)
            continue
        restaurant.busy = True
        f.add_income(restaurant.bill(visitor), visitor, "Food")
        f.people_ate += visitor.group_size
        f.schedule(FoodReadyEvent(f.now + duration, visitor, restaurant))


# =========================================================================== #
# Events
# =========================================================================== #

class Event:
    """Ordered by time, then ``priority`` (lower first), then scheduling order."""

    priority = 0

    def __init__(self, time: float) -> None:
        self.time = float(time)
        self.seq = 0

    def __lt__(self, other: "Event") -> bool:
        return (self.time, self.priority, self.seq) < (other.time, other.priority, other.seq)

    def handle(self, f: Festival) -> None:
        raise NotImplementedError


class ArrivalEvent(Event):
    """A group reaches the gate. It schedules the next arrival of its own type (the
    stream stops by itself when the arrival window closes) and joins the gate queue."""

    def __init__(self, time: float, visitor: Visitor) -> None:
        super().__init__(time)
        self.visitor = visitor

    def handle(self, f: Festival) -> None:
        cls = type(self.visitor)
        nxt = cls.next_arrival(f.now, f.arrival_multiplier)
        if nxt is not None:
            f.schedule(ArrivalEvent(nxt, cls()))
        v = self.visitor
        v.festival = f
        v.arrival_time = f.now
        v.arrival_day = 1 if f.now < C.DAY1_CLOSE else 2
        f.visitors.append(v)
        f.people_arrived += v.group_size
        f.entrance.queue.push(v, f.now)
        if f.entrance.queue.peek() is v and start_gate_service(f, v):
            f.entrance.queue.pop()


class EntryEvent(Event):
    """Ticket scan and security done: pay, enter, go to the first activity; the clerk
    takes the next group in the gate queue."""

    def __init__(self, time: float, visitor: Visitor) -> None:
        super().__init__(time)
        self.visitor = visitor

    def handle(self, f: Festival) -> None:
        f.entrance.idle += 1
        enter_festival(f, self.visitor)
        route_next(f, self.visitor)
        if len(f.entrance.queue) and start_gate_service(f, f.entrance.queue.peek()):
            f.entrance.queue.pop()


class ShowEndEvent(Event):
    """A timed show ends: every group rates it and moves on; the next show can start
    after the stage's break."""

    def __init__(self, time: float, stage: ConcertStage) -> None:
        super().__init__(time)
        self.stage = stage

    def handle(self, f: Festival) -> None:
        stage = self.stage
        if stage.show_end != self.time:
            return                                 # stale: the day was reset
        audience = stage.audience
        stage.audience, stage.occupancy, stage.show_end = [], 0, None
        stage.next_show_at = f.now + stage.break_time
        f.schedule(StageReadyEvent(stage.next_show_at, stage))
        for visitor in audience:
            finish_show(f, visitor, stage)


class StageReadyEvent(Event):
    """The break between shows is over."""

    def __init__(self, time: float, stage: ConcertStage) -> None:
        super().__init__(time)
        self.stage = stage

    def handle(self, f: Festival) -> None:
        try_start_show(f, self.stage)


class FarSeatsLeaveEvent(Event):
    """15 minutes into a MainStage show, each of the 10 groups seated furthest from
    the stage walks out with probability 0.5; freed seats are refilled from the queue."""

    def __init__(self, time: float, stage: ConcertStage, show_end: float) -> None:
        super().__init__(time)
        self.stage = stage
        self.show_end = show_end

    def handle(self, f: Festival) -> None:
        stage = self.stage
        if stage.show_end != self.show_end:
            return
        leavers = [v for v in stage.audience[-stage.far_leavers:]
                   if S.bernoulli(C.MAINSTAGE_FAR_LEAVE_PROB)]
        for visitor in leavers:
            stage.remove(visitor)
        for visitor in stage.fill_seats():
            visitor.status = "WATCHING"
        for visitor in leavers:
            finish_show(f, visitor, stage)


class DJLeaveEvent(Event):
    """A group's time at the DJ stage is up; the space goes to whoever fits next."""

    def __init__(self, time: float, visitor: Visitor, dj: DJStage) -> None:
        super().__init__(time)
        self.visitor = visitor
        self.dj = dj

    def handle(self, f: Festival) -> None:
        if self.visitor.status != "WATCHING" or self.visitor.venue is not self.dj:
            return
        self.dj.occupancy -= self.visitor.group_size
        finish_show(f, self.visitor, self.dj)
        admit_dj(f, self.dj)


class ServiceEndEvent(Event):
    """A station finishes serving a group: apply the station's effect, free the
    server, send the group on and serve the next one in line."""

    def __init__(self, time: float, visitor: Visitor, station: Station, server: int) -> None:
        super().__init__(time)
        self.visitor = visitor
        self.station = station
        self.server = server

    def handle(self, f: Festival) -> None:
        visitor, station = self.visitor, self.station
        if visitor.status != "IN_SERVICE" or visitor.venue is not station:
            return
        station.serve_effect(visitor, f)
        f.served[station.name] += 1
        station.release(self.server, f)
        visitor.complete_activity(station)
        route_next(f, visitor)
        admit_station(f, station)


class ArtistBackEvent(Event):
    """A body-art artist returns from a 15-minute break."""

    def __init__(self, time: float, station: BodyArtStation, artist: int) -> None:
        super().__init__(time)
        self.station = station
        self.artist = artist

    def handle(self, f: Festival) -> None:
        if self.artist in self.station.on_break:     # not stale (the day was not reset)
            self.station.return_artist(self.artist)
            admit_station(f, self.station)


class AbandonEvent(Event):
    """Patience runs out in a station queue: the group leaves the line with a
    satisfaction penalty and moves on. The token ties the event to one specific
    wait, so it is ignored once the group has been served or has moved."""

    def __init__(self, time: float, visitor: Visitor, station: Station, token: int) -> None:
        super().__init__(time)
        self.visitor = visitor
        self.station = station
        self.token = token

    def handle(self, f: Festival) -> None:
        v = self.visitor
        if v.queue_token != self.token or v.status != "QUEUED" or v.venue is not self.station:
            return
        if not self.station.queue.remove(v):
            return
        f.abandoned[self.station.name] += 1
        v.change_all(-v.abandon_penalty, "Abandoned queues")
        v.complete_activity(self.station)          # they gave up on this station
        route_next(f, v)


class FoodReadyEvent(Event):
    """The order is ready: the group starts eating, the cashier takes the next group."""

    def __init__(self, time: float, visitor: Visitor, restaurant: Restaurant) -> None:
        super().__init__(time)
        self.visitor = visitor
        self.restaurant = restaurant

    def handle(self, f: Festival) -> None:
        if self.visitor.status != "AT_LUNCH" or self.visitor.venue is not self.restaurant:
            return                                 # stale: the day was reset
        self.restaurant.busy = False
        self.visitor.status = "EATING"
        f.served["Food court"] += 1
        f.schedule(MealEndEvent(f.now + S.meal_duration(), self.visitor))
        serve_next_diner(f, self.restaurant)


class MealEndEvent(Event):
    """Each member may have disliked the dish; then the group carries on."""

    def __init__(self, time: float, visitor: Visitor) -> None:
        super().__init__(time)
        self.visitor = visitor

    def handle(self, f: Festival) -> None:
        v = self.visitor
        if v.status != "EATING":
            return
        v.roll_each_member(
            lambda: -C.DISLIKE_DISH_PENALTY if S.bernoulli(f.unsat_prob) else 0.0, "Food")
        v.status = "INSIDE"
        route_next(f, v)


class DayEndEvent(Event):
    """20:00 on day 1. Everyone not staying overnight leaves and is counted; groups
    still waiting at the gate are turned away. All venues are cleared, stayers who
    have not paid for lodging buy it, and day 2 starts for them at once."""

    priority = -1                                  # before any same-time event

    def handle(self, f: Festival) -> None:
        stayers = []
        for v in f.visitors:
            if v.exited:
                continue
            if v.entered and v.stays_overnight():
                stayers.append(v)
            else:
                leave(f, v)
        f.reset_venues()
        for v in stayers:
            v.status = "INSIDE"
            v.venue = None
            v.has_eaten = False
            v.wants_lunch = S.bernoulli(f.lunch_prob)
            if not v.paid_lodging:
                f.add_income(C.PRICE_LODGING_ADDON * v.group_size, v, "Tickets & lodging")
                v.paid_lodging = True
            route_next(f, v)


class FestivalEndEvent(Event):
    """20:00 on day 2: everyone still inside leaves and is counted."""

    priority = -1

    def handle(self, f: Festival) -> None:
        for v in f.visitors:
            leave(f, v)


class SnapshotEvent(Event):
    """Diagnostics only: record every queue length every 10 minutes."""

    priority = -2

    def handle(self, f: Festival) -> None:
        f.queue_samples.append({"time": f.now, **{v.name: v.queue.people for v in f.all_venues()}})
        if f.now + 10 <= C.FESTIVAL_CLOSE:
            f.schedule(SnapshotEvent(f.now + 10))
