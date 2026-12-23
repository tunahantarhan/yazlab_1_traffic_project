import argparse
import json
import logging
import os
import time

import traci

from actuator import Actuator
from collector import collect, resolve_intersections, subscribe
from config import load_dotenv, load_kafka_config, load_settings, resolve_path
from kafka_io import create_consumer, create_producer, now_ms, send, wait_for_kafka
from simulation import Pacer, build_command

log = logging.getLogger("sumo_bridge")


def parse_args(settings):
    exp = settings["experiment"]
    parser = argparse.ArgumentParser(description="sumo simülasyonunu kafka'ya bağlayan köprü")
    parser.add_argument("--scenario", default=os.environ.get("SCENARIO", exp["scenarios"][0]), choices=exp["scenarios"])
    parser.add_argument("--mode", default=os.environ.get("MODE", "adaptive"), choices=exp["modes"])
    parser.add_argument("--seed", type=int, default=int(os.environ.get("SEED", exp["seeds"][0])))
    parser.add_argument("--gui", action="store_true", help="sumo-gui ile açılır")
    return parser.parse_args()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    load_dotenv()
    settings = load_settings()
    args = parse_args(settings)
    sim = settings["simulation"]
    kafka = load_kafka_config()

    if not settings.get("intersections"):
        raise SystemExit("settings.yaml içinde intersections tanımlı değil")

    out_dir = resolve_path(settings["experiment"]["output_dir"]) / args.scenario / args.mode / f"seed_{args.seed}"
    out_dir.mkdir(parents=True, exist_ok=True)

    wait_for_kafka(kafka.bootstrap)
    producer = create_producer(kafka.bootstrap)

    # ---- RUN META ----
    start_epoch_ms = now_ms()
    run = {
        "run_id": f"{args.scenario}_{args.mode}_s{args.seed}_{start_epoch_ms}",
        "scenario": args.scenario,
        "mode": args.mode,
        "seed": args.seed,
        "start_epoch_ms": start_epoch_ms,
    }
    consumer = create_consumer(kafka.bootstrap, f"sumo-bridge-{run['run_id']}", kafka.topic_control)

    traci.start(build_command(sim, args.scenario, args.seed, out_dir, args.gui))
    try:
        intersections = resolve_intersections(settings["intersections"], sim.get("approach_length", 0))
        subscribe(intersections)
        default_program = settings["programs"]["default"]
        for inter in intersections:
            traci.trafficlight.setProgram(inter.tls_id, default_program)

        actuator = Actuator(consumer, producer, kafka.topic_actions, run, enabled=args.mode == "adaptive")
        write_json(out_dir / "run_meta.json", {
            **run,
            "speed_factor": sim["speed_factor"],
            "step_length": sim["step_length"],
            "duration": sim["duration"],
            "route_file": sim["route_file"].format(scenario=args.scenario, seed=args.seed),
            "intersections": [
                {"id": i.id, "name": i.name, "tls_id": i.tls_id, "lanes": [vars(lane) for lane in i.lanes]}
                for i in intersections
            ],
        })
        log.info("run başladı: %s", run["run_id"])

        # ---- SİMÜLASYON DÖNGÜSÜ ----
        pacer = Pacer(sim["step_length"], sim["speed_factor"])
        publish_every = max(1, int(sim.get("publish_interval", 1)))
        step = 0
        sent = 0
        sim_time = 0.0
        wall_start = time.time()
        # süre dolana ya da ağda araç kalmayana kadar devam edilir
        while sim_time < sim["duration"] and traci.simulation.getMinExpectedNumber() > 0:
            traci.simulationStep()
            step += 1
            sim_time = traci.simulation.getTime()

            actuator.poll(sim_time)

            if step % publish_every == 0:
                base = {
                    **run,
                    "sim_time": sim_time,
                    "event_time": start_epoch_ms + int(sim_time * 1000),
                    "produced_at": now_ms(),
                }
                for record in collect(intersections, base):
                    send(producer, kafka.topic_raw, record["tls_id"], record)
                    sent += 1

            if step % 300 == 0:
                log.info("sim t=%.0f, gönderilen kayıt=%d, geride kalan adım=%d", sim_time, sent, pacer.lag_steps)
            pacer.wait()
    finally:
        traci.close()
        producer.flush(10)
        consumer.close()

    write_json(out_dir / "run_meta.json", {
        **json.loads((out_dir / "run_meta.json").read_text(encoding="utf-8")),
        "end_epoch_ms": now_ms(),
        "wall_seconds": round(time.time() - wall_start, 1),
        "steps": step,
        "records_sent": sent,
        "lag_steps": pacer.lag_steps,
    })
    log.info("run bitti: %s, %d kayıt gönderildi", run["run_id"], sent)


if __name__ == "__main__":
    main()
