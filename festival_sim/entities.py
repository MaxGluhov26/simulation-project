"""Visitors (the moving entities) and venues (the places they queue for).

A visitor object is one *entity*: a group that always moves together. Each
member keeps their own satisfaction score, so festival-wide averages are taken
per person, not per group.

Venue behaviour lives on the venue classes themselves: every station knows how to
sample its own service time and what happens when it finishes serving a group,
so the event engine never has to branch on a station's name.
"""

import heapq
import math
import random
from typing import Optional

from . import config as C
from . import sampler as S


# =========================================================================== #
# Queue
# =========================================================================== #

class FifoQueue:
    """FIFO queue ordered by (join time, insertion counter)."""

    def __init__(self) -> None:
        self._heap: list = []
        self._counter = 0
        self.people = 0                               # people waiting, all groups

    def push(self, visitor: "Visitor", t: float) -> None:
        heapq.heappush(self._heap, (t, self._counter, visitor))
        self._counter += 1
        self.people += visitor.group_size

    def peek(self) -> "Visitor":
        return self._heap[0][2]

    def pop(self) -> "Visitor":
        visitor = heapq.heappop(self._heap)[2]
        self.people -= visitor.group_size
        return visitor

    def in_order(self) -> list["Visitor"]:
        return [item[2] for item in sorted(self._heap)]

    def remove(self, target: "Visitor") -> bool:
        n0 = len(self._heap)
        self._heap = [item for item in self._heap if item[2] is not target]
        if len(self._heap) == n0:
            return False
        heapq.heapify(self._heap)
        self.people -= target.group_size
        return True

    def reset(self) -> None:
        self._heap.clear()
        self._counter = 0
        self.people = 0

    def __len__(self) -> int:
        return len(self._heap)


def pick_shortest_queue(venues: list["Venue"]) -> "Venue":
    """The venue with the fewest people waiting; ties broken at random."""
    shortest = min(v.queue.people for v in venues)
    return random.choice([v for v in venues if v.queue.people == shortest])


# =========================================================================== #
# Visitors
# =========================================================================== #

class Visitor:
    """Base entity. Subclasses define their size, patience, arrival process and
    itinerary; the engine only calls the methods below."""

    name = "Visitor"
    max_wait = 0.0                     # patience in station queues (minutes)
    abandon_penalty = 0.0
    arrival_windows: list = []          # [(start, end)] in absolute minutes

    def __init__(self, group_size: int) -> None:
        self.group_size = group_size
        self.satisfactions: list[float] = []      # per member, set at the gate
        self.festival = None

        self.arrival_time = 0.0
        self.arrival_day = 1
        self.status = "ARRIVING"
        self.venue: Optional["Venue"] = None       # where the group is right now
        self.queue_token = 0                       # invalidates stale abandonment events
        self.design: Optional[str] = None          # body-art design being drawn

        self.entered = False
        self.exited = False
        self.paid_lodging = False
        self.wants_lunch = False
        self.has_eaten = False

    # ---- arrival process ------------------------------------------------- #

    @staticmethod
    def interarrival() -> float:
        raise NotImplementedError

    @classmethod
    def next_arrival(cls, t: float, speedup: float = 1.0) -> Optional[float]:
        """First arrival after t inside an open window, or None once the windows close."""
        for start, end in cls.arrival_windows:
            base = max(t, start)
            if base > end:
                continue
            candidate = base + cls.interarrival() / speedup
            if candidate <= end:
                return candidate
        return None

    # ---- satisfaction ---------------------------------------------------- #

    def init_satisfaction(self, value: float) -> None:
        self.satisfactions = [value] * self.group_size

    @property
    def satisfaction(self) -> float:
        return sum(self.satisfactions) / len(self.satisfactions)

    def _apply(self, i: int, delta: float) -> float:
        old = self.satisfactions[i]
        new = min(C.SATISFACTION_MAX, max(C.SATISFACTION_MIN, old + delta))
        self.satisfactions[i] = new
        return new - old

    def change_member(self, i: int, delta: float, cause: str) -> None:
        self.festival.record_satisfaction(cause, self._apply(i, delta))

    def change_all(self, delta: float, cause: str) -> None:
        self.festival.record_satisfaction(
            cause, sum(self._apply(i, delta) for i in range(self.group_size)))

    def roll_each_member(self, draw, cause: str) -> None:
        """An independent draw per member (each person experiences it separately)."""
        self.festival.record_satisfaction(
            cause, sum(self._apply(i, draw()) for i in range(self.group_size)))

    # ---- itinerary ------------------------------------------------------- #

    def ticket_price(self) -> tuple[int, bool]:
        """(price per person, lodging included) charged at the gate."""
        return C.PRICE_ENTRANCE, False

    def choose_next_activity(self, festival) -> Optional["Venue"]:
        raise NotImplementedError

    def complete_activity(self, venue: "Venue") -> None:
        raise NotImplementedError

    def stays_overnight(self) -> bool:
        return False


