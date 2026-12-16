import logging

import traci

from kafka_io import now_ms, read_messages, send

log = logging.getLogger(__name__)


class Actuator:
    def __init__(self, consumer, producer, topic_actions, run, enabled):
        self.consumer = consumer
        self.producer = producer
        self.topic_actions = topic_actions
        self.run = run
        # sabit modda komutlar okunur ama uygulanmaz
        self.enabled = enabled
        self.known_tls = set(traci.trafficlight.getIDList())

    def poll(self, sim_time):
        for command in read_messages(self.consumer):
            if command.get("run_id") != self.run["run_id"]:
                continue
            self.apply(command, sim_time)

    def apply(self, command, sim_time):
        tls_id = str(command.get("tls_id"))
        program_id = command.get("program_id")
        previous = traci.trafficlight.getProgram(tls_id) if tls_id in self.known_tls else None
        applied = False
        error = None

        if tls_id not in self.known_tls:
            error = "unknown_tls"
        elif not self.enabled:
            error = "fixed_mode"
        elif program_id == previous:
            error = "same_program"
        else:
            try:
                traci.trafficlight.setProgram(tls_id, program_id)
                applied = True
            except traci.TraCIException as exc:
                error = str(exc)

        applied_at = now_ms()
        action = {
            **command,
            "previous_program": previous,
            "applied": applied,
            "error": error,
            "applied_at": applied_at,
            "applied_sim_time": sim_time,
            "applied_event_time": self.run["start_epoch_ms"] + int(sim_time * 1000),
            # karar servisinin komutu yazmasından uygulanmaya kadar geçen süre
            "control_latency_ms": applied_at - command["produced_at"] if "produced_at" in command else None,
            # ham kaydın üretilmesinden uygulanmaya kadar geçen uçtan uca süre
            "e2e_latency_ms": applied_at - command["source_produced_at"] if "source_produced_at" in command else None,
        }
        send(self.producer, self.topic_actions, tls_id, action)
        if applied:
            log.info("t=%.0f %s: %s -> %s", sim_time, tls_id, previous, program_id)
        else:
            log.info("t=%.0f %s komutu uygulanmadı (%s)", sim_time, tls_id, error)
