"""Bağdat Caddesi rota sözleşmesi, deterministik üretim ve SUMO senaryo testleri."""

from collections import Counter
from itertools import product
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import sumolib
import yaml


ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / "config/settings.yaml"
CONFIG = ROOT / "sumo/bagdat.sumocfg"
NET = ROOT / "sumo/network/bagdat.net.xml"
ROUTES = ROOT / "sumo/routes"
SCRIPT = ROUTES / "build_routes.py"
TOTALS = {"normal": 1600, "main_surge": 2200, "side_inflow": 2300}
SEEDS = (11, 22, 33)
CASES = tuple(product(TOTALS, SEEDS))


def relative_route(scenario, seed):
    return Path(scenario) / f"seed_{seed}.rou.xml"


def run_command(command, cwd, **env):
    return subprocess.run(
        command, cwd=cwd, env={**os.environ, **env}, capture_output=True,
        encoding="utf-8", errors="replace", timeout=120,
    )


def find_sumo():
    binary = "sumo.exe" if os.name == "nt" else "sumo"
    homes = [Path(sysconfig.get_path("purelib")) / "sumo"]
    if os.environ.get("SUMO_HOME"):
        homes.append(Path(os.environ["SUMO_HOME"]).resolve())
    candidates = [(home / "bin" / binary, home) for home in homes]
    on_path = shutil.which(binary)
    if on_path:
        prefix = Path(on_path).resolve().parents[1]
        candidates.extend((on_path, home) for home in [*homes, prefix / "share/sumo", prefix])
    for executable, home in candidates:
        schemas = home / "data/xsd"
        if shutil.which(str(executable)) and all(
            (schemas / name).is_file() for name in ("net_file.xsd", "routes_file.xsd",
                                                    "additional_file.xsd")
        ):
            return executable, home
    raise AssertionError("SUMO veya yerel XSD dosyaları bulunamadı. SUMO_HOME ve PATH'i kontrol edin.")


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = yaml.safe_load(SETTINGS.read_bytes())
        cls.sim = cls.cfg["simulation"]
        cls.demand = cls.cfg["demand"]
        cls.routes = cls.demand["routes"]

    def test_configuration_and_bridge(self):
        exp = self.cfg["experiment"]
        self.assertCountEqual(exp["scenarios"], TOTALS.keys())
        self.assertCountEqual(exp["seeds"], SEEDS)
        self.assertEqual(self.sim["duration"], 3600)
        self.assertEqual(self.sim["sumocfg"], "sumo/bagdat.sumocfg")
        self.assertEqual(self.sim["route_file"], "sumo/routes/{scenario}/seed_{seed}.rou.xml")
        self.assertEqual(set(self.demand["scenarios"]), set(TOTALS))
        self.assertEqual(self.demand["unit"], "vehicles_per_hour")
        self.assertEqual(self.demand["generation"]["method"], "uniform_seconds_fixed_count")
        self.assertEqual(self.demand["generation"]["departLane"], "best")
        self.assertEqual(self.demand["vehicle_type"]["vClass"], "passenger")
        self.assertEqual(len(self.routes), 6)

        # Bridge'in yerel config importunu diğer testlerden ayrı tut.
        bridge = ROOT / "services/sumo_bridge"
        code = """
from config import load_settings
from simulation import build_command
from pathlib import Path
cfg = load_settings()
for scenario in cfg['experiment']['scenarios']:
    for seed in cfg['experiment']['seeds']:
        args = build_command(cfg['simulation'], scenario, seed, Path.cwd())
        print(args[args.index('-c') + 1])
        print(args[args.index('--route-files') + 1])
"""
        result = run_command([sys.executable, "-B", "-c", code], bridge,
                             PROJECT_ROOT=str(ROOT), SETTINGS_PATH=str(SETTINGS), PYTHONUTF8="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = result.stdout.splitlines()
        self.assertEqual(len(paths), 18)
        self.assertCountEqual(zip(paths[::2], paths[1::2]), [
            (str(CONFIG), str(ROUTES / relative_route(s, k))) for s, k in CASES
        ])

    def test_common_config(self):
        root = ET.parse(CONFIG).getroot()
        self.assertEqual((root.tag, root.attrib), ("configuration", {}))
        self.assertEqual([(e.tag, e.attrib) for e in root], [("input", {})])
        expected = {"net-file": "network/bagdat.net.xml",
                    "additional-files": "signals/bagdat.add.xml"}
        self.assertCountEqual([e.tag for e in root[0]], expected.keys())
        for entry in root[0]:
            self.assertEqual(len(entry), 0)
            self.assertEqual(entry.attrib, {"value": expected[entry.tag]})
            self.assertTrue((CONFIG.parent / entry.get("value")).is_file(), entry.tag)

    def test_passenger_connections(self):
        net = sumolib.net.readNet(str(NET))
        for name, ids in self.routes.items():
            with self.subTest(route=name):
                self.assertTrue(ids)
                for edge in ids:
                    self.assertTrue(net.hasEdge(edge) and net.getEdge(edge).allows("passenger"), edge)
                for source, target in zip(ids, ids[1:]):
                    links = net.getEdge(source).getOutgoing().get(net.getEdge(target), [])
                    self.assertTrue(any(
                        all(part.allows("passenger") for part in (c, c.getFromLane(), c.getToLane()))
                        for c in links
                    ), f"Passenger bağlantısı yok: {source} -> {target}")

    def test_route_xml_and_departures(self):
        duration = self.sim["duration"]
        vehicle_type = {key: str(value) for key, value in self.demand["vehicle_type"].items()}
        names = list(self.routes)
        total = 0
        for scenario in TOTALS:
            times = set()
            rates = self.demand["scenarios"][scenario]
            self.assertEqual(set(rates), set(names))
            counts = {name: round(rates[name] * duration / 3600) for name in names}
            for seed in SEEDS:
                with self.subTest(scenario=scenario, seed=seed):
                    path = ROUTES / relative_route(scenario, seed)
                    self.assertTrue(path.is_file(), path)
                    root = ET.parse(path).getroot()
                    self.assertEqual(root.tag, "routes")
                    self.assertEqual([e.attrib for e in root.findall("vType")], [vehicle_type])
                    self.assertEqual([(e.attrib["id"], e.attrib["edges"].split())
                                      for e in root.findall("route")], list(self.routes.items()))
                    vehicles = root.findall("vehicle")
                    self.assertEqual(len(root), 7 + len(vehicles))
                    self.assertEqual(len(vehicles), TOTALS[scenario])
                    self.assertEqual(len({v.attrib["id"] for v in vehicles}), len(vehicles))
                    self.assertEqual(Counter(v.get("route") for v in vehicles), counts)
                    total += len(vehicles)

                    # Üreticiyi çağırmadan her aracın beklenen saniyesini ve sırasını hesapla.
                    expected = []
                    for index, name in enumerate(names):
                        rng = random.Random(seed * 100 + index)
                        for number in range(counts[name]):
                            expected.append((rng.randrange(duration), index, number))
                    expected.sort()
                    for v, (second, index, number) in zip(vehicles, expected, strict=True):
                        name = names[index]
                        self.assertEqual(v.attrib, {
                            "id": f"{name}.{number}", "type": vehicle_type["id"],
                            "route": name, "depart": str(second), "departLane": "best",
                        })
                    times.add(tuple(v.get("depart") for v in vehicles))
            self.assertEqual(len(times), 3, scenario)
        self.assertEqual(total, 18300)

    def test_reproducible_generation(self):
        with TemporaryDirectory() as work:
            first, second = Path(work) / "a", Path(work) / "b"
            for output in (first, second):
                result = run_command([sys.executable, "-B", SCRIPT, "--all",
                                      "--output-dir", output], work)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for scenario, seed in CASES:
                with self.subTest(scenario=scenario, seed=seed):
                    rel = relative_route(scenario, seed)
                    data = (first / rel).read_bytes()
                    self.assertTrue(data == (second / rel).read_bytes(), f"Üretimler farklı: {rel}")
                    self.assertTrue(data == (ROUTES / rel).read_bytes(), f"Kalıcı XML farklı: {rel}")

    def test_reject_overwrite(self):
        with TemporaryDirectory() as work:
            target = Path(work) / relative_route("side_inflow", 33)
            target.parent.mkdir()
            target.write_bytes(b"preserve")
            result = run_command([sys.executable, "-B", SCRIPT, "--all", "--output-dir", work], work)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(target.name, result.stderr)
            self.assertEqual(target.read_bytes(), b"preserve")
            self.assertEqual(list(Path(work).rglob("*.rou.xml")), [target])

    def test_sumo_scenarios(self):
        executable, home = find_sumo()
        duration = self.sim["duration"]
        with TemporaryDirectory() as work:
            for scenario, seed in CASES:
                with self.subTest(scenario=scenario, seed=seed):
                    result = run_command([
                        executable, "-c", CONFIG, "-r", ROUTES / relative_route(scenario, seed),
                        "--seed", str(seed), "--end", str(duration), "--route-steps", "0",
                        "--no-step-log", "--duration-log.statistics", "--xml-validation", "always",
                        "--xml-validation.routes", "always", "--xml-validation.net", "always",
                    ], work, SUMO_HOME=str(home), LC_ALL="C", LANG="C")
                    log = result.stdout + result.stderr
                    self.assertEqual(result.returncode, 0, log)
                    end = re.search(r"Simulation ended at time:\s*(\d+(?:\.\d+)?)", log)
                    self.assertIsNotNone(end, log)
                    self.assertEqual(float(end.group(1)), 3600, log)


if __name__ == "__main__":
    unittest.main()