class FriendsGroup(Visitor):
    """3-6 friends arriving on day 1, 09:00-13:00. One show of each genre, then every
    station, always the shortest queue first. 70% plan to stay overnight and buy the
    ticket + lodging bundle at the gate."""

    name = "FriendsGroup"
    max_wait = 15.0
    abandon_penalty = 2.0
    arrival_windows = [(C.OPEN, C.ONE_PM)]

    def __init__(self) -> None:
        super().__init__(S.friends_group_size())
        self.plans_to_stay = S.bernoulli(0.7)
        self.shows_left = {C.MAINSTREAM: 1, C.INDIE: 1, C.ELECTRONIC: 1}
        self.stations_left = [C.PHOTO, C.CHARGING, C.MERCH, C.BODYART]   # a list: fixed order keeps runs reproducible

    @staticmethod
    def interarrival() -> float:
        return S.friends_interarrival()

    def ticket_price(self):
        if self.plans_to_stay:
            return C.PRICE_ENTRANCE_WITH_LODGING, True
        return C.PRICE_ENTRANCE, False

    def choose_next_activity(self, festival):
        shows = [festival.stage_for(g) for g, n in self.shows_left.items() if n]
        if shows:
            return pick_shortest_queue(shows)
        if self.stations_left:
            return pick_shortest_queue([festival.station(s) for s in self.stations_left])
        return None

    def complete_activity(self, venue):
        if venue.is_show:
            self.shows_left[venue.genre] -= 1
        else:
            if venue.name in self.stations_left:
                self.stations_left.remove(venue.name)

    def stays_overnight(self) -> bool:
        return self.plans_to_stay


class Couple(Visitor):
    """Two people arriving 10:00-16:00 on either day. Alternate show / station, each
    chosen uniformly at random, and skip electronic music. A couple that came on
    day 1 stays for day 2 if its satisfaction is above 7 at closing time."""

    name = "Couple"
    max_wait = 20.0
    abandon_penalty = 1.5
    arrival_windows = [(C.TEN_AM, C.FOUR_PM), (C.DAY2_OPEN + C.TEN_AM, C.DAY2_OPEN + C.FOUR_PM)]

    def __init__(self) -> None:
        super().__init__(2)
        self.next_is_show = True

    @staticmethod
    def interarrival() -> float:
        return S.couple_interarrival()

    def choose_next_activity(self, festival):
        if self.next_is_show:
            return random.choice([festival.main_stage, festival.side_stage])
        return random.choice(festival.stations)

    def complete_activity(self, venue):
        self.next_is_show = not venue.is_show

    def stays_overnight(self) -> bool:
        return self.arrival_day == 1 and self.satisfaction > 7.0


class Single(Visitor):
    """One person, one day (09:00-16:00 on either day). Merch tent first, then two
    mainstream, two indie and one electronic show, shortest queue first."""

    name = "Single"
    max_wait = 20.0
    abandon_penalty = 1.0
    arrival_windows = [(C.OPEN, C.FOUR_PM), (C.DAY2_OPEN, C.DAY2_OPEN + C.FOUR_PM)]

    def __init__(self) -> None:
        super().__init__(1)
        self.needs_merch = True
        self.shows_left = {C.MAINSTREAM: 2, C.INDIE: 2, C.ELECTRONIC: 1}

    @staticmethod
    def interarrival() -> float:
        return S.single_interarrival()

    def choose_next_activity(self, festival):
        if self.needs_merch:
            return festival.merch_tent
        shows = [festival.stage_for(g) for g, n in self.shows_left.items() if n]
        return pick_shortest_queue(shows) if shows else None

    def complete_activity(self, venue):
        if venue.name == C.MERCH:
            self.needs_merch = False
        elif venue.is_show:
            self.shows_left[venue.genre] -= 1


