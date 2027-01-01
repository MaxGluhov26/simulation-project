"""Render the event graph and the event-handling flowcharts (needs Graphviz `dot`).

    python scripts/make_diagrams.py
"""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "diagrams"
sys.path.insert(0, str(ROOT))

STYLE = """
  graph [fontname="Helvetica", bgcolor="white", pad=0.3, nodesep=0.45, ranksep=0.55];
  node  [fontname="Helvetica", fontsize=13, color="#1f2937", penwidth=1.4];
  edge  [fontname="Helvetica", fontsize=11, color="#4b5563", fontcolor="#374151", penwidth=1.2];
"""

EVENT_GRAPH = """digraph G {
  %s
  rankdir=TB;
  node [shape=ellipse, style=filled, fillcolor="#eef2ff"];
  start [label="Festival opens\\n(t = 0)", shape=doublecircle, fillcolor="#e5e7eb", fontsize=11];
  Arrival [label="Arrival\\n(FriendsGroup / Couple / Single)"];
  Entry [label="Entry\\n(gate service ends)"];
  route [label="choose next\\nactivity", shape=diamond, fillcolor="#fef3c7", fontsize=12];
  ShowEnd [label="ShowEnd\\n(Main / Side stage)"];
  StageReady [label="StageReady\\n(break over)"];
  FarSeats [label="FarSeatsLeave\\n(MainStage, +15 min)"];
  DJLeave [label="DJLeave"];
  ServiceEnd [label="ServiceEnd\\n(Photo / Charging /\\nMerch / BodyArt)"];
  ArtistBack [label="ArtistBack\\n(break over)"];
  Abandon [label="Abandon\\n(patience runs out)"];
  FoodReady [label="FoodReady\\n(cashier done)"];
  MealEnd [label="MealEnd"];
  DayEnd [label="DayEnd\\n(day 1, 20:00)", fillcolor="#fee2e2"];
  FestivalEnd [label="FestivalEnd\\n(day 2, 20:00)", fillcolor="#fee2e2"];
  exit [label="leave festival\\n(metrics recorded)", shape=box, style="rounded,filled", fillcolor="#e5e7eb"];

  start -> Arrival [label="first arrival\\nof each type"];
  start -> DayEnd [style=dashed]; start -> FestivalEnd [style=dashed];
  Arrival -> Arrival [label=" next arrival ~ Exp"];
  Arrival -> Entry [label=" clerk free"];
  Entry -> Entry [label=" next in gate queue"];
  Entry -> route;
  route -> ShowEnd [label=" show starts"];
  route -> FarSeats [label=" MainStage show starts", fontsize=10];
  route -> DJLeave [label=" admitted"];
  route -> ServiceEnd [label=" server free"];
  route -> Abandon [label=" joins station queue", fontsize=10];
  route -> FoodReady [label=" lunch 13-15"];
  route -> exit [label=" itinerary done"];
  ShowEnd -> StageReady [label=" +break"];
  StageReady -> ShowEnd [label=" next show"];
  StageReady -> FarSeats;
  ShowEnd -> route; FarSeats -> route; DJLeave -> route; ServiceEnd -> route;
  Abandon -> route; MealEnd -> route;
  DJLeave -> DJLeave [label=" next group fits"];
  ServiceEnd -> ServiceEnd [label=" next in line"];
  ServiceEnd -> ArtistBack [label=" 10th design"];
  ArtistBack -> ServiceEnd;
  FoodReady -> MealEnd [label=" ~U(15,35)"];
  FoodReady -> FoodReady [label=" next diner"];
  DayEnd -> route [label=" stayers start day 2"];
  DayEnd -> exit [label=" everyone else"];
  FestivalEnd -> exit;
}""" % STYLE

FLOW_STYLE = STYLE + """
  node [shape=box, style="rounded,filled", fillcolor="#f8fafc"];
"""

OVERVIEW = """digraph G {
  %s
  rankdir=LR; nodesep=0.35; ranksep=0.55;
  node [shape=box, style="rounded,filled", fillcolor="#eef2ff", fontsize=20, margin="0.22,0.14"];
  arrive [label="Arrive"]; gate [label="Gate queue\\n5 clerks"]; next [label="Choose next\\nactivity", fillcolor="#fef3c7"];
  shows [label="3 stages"]; stations [label="4 stations"]; food [label="Food court"]; leave [label="Leave"];
  arrive -> gate -> next;
  next -> shows; next -> stations; next -> food;
  shows -> next; stations -> next; food -> next;
  next -> leave;
}""" % STYLE

