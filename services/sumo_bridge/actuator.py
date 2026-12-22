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
        # uygun faz sınırı beklenen komutlar, kavşak başına en son gelen tutulur
        self.pending = {}
        self.phases = {}
        # program değişiminden sonra getSpentDuration güvenilir olmadığı için faz başlangıcı burada tutulur
        self.phase_start = {}

    def poll(self, sim_time):
        self.track_phases(sim_time)
        for command in read_messages(self.consumer):
            if command.get("run_id") != self.run["run_id"]:
                continue
            self.receive(command, sim_time)
        for tls_id in list(self.pending):
            self.try_apply(tls_id, sim_time)

    def receive(self, command, sim_time):
        tls_id = str(command.get("tls_id"))
        if tls_id not in self.known_tls:
            self.report(command, None, sim_time, "unknown_tls")
            return
        if not self.enabled:
            self.report(command, traci.trafficlight.getProgram(tls_id), sim_time, "fixed_mode")
            return
        old = self.pending.pop(tls_id, None)
        if old:
            self.report(old["command"], traci.trafficlight.getProgram(tls_id), sim_time, "superseded")
        self.pending[tls_id] = {"command": command, "last_phase": traci.trafficlight.getPhase(tls_id)}

    def track_phases(self, sim_time):
        step = traci.simulation.getDeltaT()
        for tls_id in self.known_tls:
            phase = traci.trafficlight.getPhase(tls_id)
            current = self.phase_start.get(tls_id)
            if current is None:
                # ilk gözlemde süre sumo'dan alınır, bu noktada henüz komut uygulanmamıştır
                self.phase_start[tls_id] = (phase, sim_time - traci.trafficlight.getSpentDuration(tls_id))
            elif current[0] != phase:
                # faz bu adımda değişmiştir, sumo'daki gibi adım süresi kadar geçmiş sayılır
                self.phase_start[tls_id] = (phase, sim_time - step)

    def spent_duration(self, tls_id, sim_time):
        return sim_time - self.phase_start[tls_id][1]

    def try_apply(self, tls_id, sim_time):
        item = self.pending[tls_id]
        command = item["command"]
        program_id = command.get("program_id")
        previous = traci.trafficlight.getProgram(tls_id)
        if program_id == previous:
            del self.pending[tls_id]
            self.report(command, previous, sim_time, "same_program")
            return

        try:
            phase = traci.trafficlight.getPhase(tls_id)
            old_phases = self.program_phases(tls_id, previous)
            new_phases = self.program_phases(tls_id, program_id)
            if [p.state for p in old_phases] == [p.state for p in new_phases]:
                # faz dizisi aynıysa ışık durumu korunur, sadece kalan süre yeni plana göre ayarlanır
                # faz aynı kaldığı için başlangıç zamanı değişmez, art arda gelen komutlarda süre birikmez
                spent = self.spent_duration(tls_id, sim_time)
                traci.trafficlight.setProgram(tls_id, program_id)
                traci.trafficlight.setPhase(tls_id, phase)
                traci.trafficlight.setPhaseDuration(tls_id, max(0.0, new_phases[phase].duration - spent))
            elif phase == 0 and item["last_phase"] != 0:
                # faz dizisi farklıysa geçiş yeni çevrimin başında yapılır, sarı faz atlanmaz
                traci.trafficlight.setProgram(tls_id, program_id)
            else:
                item["last_phase"] = phase
                return
        except (traci.TraCIException, KeyError) as exc:
            del self.pending[tls_id]
            self.report(command, previous, sim_time, str(exc) or "unknown_program")
            return

        del self.pending[tls_id]
        self.report(command, previous, sim_time, None)

    def program_phases(self, tls_id, program_id):
        key = (tls_id, program_id)
        if key not in self.phases:
            for logic in traci.trafficlight.getAllProgramLogics(tls_id):
                self.phases[(tls_id, logic.programID)] = logic.phases
        return self.phases[key]

    def report(self, command, previous, sim_time, error):
        tls_id = str(command.get("tls_id"))
        applied = error is None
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
            log.info("t=%.0f %s: %s -> %s", sim_time, tls_id, previous, command.get("program_id"))
        else:
            log.info("t=%.0f %s komutu uygulanmadı (%s)", sim_time, tls_id, error)