VISITOR_TYPES = (FriendsGroup, Couple, Single)


# =========================================================================== #
# Venues
# =========================================================================== #

class Venue:
    is_show = False

    def __init__(self, name: str, genre: Optional[str] = None) -> None:
        self.name = name
        self.genre = genre
        self.queue = FifoQueue()

    def reset(self) -> None:
        self.queue.reset()


class ConcertStage(Venue):
    """A stage with timed shows: seats are filled from the queue, the show runs for a
    sampled time, then the stage takes a fixed break. Optionally, ``far_leavers``
    groups seated furthest away may walk out early (the MainStage rule)."""

    is_show = True

    def __init__(self, name, genre, capacity, break_time, duration_sampler,
                 far_leavers: int = 0) -> None:
        super().__init__(name, genre)
        self.capacity = capacity
        self.break_time = break_time
        self.duration_sampler = duration_sampler
        self.far_leavers = far_leavers
        self.g_weight = C.GENRE_WEIGHT[genre]
        self.reset()

    def reset(self) -> None:
        super().reset()
        self.audience: list[Visitor] = []            # in seating order, front to back
        self.occupancy = 0
        self.show_end: Optional[float] = None        # None when no show is running
        self.next_show_at = 0.0

    def fill_seats(self) -> list[Visitor]:
        """Seat as many people as possible in FIFO order. A group that does not fit
        is passed over so that a smaller group behind it can use the last seats;
        groups are never split (brief: 'admit the maximum number possible')."""
        admitted = []
        for visitor in self.queue.in_order():
            if visitor.group_size <= self.capacity - self.occupancy:
                self.queue.remove(visitor)
                self.audience.append(visitor)
                self.occupancy += visitor.group_size
                admitted.append(visitor)
        return admitted

    def remove(self, visitor: Visitor) -> None:
        self.audience.remove(visitor)
        self.occupancy -= visitor.group_size


class DJStage(Venue):
    """Continuous electronic venue holding at most ``capacity`` people; every group
    stays for its own sampled time (acceptance-rejection)."""

    is_show = True

    def __init__(self, capacity: int = C.DJSTAGE_CAPACITY) -> None:
        super().__init__(C.DJSTAGE, C.ELECTRONIC)
        self.capacity = capacity
        self.g_weight = C.GENRE_WEIGHT[C.ELECTRONIC]
        self.occupancy = 0

    def reset(self) -> None:
        super().reset()
        self.occupancy = 0

    def next_fitting(self) -> Optional[Visitor]:
        """First group in line that fits in the free space."""
        free = self.capacity - self.occupancy
        return next((v for v in self.queue.in_order() if v.group_size <= free), None)


class Station(Venue):
    """A service point with ``servers`` identical servers and one shared queue.

    Only a count of idle servers is kept. Subclasses supply the service-time
    distribution and the effect of being served (income and/or satisfaction).
    """

    def __init__(self, name: str, servers: int) -> None:
        super().__init__(name)
        self.servers = servers
        self.reset()

    def reset(self) -> None:
        super().reset()
        self.idle = self.servers

    def acquire(self) -> Optional[int]:
        """Take an idle server; returns a server id or None."""
        if self.idle == 0:
            return None
        self.idle -= 1
        return 0

    def release(self, server: int, festival) -> None:
        self.idle += 1

    def service_time(self, visitor: Visitor) -> float:
        raise NotImplementedError

    def serve_effect(self, visitor: Visitor, festival) -> None:
        """What happens to the group (and the till) when service ends."""