ARRIVAL = """digraph G {
  %s
  start [label="ArrivalEvent(t, group)", shape=oval, fillcolor="#eef2ff"];
  sample [label="Sample interarrival time X\\nfor the group's type (Exp, inverse transform)"];
  win [label="Is t + X inside an\\narrival window of this type?", shape=diamond, fillcolor="#fef3c7"];
  sched [label="Schedule ArrivalEvent(t + X, new group)"];
  reg [label="Register the group, record arrival time,\\njoin the gate queue"];
  front [label="Group is first in line\\nand a clerk is idle?", shape=diamond, fillcolor="#fef3c7"];
  serv [label="Sample service time S\\n(ticket scan + security check)"];
  fits [label="t + S before 20:00?", shape=diamond, fillcolor="#fef3c7"];
  go [label="Clerk busy, record gate wait,\\nschedule EntryEvent(t + S)"];
  wait [label="Stay in the gate queue\\n(next EntryEvent will pick it up)"];
  end [label="End", shape=oval, fillcolor="#e5e7eb"];
  start -> sample -> win;
  win -> sched [label=" yes"]; win -> reg [label=" no: stream stops"];
  sched -> reg -> front;
  front -> serv [label=" yes"]; front -> wait [label=" no"];
  serv -> fits; fits -> go [label=" yes"]; fits -> wait [label=" no"];
  go -> end; wait -> end;
}""" % FLOW_STYLE

SERVICE_END = """digraph G {
  %s
  start [label="ServiceEndEvent(t, group, station, server)", shape=oval, fillcolor="#eef2ff"];
  stale [label="Is the group still\\nbeing served here?", shape=diamond, fillcolor="#fef3c7"];
  effect [label="station.serve_effect()\\nPhoto: +2 & buy print (0.7) / -0.5 (0.15)\\nMerch: sample basket, add income\\nBodyArt: per-member satisfaction draw"];
  rel [label="station.release(server)"];
  brk [label="BodyArt artist reached\\n10 designs?", shape=diamond, fillcolor="#fef3c7"];
  ab [label="Artist on break:\\nschedule ArtistBackEvent(t + 15)"];
  idle [label="Server becomes idle"];
  route [label="Mark station visited,\\nroute group: lunch / next venue / leave"];
  next [label="Queue not empty and\\na server idle?", shape=diamond, fillcolor="#fef3c7"];
  samp [label="Sample service time D\\nfor the first group in line"];
  fits [label="t + D before 20:00?", shape=diamond, fillcolor="#fef3c7"];
  sch [label="Take a server, schedule\\nServiceEndEvent(t + D)"];
  end [label="End", shape=oval, fillcolor="#e5e7eb"];
  start -> stale; stale -> end [label=" no (stale)"];
  stale -> effect [label=" yes"]; effect -> rel -> brk;
  brk -> ab [label=" yes"]; brk -> idle [label=" no"];
  ab -> route; idle -> route; route -> next;
  next -> samp [label=" yes"]; next -> end [label=" no"];
  samp -> fits; fits -> sch [label=" yes"]; fits -> end [label=" no"];
  sch -> next;
}""" % FLOW_STYLE

SHOW_END = """digraph G {
  %s
  start [label="ShowEndEvent(t, stage)", shape=oval, fillcolor="#eef2ff"];
  stale [label="Is this the show\\nthe stage is running?", shape=diamond, fillcolor="#fef3c7"];
  clear [label="Empty the stage,\\nnext show allowed at t + break"];
  ready [label="Schedule StageReadyEvent(t + break)"];
  loop [label="For each group in the audience", shape=box, style="rounded,filled,dashed"];
  rate [label="Each member: with p = 0.5\\n+(G-1)/2 + (T-1)/19, else -1"];
  done [label="Mark genre seen,\\nroute group: lunch / next venue / leave"];
  end [label="End", shape=oval, fillcolor="#e5e7eb"];
  start -> stale; stale -> end [label=" no (stale)"];
  stale -> clear [label=" yes"]; clear -> ready -> loop -> rate -> done;
  done -> loop [label=" next group", style=dashed];
  done -> end [label=" all done"];
}""" % FLOW_STYLE


