import json
import logging
import os
import signal
import sys
import time
import uuid
from pathlib import Path

import yaml
from confluent_kafka import Consumer, KafkaException, Producer

from logic import DecisionConfig, IntersectionController

log = logging.getLogger("decision_service")

PROJECT_ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[2]))


def now_ms():
    return int(time.time() * 1000)


def load_settings():
    path = Path(os.environ.get("SETTINGS_PATH", PROJECT_ROOT / "config" / "settings.yaml"))
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def wait_for_kafka(bootstrap, timeout=90):
    producer = Producer({"bootstrap.servers": bootstrap})
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            producer.list_topics(timeout=5)
            return
        except KafkaException:
            log.info("kafka bekleniyor...")
            time.sleep(2)
    raise RuntimeError(f"kafka'ya bağlanılamadı: {bootstrap}")


def send(producer, topic, key, value):
    producer.produce(topic, key=key, value=json.dumps(value, ensure_ascii=False).encode("utf-8"))
    producer.poll(0)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    cfg = DecisionConfig.from_settings(settings)
    bootstrap = os.environ["KAFKA_BOOTSTRAP"]
    topic_states = os.environ["KAFKA_TOPIC_STATES"]
    topic_control = os.environ["KAFKA_TOPIC_CONTROL"]

    wait_for_kafka(bootstrap)
    producer = Producer({"bootstrap.servers": bootstrap, "client.id": "decision-service"})
    consumer = Consumer({
        "bootstrap.servers": bootstrap,
        "group.id": "decision-service",
        "auto.offset.reset": "latest",
    })
    consumer.subscribe([os.environ["KAFKA_TOPIC_INDICATORS"]])
    # docker stop'ta consumer kapatılıp gruptan çıkılır, yeni container rebalance beklemez
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    # her run ve kavşak için ayrı durum tutulur
    controllers = {}
    log.info("karar servisi başladı, eşikler: %s, kavşak istisnaları: %s", cfg.thresholds, cfg.overrides)

    try:
        while True:
            batch = []
            for msg in consumer.consume(num_messages=100, timeout=1.0):
                if msg.error():
                    log.warning("kafka mesaj hatası: %s", msg.error())
                    continue
                try:
                    batch.append(json.loads(msg.value()))
                except (TypeError, ValueError):
                    log.warning("çözülemeyen gösterge atlandı")

            # aynı batch içindeki pencereler zaman sırasına göre işlenir
            for ind in sorted(batch, key=lambda x: x["window_end"]):
                key = (ind["run_id"], ind["tls_id"])
                if key not in controllers:
                    controllers[key] = IntersectionController(cfg, intersection=ind["intersection"],
                                                              apply_commands=ind["mode"] == "adaptive")
                state, command = controllers[key].evaluate(ind)
                if state is None:
                    continue

                base = {k: ind[k] for k in ("run_id", "scenario", "mode", "seed", "intersection", "tls_id")}
                decided_at = now_ms()
                send(producer, topic_states, ind["tls_id"], {
                    **base, **state,
                    "window_end": ind["window_end"],
                    "sim_time_end": ind["sim_time_end"],
                    "source_produced_at": ind["source_produced_at"],
                    "decided_at": decided_at,
                })

                if command:
                    send(producer, topic_control, ind["tls_id"], {
                        **base, **command,
                        "command_id": str(uuid.uuid4()),
                        "window_end": ind["window_end"],
                        "produced_at": decided_at,
                        "source_produced_at": ind["source_produced_at"],
                    })
                    log.info("%s %s: %s -> %s (%s)", ind["run_id"], ind["tls_id"],
                             command["previous_program"], command["program_id"], command["reason"])
            producer.poll(0)
    finally:
        producer.flush(5)
        consumer.close()


if __name__ == "__main__":
    main()