class PhotoStation(Station):
    def __init__(self, servers: int = C.PHOTO_STATIONS) -> None:
        super().__init__(C.PHOTO, servers)

    def service_time(self, visitor):
        return S.photo_duration()

    def serve_effect(self, visitor, festival):
        for i in range(visitor.group_size):
            if S.bernoulli(0.7):                          # likes it, buys a print
                visitor.change_member(i, +2.0, "Photo station")
                festival.add_income(C.PRICE_PHOTO_PRINT, visitor, "Stands")
            elif S.bernoulli(0.5):
                visitor.change_member(i, -0.5, "Photo station")


class ChargingStation(Station):
    """Phone charging: no income and no satisfaction effect, it only takes time."""

    def __init__(self, servers: int = C.CHARGING_SLOTS) -> None:
        super().__init__(C.CHARGING, servers)

    def service_time(self, visitor):
        return S.charging_duration(S.charging_battery_percent())


class MerchTent(Station):
    def __init__(self, servers: int = C.MERCH_REGISTERS, band_shirt_prob: float = 0.3) -> None:
        super().__init__(C.MERCH, servers)
        self.band_shirt_prob = band_shirt_prob

    def service_time(self, visitor):
        return S.merch_service_time()

    def serve_effect(self, visitor, festival):
        spend = sum(S.merch_basket(self.band_shirt_prob) for _ in range(visitor.group_size))
        festival.add_income(spend, visitor, "Stands")


class BodyArtStation(Station):
    """Body-art artists. Each artist must rest 15 minutes after every 10 designs,
    so artists are tracked individually here (unlike the other stations)."""

    def __init__(self, servers: int = C.BODYART_ARTISTS) -> None:
        super().__init__(C.BODYART, servers)

    def reset(self) -> None:
        super().reset()
        self.idle_artists = list(range(self.servers))
        self.on_break: set[int] = set()
        self.designs_done = [0] * self.servers

    def acquire(self):
        if not self.idle_artists:
            return None
        self.idle -= 1
        return self.idle_artists.pop(0)

    def release(self, artist, festival):
        self.designs_done[artist] += 1
        if self.designs_done[artist] % C.BODYART_BREAK_EVERY == 0:
            self.on_break.add(artist)
            festival.schedule_artist_break(self, artist, C.BODYART_BREAK_LEN)
        else:
            self.return_artist(artist)

    def return_artist(self, artist: int) -> None:
        self.on_break.discard(artist)
        self.idle += 1
        self.idle_artists.append(artist)

    def service_time(self, visitor):
        visitor.design = S.bodyart_choice()
        return S.bodyart_duration(visitor.design)

    def serve_effect(self, visitor, festival):
        visitor.roll_each_member(lambda: S.bodyart_satisfaction(visitor.design), "Body art")


class Entrance(Venue):
    """Ticket scan then security check, handled by a pool of clerks. With automatic
    gates the ticket scan disappears from the service time."""

    def __init__(self, clerks: int = C.ENTRANCE_CLERKS, auto_gates: bool = False) -> None:
        super().__init__("Entrance")
        self.clerks = clerks
        self.auto_gates = auto_gates
        self.idle = clerks

    def service_time(self) -> float:
        if self.auto_gates:
            return S.security_check_time()
        return S.ticket_scan_time() + S.security_check_time()

    def reset(self) -> None:
        super().reset()
        self.idle = self.clerks


class Restaurant(Venue):
    """A food-court restaurant with one cashier (order + payment), followed by a
    preparation time that depends on the restaurant."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.busy = False

    def reset(self) -> None:
        super().reset()
        self.busy = False

    def service_time(self) -> float:
        return S.food_counter_time() + S.food_prep_time(self.name)

    def bill(self, visitor: Visitor) -> int:
        if self.name == C.PIZZA:
            if visitor.group_size == 1:
                return C.FOOD_PRICE_PIZZA_PERSONAL
            return C.FOOD_PRICE_PIZZA_FAMILY * math.ceil(visitor.group_size / 3)
        if self.name == C.BURGER:
            return C.FOOD_PRICE_BURGER * visitor.group_size
        return C.FOOD_PRICE_ASIAN * visitor.group_size