D = 'shape=diamond, style=filled, fillcolor="#fef3c7"'
OVAL = 'shape=oval, style=filled, fillcolor="#eef2ff"'
E_ = 'shape=oval, style=filled, fillcolor="#e5e7eb"'


def flow(body: str) -> str:
    return "digraph G {" + FLOW_STYLE + body + "}"


ROUTING = flow(f"""
  start [label="route_next(group)\\nafter every activity", {OVAL}];
  gone [label="Already left?", {D}];
  lunch [label="Wants lunch, not eaten yet,\\nand it is 13:00-15:00?", {D}];
  eat [label="go_to_lunch()"];
  pick [label="visitor.choose_next_activity()\\nFriends: unseen genres first, then stations, shortest queue\\nCouple: alternate show / station at random\\nSingle: merch first, then shows, shortest queue"];
  none [label="Anything left?", {D}];
  leave [label="leave(): record satisfaction"];
  join [label="join_queue(venue)"];
  kind [label="What kind of venue?", {D}];
  show [label="try_start_show()"]; dj [label="admit_dj()"];
  station [label="Schedule AbandonEvent(now + patience),\\nthen admit_station()"];
  end [label="End", {E_}];
  start -> gone; gone -> end [label=" yes"]; gone -> lunch [label=" no"];
  lunch -> eat [label=" yes"]; lunch -> pick [label=" no"]; pick -> none;
  none -> leave [label=" no"]; none -> join [label=" yes"]; join -> kind;
  kind -> show [label=" timed stage"]; kind -> dj [label=" DJ stage"]; kind -> station [label=" station"];
  eat -> end; leave -> end; show -> end; dj -> end; station -> end;
""")

LUNCH = flow(f"""
  start [label="go_to_lunch(group)", {OVAL}];
  pick [label="Choose restaurant once per group\\nburger 3/8, pizza 1/4, Asian 3/8"];
  queue [label="Join the single cashier's queue"];
  free [label="Cashier free?", {D}];
  time [label="Sample order time N(5, 1.5)\\n+ preparation time for this kitchen"];
  fits [label="Ready before 20:00?", {D}];
  skip [label="Skip lunch,\\nroute to next activity"];
  pay [label="Charge the bill\\n(pizza: family tray per 3 people)"];
  ready [label="FoodReadyEvent: cashier takes the next group,\\ngroup eats U(15, 35) minutes"];
  done [label="MealEndEvent: each member dislikes\\nthe dish with p = 0.4 (-0.6)"];
  route [label="route_next()", {E_}];
  wait [label="Wait in line", {E_}];
  start -> pick -> queue -> free; free -> wait [label=" no"]; free -> time [label=" yes"];
  time -> fits; fits -> skip [label=" no"]; fits -> pay [label=" yes"];
  pay -> ready -> done -> route; skip -> route;
""")

CHARGING = flow(f"""
  start [label="Group joins the charging queue\\npatience timer starts", {OVAL}];
  free [label="One of 150 chargers free\\n(one per group)?", {D}];
  wait [label="Wait; AbandonEvent fires\\nif patience runs out", {E_}];
  battery [label="Battery level b ~ N(40, 15), clamped to [0, 99]\\nBox-Muller"];
  alpha [label="alpha = 100 / (100 - b)\\nT = 40 (1 - (1 - U)^(1 / alpha))"];
  fits [label="t + T before 20:00?", {D}];
  late [label="Not started: stays in line", {E_}];
  sched [label="Take a charger, schedule ServiceEndEvent(t + T)"];
  done [label="Free the charger, mark station visited\\nno income, no satisfaction change"];
  route [label="route_next(), then serve the next group", {E_}];
  start -> free; free -> wait [label=" no"]; free -> battery [label=" yes"]; battery -> alpha -> fits;
  fits -> late [label=" no"]; fits -> sched [label=" yes"]; sched -> done -> route;
""")

ABANDON = flow(f"""
  start [label="AbandonEvent(t, group, station, token)", {OVAL}];
  same [label="Same wait as when scheduled\\n(token matches, still queued here)?", {D}];
  stale [label="Ignore (stale)", {E_}];
  out [label="Remove from the queue,\\ncount the abandonment"];
  pen [label="Every member loses satisfaction\\nfriends -2, couple -1.5, single -1"];
  mark [label="Mark the station visited"];
  route [label="route_next()", {E_}];
  start -> same; same -> stale [label=" no"]; same -> out [label=" yes"]; out -> pen -> mark -> route;
""")

