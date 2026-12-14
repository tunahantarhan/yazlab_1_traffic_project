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


@dataclass
class Intersection:
    id: str
    name: str
    tls_id: str
    lanes: list


def resolve_intersections(items):
    # kavşağın kontrol ettiği şeritler traci'den alınır, main_edges listesinde olmayanlar yan yön sayılır
    result = []
    for item in items:
        tls_id = str(item["tls_id"])
        main_edges = {str(e) for e in item.get("main_edges", [])}
        lanes = []
        for lane_id in dict.fromkeys(traci.trafficlight.getControlledLanes(tls_id)):
            edge_id = traci.lane.getEdgeID(lane_id)
            direction = "main" if edge_id in main_edges else "side"
            lanes.append(LaneInfo(lane_id, edge_id, direction))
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
