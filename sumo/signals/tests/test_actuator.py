"""Gerçek SUMO ve TraCI ile program geçişleri. Yalnızca Kafka G/Ç izole edilir."""

from dataclasses import dataclass
from itertools import permutations
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import traci
from sumolib.miscutils import getFreeSocketPort
import yaml

from test_signals import find_sumo


ROOT = Path(__file__).resolve().parents[3]
NET = ROOT / "sumo/network/bagdat.net.xml"
ADD = ROOT / "sumo/signals/bagdat.add.xml"
SETTINGS = ROOT / "config/settings.yaml"
sys.path.insert(0, str(ROOT / "services/sumo_bridge"))
try:
    import actuator
finally:
    sys.path.pop(0)

LIGHT = traci.trafficlight
FIXED, MAIN, SIDE = "fixed", "main_priority", "side_priority"
YELLOW = {"K1": 6, "K2": 3, "K3": 5, "K4": 6}


def programs(path):
    return {
        (logic.attrib["id"], logic.attrib["programID"]): [
            (p.attrib["state"], int(p.attrib["duration"])) for p in logic.findall("phase")
        ]
        for logic in ET.parse(path).findall("tlLogic")
    }


@dataclass(frozen=True)
class Snapshot:
    time: float
    program: str
    phase: int
    state: str
    spent: float
    remaining: float


def snapshot(tls):
    now = traci.simulation.getTime()
    return Snapshot(now, LIGHT.getProgram(tls), LIGHT.getPhase(tls),
                    LIGHT.getRedYellowGreenState(tls), LIGHT.getSpentDuration(tls),
                    LIGHT.getNextSwitch(tls) - now)


def stop_process(process):
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