SEATING = flow(f"""
  start [label="try_start_show(stage)", {OVAL}];
  ok [label="No show running, break over,\\nsomeone waiting?", {D}];
  dur [label="Sample show length\\nMain: Gumbel-min, Side: U(20, 30)"];
  fits [label="Ends before 20:00?", {D}];
  seat [label="Seat groups in FIFO order; a group that does not fit\\nis passed over, groups are never split"];
  sched [label="Schedule ShowEndEvent"];
  main [label="MainStage?", {D}];
  far [label="+15 min, FarSeatsLeaveEvent: the 10 groups seated furthest\\neach walk out with p = 0.5; freed seats are refilled"];
  end [label="End", {E_}];
  start -> ok; ok -> end [label=" no"]; ok -> dur [label=" yes"]; dur -> fits;
  fits -> end [label=" no"]; fits -> seat [label=" yes"]; seat -> sched -> main;
  main -> end [label=" no"]; main -> far [label=" yes"]; far -> end;
""")

DAY_END = flow(f"""
  start [label="DayEndEvent (day 1, 20:00)\\nruns before any same-time event", {OVAL}];
  loop [label="For each group still on site", style="rounded,filled,dashed"];
  stay [label="Inside and staying overnight?\\nfriends: decided at the gate\\ncouple: satisfaction above 7", {D}];
  out [label="leave() (gate queue: turned away)"];
  reset [label="Clear every queue, server and stage"];
  night [label="Stayers: new lunch decision,\\nbuy lodging if not paid (250 each)"];
  route [label="route_next(): day 2 starts", {E_}];
  start -> loop -> stay; stay -> out [label=" no"]; stay -> reset [label=" yes, keep"];
  out -> reset; reset -> night -> route;
""")


def class_diagram() -> str:
    """Built from the package itself, so it cannot drift from the code. Laid out as three
    grids (rather than a tree) so it stays readable at README width."""
    from festival_sim import entities, simulation

    def cell(cls) -> str:
        subs = "".join(f'<BR/><FONT POINT-SIZE="12">&#8627; {c.__name__}</FONT>' for c in cls.__subclasses__())
        return f'<TD BGCOLOR="#f8fafc" VALIGN="TOP">{cls.__name__}{subs}</TD>'

    def family(base, columns: int) -> str:
        kids = [c for c in base.__subclasses__() if c is not simulation.SnapshotEvent]
        rows = []
        for i in range(0, len(kids), columns):
            row = [cell(c) for c in kids[i:i + columns]]
            row += ["<TD BORDER=\"0\"></TD>"] * (columns - len(row))
            rows.append("<TR>" + "".join(row) + "</TR>")
        head = f'<TR><TD COLSPAN="{columns}" BGCOLOR="#eef2ff"><B>{base.__name__}</B> and its subclasses</TD></TR>'
        return (f'{base.__name__} [label=<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="6" CELLPADDING="8">'
                f'{head}{"".join(rows)}</TABLE>>];')

    return "\n".join([
        "digraph G {", STYLE, "  nodesep=0.4; ranksep=0.3;", "  node [shape=plain];",
        family(simulation.Event, 5), family(entities.Visitor, 3), family(entities.Venue, 5),
        "Event -> Visitor [style=invis];", "Event -> Venue [style=invis];", "}"])


def render(name: str, source: str) -> None:
    for fmt in ("svg", "png"):
        args = ["dot", f"-T{fmt}", "-o", str(OUT / f"{name}.{fmt}")]
        if fmt == "png":
            args.insert(1, "-Gdpi=150")
        subprocess.run(args, input=source.encode(), check=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    render("overview", OVERVIEW)
    render("event_graph", EVENT_GRAPH)
    render("flow_arrival", ARRIVAL)
    render("flow_service_end", SERVICE_END)
    render("flow_show_end", SHOW_END)
    render("flow_routing", ROUTING)
    render("flow_show_start", SEATING)
    render("flow_lunch", LUNCH)
    render("flow_charging", CHARGING)
    render("flow_abandon", ABANDON)
    render("flow_day_end", DAY_END)
    render("class_diagram", class_diagram())
