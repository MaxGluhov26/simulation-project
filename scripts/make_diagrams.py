"""Render the event graph and the event-handling flowcharts (needs Graphviz `dot`).

    python scripts/make_diagrams.py
"""

import pathlib
import subprocess

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams"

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