class ActuatorTests(unittest.TestCase):
    def setUp(self):
        settings = yaml.safe_load(SETTINGS.read_bytes())
        self.interval = settings["decision"]["min_control_interval"]
        self.targets = {a["id"]: a["tls_id"] for a in settings["intersections"]}
        self.assertEqual(set(self.targets), set(YELLOW))
        self.plans = programs(ADD)
        self.history = []
        executable, home = find_sumo()
        self.assertIsNotNone(executable, "Entegrasyon testi için SUMO gerekli")
        env = os.environ.copy()
        if home:
            env["SUMO_HOME"] = str(home)
        port = getFreeSocketPort()
        self.assertIsNotNone(port, "TraCI için boş port bulunamadı")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        process = subprocess.Popen(
            [executable, "-n", NET, "-a", ADD, "--step-length", "1",
             "--remote-port", str(port), "--no-step-log", "--duration-log.disable"],
            cwd=temp.name, env=env,
        )
        self.addCleanup(stop_process, process)
        traci.init(port, numRetries=5, proc=process)
        self.addCleanup(traci.close, wait=False)
        self.assertEqual(traci.simulation.getDeltaT(), 1)
        self.assertTrue(set(self.targets.values()) <= set(LIGHT.getIDList()))
        self.reader = self.enterContext(patch.object(actuator, "read_messages"))
        self.sender = self.enterContext(patch.object(actuator, "send"))
        self.bridge = self.new_bridge()
        self.first = self.targets["K1"]
        self.last_poll = 0

    @staticmethod
    def new_bridge():
        return actuator.Actuator(
            object(), object(), "traffic.actions", {"run_id": "test", "start_epoch_ms": 0},
            enabled=True,
        )

    def poll(self, *commands):
        now = traci.simulation.getTime()
        self.assertEqual(now, self.last_poll + 1, "Her adımda tam bir poll gerekli")
        self.last_poll = now
        self.reader.return_value = list(commands)
        self.sender.reset_mock()
        self.bridge.poll(now)
        return [call.args[3] for call in self.sender.call_args_list]

    def step(self, changes=None):
        traci.simulationStep()
        return self.apply_changes(changes or {})

    @staticmethod
    def command(tls, target, run="test"):
        return {"run_id": run, "tls_id": tls, "program_id": target}

    def check_action(self, action, cmd, previous, error=None):
        expected = {**cmd, "applied": error is None, "error": error,
                    "previous_program": previous, "applied_sim_time": traci.simulation.getTime()}
        self.assertEqual({k: action[k] for k in expected}, expected)

    def apply_changes(self, changes):
        before = {tls: snapshot(tls) for tls in changes}
        commands = [self.command(tls, target) for tls, target in changes.items()]
        actions = self.poll(*commands)
        self.assertEqual(len(actions), len(commands), commands)
        result = {}
        for cmd, action in zip(commands, actions, strict=True):
            tls, target = cmd["tls_id"], cmd["program_id"]
            old, new = before[tls], snapshot(tls)
            record = (tls, target, old, new)
            self.history.append(record)
            self.check_action(action, cmd, old.program)
            self.assertEqual((new.program, new.phase, new.state, new.time),
                             (target, old.phase, old.state, old.time), record)
            result[tls] = old, new
        return result

    def check_single(self, key, source, target, phase, elapsed):
        tls = self.targets[key]
        old = self.plans[tls, source]
        new = self.plans[tls, target]
        # Her alt testte gerçek denetleyiciyi bilinen bir başlangıca getir.
        # Bu adımın poll çağrısı kurulumdan sonra yapılır (geçen süre sıfır).
        traci.simulationStep()
        LIGHT.setProgram(tls, source)
        # Aynı fazı tekrar seçmek spent sayacını sıfırlamayabilir.
        LIGHT.setPhase(tls, (phase + 3) % 4)
        LIGHT.setPhase(tls, phase)
        self.bridge = self.new_bridge()
        start = traci.simulation.getTime()
        commands = {tls: target}
        if elapsed == 0:
            result = self.apply_changes(commands)
        else:
            self.apply_changes({})
            for _ in range(elapsed - 1):
                self.step()
            result = self.step(commands)
        before, after = result[tls]
        self.assertEqual(before.time - start, elapsed)
        self.assertEqual((before.program, before.phase, before.state, before.spent),
                         (source, phase, old[phase][0], elapsed))
        deadline = start + new[phase][1]
        remaining = int(max(deadline, before.time) - before.time)
        self.assertEqual(after.remaining, remaining, self.history[-1])
        # SUMO, t sınırındaki değişikliği (t, t+1] adımının sonunda gösterir.
        expected = [new[phase][0]] * remaining
        yellow = phase if phase % 2 else phase + 1
        self.assertEqual(new[yellow][1], YELLOW[key])
        if phase == yellow:
            self.assertEqual(elapsed + remaining, YELLOW[key])
        else:
            expected.extend([new[yellow][0]] * YELLOW[key])
        expected.append(new[(yellow + 1) % 4][0])
        for step, state in enumerate(expected, 1):
            self.step()
            self.assertEqual(LIGHT.getRedYellowGreenState(tls), state,
                             (self.history[-1], before.time + step))
        self.assertEqual(traci.simulation.getTime(), before.time + len(expected))

    def test_single_switch_matrix(self):
        for key, tls in self.targets.items():
            for source, target in permutations((FIXED, MAIN, SIDE), 2):
                for phase, (_, duration) in enumerate(self.plans[tls, source]):
                    for elapsed in (0, duration // 2, duration - 1):
                        with self.subTest(key=key, source=source, target=target,
                                          phase=phase, elapsed=elapsed):
                            self.check_single(key, source, target, phase, elapsed)

    def test_zero_remaining(self):
        for key, tls in self.targets.items():
            for phase in range(4):
                target = min((MAIN, SIDE), key=lambda p: self.plans[tls, p][phase][1])
                duration = self.plans[tls, target][phase][1]
                with self.subTest(key=key, phase=phase):
                    self.check_single(key, FIXED, target, phase, duration)
                    self.assertEqual(self.history[-1][-1].remaining, 0)

    def test_new_cycle(self):
        for tick in range(90):
            self.step()
            for tls in self.targets.values():
                elapsed = tick
                for index, (state, duration) in enumerate(self.plans[tls, FIXED]):
                    if elapsed < duration:
                        self.assertEqual(LIGHT.getPhase(tls), index)
                        self.assertEqual(LIGHT.getRedYellowGreenState(tls), state)
                        break
                    elapsed -= duration
        result = self.step(dict.fromkeys(self.targets.values(), MAIN))
        for key, tls in self.targets.items():
            with self.subTest(key=key):
                before, after = result[tls]
                self.assertEqual((before.phase, before.spent), (0, 1))
                self.assertEqual(after.remaining, self.plans[tls, MAIN][0][1] - 1)
        self.step()
        for tls in self.targets.values():
            self.assertEqual(LIGHT.getRedYellowGreenState(tls), self.plans[tls, MAIN][0][0])

    def test_normal_control_interval(self):
        self.assertEqual(self.interval, 120)
        schedule = {10: MAIN, 130: SIDE, 250: FIXED}
        # Bağımsız zaman çizelgesi: sadece XML süreleri ve komut zamanları.
        clocks = {tls: (0, 0) for tls in self.targets.values()}
        program = FIXED
        for now in range(1, 341):
            target = schedule.get(now)
            result = self.step(dict.fromkeys(clocks, target) if target else {})
            for key, tls in self.targets.items():
                phase, start = clocks[tls]
                if now > start + self.plans[tls, program][phase][1]:
                    phase, start = (phase + 1) % 4, now - 1
                    clocks[tls] = phase, start
                state, duration = self.plans[tls, target or program][phase]
                self.assertEqual(LIGHT.getRedYellowGreenState(tls), state, (key, now))
                self.assertEqual(LIGHT.getPhase(tls), phase, (key, now))
                if target:
                    with self.subTest(key=key, target=target):
                        before, after = result[tls]
                        self.assertEqual((before.program, before.time), (program, now))
                        self.assertEqual(after.remaining, max(now, start + duration) - now)
            program = target or program

    def check_repeated(self, phase):
        # Dört kavşak da kendi fixed çevriminde doğal olarak ilgili faza girer.
        starts = {key: sum(d for _, d in self.plans[tls, FIXED][:phase])
                  for key, tls in self.targets.items()}
        traces = {key: [] for key in starts}
        ends = {}
        for tick in range(1, 101):
            changes = {self.targets[key]: MAIN if tick - start == 1 else SIDE
                       for key, start in starts.items() if tick - start in (1, 2)}
            result = self.step(changes)
            now = traci.simulation.getTime()
            self.assertEqual(now, tick)
            for key, tls in self.targets.items():
                elapsed = now - starts[key]
                if elapsed <= 0 or key in ends:
                    continue
                if elapsed in (1, 2):
                    before, after = result[tls]
                    self.assertEqual(before.phase, phase)
                    traces[key].append((now, before.spent, after.spent, after.remaining))
                elif LIGHT.getPhase(tls) != phase:
                    self.assertEqual(LIGHT.getRedYellowGreenState(tls),
                                     self.plans[tls, SIDE][(phase + 1) % 4][0])
                    # İlk yeni durum t+1 anında okunur, faz sınırı t'dir.
                    ends[key] = now - 1
            if len(ends) == len(starts):
                break
        for key, tls in self.targets.items():
            with self.subTest(key=key):
                self.assertIn(key, ends)
                actual = ends[key] - starts[key]
                expected = self.plans[tls, SIDE][phase][1]
                detail = f"{key} start={starts[key]}, commands={traces[key]}"
                if phase in (1, 3):
                    self.assertGreaterEqual(actual, YELLOW[key], detail)
                if phase == 2:
                    self.assertEqual(actual, {"K1": 44, "K2": 47, "K3": 35, "K4": 34}[key])
                self.assertEqual(actual, expected, detail)

    def test_repeated_green(self):
        self.check_repeated(2)

    def test_repeated_yellow(self):
        self.check_repeated(1)

    def test_repeated_first_green(self):
        self.check_repeated(0)

    def test_repeated_second_yellow(self):
        self.check_repeated(3)

    def test_reactivated_program(self):
        # MAIN önce etkinleştirilip geri alınır. K4'ün ilk sarısında aynı
        # programa tekrar girilir. Programın kendi sayacı referans değildir.
        tls = self.targets["K4"]
        start = self.plans[tls, FIXED][0][1]
        duration = YELLOW["K4"]
        schedule = {1: MAIN, 2: FIXED, start + 1: MAIN, start + 2: FIXED, start + 3: MAIN}
        for tick in range(1, start + duration + 2):
            result = self.step({tls: schedule[tick]} if tick in schedule else {})
            phase = 0 if tick <= start else 1 if tick <= start + duration else 2
            self.assertEqual(LIGHT.getPhase(tls), phase, (tick, self.history))
            self.assertEqual(LIGHT.getRedYellowGreenState(tls), self.plans[tls, FIXED][phase][0])
            if tick in schedule:
                with self.subTest(tick=tick):
                    before, after = result[tls]
                    end = (start + duration if phase == 1
                           else self.plans[tls, schedule[tick]][0][1])
                    self.assertEqual(after.remaining, end - tick, (before, after))

    def test_wrong_run(self):
        traci.simulationStep()
        before = snapshot(self.first)
        self.assertEqual(self.poll(self.command(self.first, MAIN, "other")), [])
        self.assertEqual(snapshot(self.first), before)

    def test_rejected_commands(self):
        for tls, target, enabled, error in (
            ("missing", MAIN, True, "unknown_tls"),
            (self.first, MAIN, False, "fixed_mode"),
            (self.first, FIXED, True, "same_program"),
            (self.first, "missing", True, str(KeyError((self.first, "missing")))),
        ):
            with self.subTest(error=error):
                self.bridge.enabled = enabled
                traci.simulationStep()
                cmd = self.command(tls, target)
                actions = self.poll(cmd)
                self.assertEqual(len(actions), 1)
                self.check_action(actions[0], cmd, None if tls == "missing" else FIXED, error)
                self.assertEqual(LIGHT.getProgram(self.first), FIXED)
                self.assertFalse(self.bridge.pending)

    def test_superseded(self):
        traci.simulationStep()
        first, last = (self.command(self.first, p) for p in (MAIN, SIDE))
        actions = self.poll(first, last)
        self.assertEqual(len(actions), 2)
        self.check_action(actions[0], first, FIXED, "superseded")
        self.check_action(actions[1], last, FIXED)
        self.assertEqual(LIGHT.getProgram(self.first), SIDE)

    def test_independent_targets(self):
        traci.simulationStep()
        commands = [self.command(self.first, MAIN), self.command(self.targets["K2"], SIDE)]
        actions = self.poll(*commands)
        self.assertEqual(len(actions), 2)
        for cmd, action in zip(commands, actions, strict=True):
            self.check_action(action, cmd, FIXED)
        self.assertEqual([LIGHT.getProgram(i) for i in self.targets.values()],
                         [MAIN, SIDE, FIXED, FIXED])

    def test_non_target_cycles(self):
        others = set(LIGHT.getIDList()) - set(self.targets.values())
        self.assertEqual(len(others), 2)
        network = programs(NET)
        for tls in others:
            self.assertEqual(LIGHT.getProgram(tls), "0")
        for t in range(90):
            self.step(dict.fromkeys(self.targets.values(), MAIN) if t == 0 else {})
            for tls in others:
                self.assertEqual(LIGHT.getProgram(tls), "0")
                elapsed = t
                for state, seconds in network[tls, "0"]:
                    if elapsed < seconds:
                        self.assertEqual(LIGHT.getRedYellowGreenState(tls), state, (tls, t))
                        break
                    elapsed -= seconds


if __name__ == "__main__":
    unittest.main()
