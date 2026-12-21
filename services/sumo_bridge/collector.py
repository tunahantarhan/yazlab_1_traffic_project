from dataclasses import dataclass

import traci
import traci.constants as tc

LANE_VARS = (
    tc.LAST_STEP_VEHICLE_NUMBER,
    tc.LAST_STEP_VEHICLE_HALTING_NUMBER,
    tc.VAR_WAITING_TIME,
    tc.LAST_STEP_MEAN_SPEED,
    tc.LAST_STEP_OCCUPANCY,
)


@dataclass
class LaneInfo:
    lane_id: str
    edge_id: str
    direction: str
    controlled: bool = True


@dataclass
class Intersection:
    id: str
    name: str
    tls_id: str
    lanes: list


def build_upstream_map():
    # her şeridi besleyen şeritler bağlantılardan çıkarılır, iç (junction) şeritleri atlanır
    upstream = {}
    for lane_id in traci.lane.getIDList():
        if lane_id.startswith(":"):
            continue
        for link in traci.lane.getLinks(lane_id):
            upstream.setdefault(link[0], []).append((lane_id, link[6]))
    return upstream


def approach_lanes(start_lanes, upstream, stop_lanes, max_length):
    # tls şeritleri kısa olabildiği için kuyruk ölçümü durma çizgisinden max_length metreye kadar geriye uzatılır
    found = []
    seen = set(start_lanes)
    stack = [(lane_id, traci.lane.getLength(lane_id)) for lane_id in start_lanes]
    while stack:
        lane_id, dist = stack.pop()
        if dist >= max_length:
            continue
        preds = upstream.get(lane_id, [])
        # tek besleyen varsa o izlenir, birden fazlaysa sadece düz gelenler alınır
        if len(preds) > 1:
            preds = [p for p in preds if p[1] == "s"]
        for prev, _ in preds:
            if prev in seen or prev in stop_lanes:
                continue
            seen.add(prev)
            found.append(prev)
            stack.append((prev, dist + traci.lane.getLength(prev)))
    return found


def resolve_intersections(items, approach_length=0):
    # kavşağın kontrol ettiği şeritler traci'den alınır, main_edges listesinde olmayanlar yan yön sayılır
    upstream = build_upstream_map() if approach_length > 0 else {}
    # başka bir sinyalin kontrol ettiği şeritlere geçilmez
    signal_lanes = {
        lane_id
        for tls in traci.trafficlight.getIDList()
        for lane_id in traci.trafficlight.getControlledLanes(tls)
    }
    result = []
    for item in items:
        tls_id = str(item["tls_id"])
        main_edges = {str(e) for e in item.get("main_edges", [])}
        lanes = []
        for lane_id in dict.fromkeys(traci.trafficlight.getControlledLanes(tls_id)):
            edge_id = traci.lane.getEdgeID(lane_id)
            direction = "main" if edge_id in main_edges else "side"
            lanes.append(LaneInfo(lane_id, edge_id, direction))
        if approach_length > 0:
            for direction in ("main", "side"):
                start = [lane.lane_id for lane in lanes if lane.direction == direction and lane.controlled]
                known = {lane.lane_id for lane in lanes}
                for lane_id in approach_lanes(start, upstream, signal_lanes | known, approach_length):
                    lanes.append(LaneInfo(lane_id, traci.lane.getEdgeID(lane_id), direction, controlled=False))
        result.append(Intersection(str(item["id"]), item.get("name", ""), tls_id, lanes))
    return result


def subscribe(intersections):
    # her adımda tek tek sorgu atmamak için şeritlere subscription açılır
    for inter in intersections:
        for lane in inter.lanes:
            traci.lane.subscribe(lane.lane_id, LANE_VARS)


def collect(intersections, base):
    data = traci.lane.getAllSubscriptionResults()
    records = []
    for inter in intersections:
        program_id = traci.trafficlight.getProgram(inter.tls_id)
        for lane in inter.lanes:
            values = data.get(lane.lane_id)
            if not values:
                continue
            records.append({
                **base,
                "intersection": inter.id,
                "tls_id": inter.tls_id,
                "program_id": program_id,
                "direction": lane.direction,
                "edge_id": lane.edge_id,
                "lane_id": lane.lane_id,
                "vehicle_count": values[tc.LAST_STEP_VEHICLE_NUMBER],
                "queue_length": values[tc.LAST_STEP_VEHICLE_HALTING_NUMBER],
                "waiting_time": round(values[tc.VAR_WAITING_TIME], 2),
                "mean_speed": round(values[tc.LAST_STEP_MEAN_SPEED], 2),
                "occupancy": round(values[tc.LAST_STEP_OCCUPANCY], 4),
            })
    return records
