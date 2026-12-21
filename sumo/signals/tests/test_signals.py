"""Bağdat Caddesi sinyal planları, komut satırı üreticisi ve SUMO yükleme testleri."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import unittest
import xml.etree.ElementTree as ET
from decimal import Decimal

import yaml


ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / "config/settings.yaml"
NET = ROOT / "sumo/network/bagdat.net.xml"
SIGNALS = ROOT / "sumo/signals/bagdat.add.xml"
SCRIPT = ROOT / "sumo/signals/build_signals.py"
TLS = {
    "K1": "cluster_13258099131_13258099138_13369351279_455860508",
    "K2": "2434635741",
    "K3": "455860502",
    "K4": "cluster_11270465771_2435301488",
}
PROGRAMS = ("main_priority", "side_priority", "fixed")
# Üreticiden bağımsız referans: ana, yan faz indeksleri ve sabit yeşil süresi.
GREEN = {"K1": (0, 2, 39), "K2": (0, 2, 42), "K3": (2, 0, 40), "K4": (2, 0, 39)}


def setUpModule():
    def hashes():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (SETTINGS, NET, SIGNALS, SCRIPT)}

    before = hashes()

    def verify_sources():
        unittest.TestCase().assertEqual(before, hashes(), "Kaynak dosya SHA-256 değişti")

    unittest.addModuleCleanup(verify_sources)


def plans(path):
    root = ET.parse(path).getroot()
    if root.tag != "additional":
        raise ValueError(f"{path}: additional kökü bekleniyor")
    return root.findall("tlLogic")


def signature(logic):
    """Yorumları ve girintileri yok say, faz sırasını ve nitelikleri koru."""
    return (logic.attrib, [p.attrib for p in logic.findall("phase")])


def durations(logic):
    return [Decimal(p.attrib["duration"]) for p in logic.findall("phase")]


class SignalPlans(unittest.TestCase):
    def setUp(self):
        self.net = ET.parse(NET).getroot()
        self.plans = plans(SIGNALS)

    def test_yaml_targets(self):
        items = yaml.safe_load(SETTINGS.read_bytes())["intersections"]
        self.assertEqual([(a["id"], str(a["tls_id"])) for a in items], list(TLS.items()))
        for item in items:
            tls = item["tls_id"]
            links = self.net.findall(f"connection[@tl='{tls}']")
            self.assertEqual({c.get("from") for c in links},
                             set(item["main_edges"] + item["side_edges"]), tls)
            self.assertEqual(len(self.net.findall(
                f"tlLogic[@id='{tls}'][@programID='0']")), 1, tls)

    def test_exact_program_inventory(self):
        keys = [(p.attrib["id"], p.attrib["programID"]) for p in self.plans]
        self.assertEqual(len(keys), 12)
        self.assertEqual(len(set(keys)), 12, "Tekrarlanan TLS ve program çifti")
        self.assertEqual(keys, [(tls, name) for tls in TLS.values() for name in PROGRAMS])
        self.assertEqual(sum(len(p.findall("phase")) for p in self.plans), 48)

    def test_static_cycles_and_indices(self):
        for logic in self.plans:
            tls = logic.attrib["id"]
            with self.subTest(tls=tls, program=logic.get("programID")):
                self.assertEqual(logic.get("type"), "static")
                times = durations(logic)
                self.assertEqual(len(times), 4)
                self.assertTrue(all(t.is_finite() and t > 0 for t in times), times)
                self.assertEqual(sum(times), 90)
                indices = {int(c.attrib["linkIndex"])
                           for c in self.net.findall(f"connection[@tl='{tls}']")}
                for phase in logic.findall("phase"):
                    self.assertEqual(set(range(len(phase.attrib["state"]))), indices)

    def test_fixed_matches_network(self):
        for tls in TLS.values():
            source = self.net.find(f"tlLogic[@id='{tls}'][@programID='0']")
            self.assertIsNotNone(source, tls)
            source.set("programID", "fixed")  # Yalnızca bellekteki kopya
            fixed = [p for p in self.plans if p.get("id") == tls and p.get("programID") == "fixed"]
            self.assertEqual([signature(p) for p in fixed], [signature(source)], tls)

    def test_actuator_phase_structure(self):
        for logic in self.plans:
            tls = logic.attrib["id"]
            with self.subTest(tls=tls, program=logic.get("programID")):
                source = self.net.find(f"tlLogic[@id='{tls}'][@programID='0']")
                self.assertEqual(logic.attrib["offset"], source.attrib["offset"])
                original = source.findall("phase")
                phases = logic.findall("phase")
                self.assertEqual([p.attrib["state"] for p in phases],
                                 [p.attrib["state"] for p in original])
                for old, new in zip(original, phases, strict=True):
                    if "y" in old.get("state").lower():
                        self.assertEqual(new.get("duration"), old.get("duration"))

    def test_green_direction_and_permanent_turns(self):
        for key, tls in TLS.items():
            main, side, base = GREEN[key]
            for logic in self.plans:
                if logic.get("id") != tls:
                    continue
                name = logic.attrib["programID"]
                with self.subTest(key=key, program=name):
                    times = durations(logic)
                    delta = {"main_priority": 5, "side_priority": -5, "fixed": 0}[name]
                    self.assertEqual((times[main], times[side]), (base + delta, base - delta))
                    states = [p.attrib["state"] for p in logic.findall("phase")]
                    permanent = {i for i, column in enumerate(zip(*states, strict=True))
                                 if all(c in "Gg" for c in column)}
                    self.assertEqual(permanent, {"K1": {3}, "K3": {2}}.get(key, set()))


def find_sumo():
    binary = "sumo.exe" if os.name == "nt" else "sumo"
    homes = [Path(sysconfig.get_path("purelib")) / "sumo"]
    if os.environ.get("SUMO_HOME"):
        homes.append(Path(os.environ["SUMO_HOME"]))
    for home in homes:
        executable = shutil.which(str(home / "bin" / binary))
        if executable:
            return executable, home
    executable = shutil.which(binary)
    if executable:
        prefix = Path(executable).resolve().parents[1]
        for home in (prefix / "share/sumo", prefix):
            if (home / "data/xsd").is_dir():
                return executable, home
    return executable, None


class GeneratorCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.output = self.work / "test signals.add.xml"
        self.net = self.work / NET.name
        self.settings = self.work / SETTINGS.name
        shutil.copyfile(NET, self.net)
        shutil.copyfile(SETTINGS, self.settings)

    def generate(self, *options, output=None, invalid=False):
        target = output or self.output
        if invalid and not target.exists():
            target.write_bytes(b"existing output")
        before = target.read_bytes() if invalid else None
        cmd = [sys.executable, "-B", "-X", "utf8", SCRIPT, "--output", target]
        if invalid:
            cmd.extend(["--net", self.net, "--settings", self.settings])
        result = subprocess.run([*cmd, *options], cwd=self.work, capture_output=True,
                                encoding="utf-8", timeout=30)
        if invalid:
            self.assertEqual(target.read_bytes(), before, f"Dosya değişti: {target}")
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn("error:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(target.is_file(), result.stdout)

    def test_default_from_other_directory(self):
        self.generate()
        self.assertEqual(list(map(signature, plans(self.output))),
                         list(map(signature, plans(SIGNALS))))

    def test_deterministic_output(self):
        self.generate()
        first = self.output.read_bytes()
        self.output.unlink()
        self.generate()
        self.assertEqual(first, self.output.read_bytes())

    def test_alternative_shifts(self):
        reference = plans(SIGNALS)
        for value in ("0", "2.5", "10"):
            with self.subTest(shift=value):
                self.generate("--net", self.net, "--settings", self.settings,
                              "--green-shift", value)
                generated = plans(self.output)
                self.assertEqual(len(generated), 12)
                for old, new in zip(reference, generated, strict=True):
                    self.assertEqual(old.attrib, new.attrib)
                    self.assertEqual([p.get("state") for p in old], [p.get("state") for p in new])
                    key = next(k for k, tls in TLS.items() if tls == new.get("id"))
                    main, side, base = GREEN[key]
                    sign = {"main_priority": 1, "side_priority": -1, "fixed": 0}
                    shift = sign[new.attrib["programID"]] * Decimal(value)
                    expected = durations(old)
                    expected[main], expected[side] = base + shift, base - shift
                    self.assertEqual(durations(new), expected, new.attrib)

    def test_invalid_shifts_and_zero_duration_boundary(self):
        for value in ("-1", "NaN", "inf", "100", "39", "abc"):
            with self.subTest(shift=value):
                self.generate("--green-shift", value, invalid=True)

    def test_missing_net(self):
        self.net.unlink()
        self.generate(invalid=True)

    def test_missing_settings(self):
        self.settings.unlink()
        self.generate(invalid=True)

    def test_malformed_xml(self):
        self.net.write_text("<net>", encoding="utf-8")
        self.generate(invalid=True)

    def test_malformed_yaml(self):
        self.settings.write_text("intersections: [", encoding="utf-8")
        self.generate(invalid=True)

    def test_invalid_targets(self):
        for case in ("duplicate", "unknown", "missing", "overlap", "wrong_edge"):
            with self.subTest(case=case):
                data = yaml.safe_load(SETTINGS.read_bytes())
                items = data["intersections"]
                if case == "duplicate":
                    items[1]["tls_id"] = items[0]["tls_id"]
                elif case == "unknown":
                    items[0]["tls_id"] = "unknown"
                elif case == "missing":
                    del items[0]["side_edges"]
                elif case == "overlap":
                    items[0]["main_edges"] = items[0]["side_edges"]
                else:
                    items[0]["main_edges"] = ["unknown"]
                self.settings.write_text(yaml.safe_dump(data), encoding="utf-8")
                self.generate(invalid=True)

    def test_invalid_network_phases(self):
        for attr, value in (("state", "GGGGG"), ("state", "GG"), ("state", "rrrrr"),
                            ("duration", "0"), ("duration", "-1"), ("duration", "NaN"),
                            ("duration", "inf"), ("duration", "abc")):
            with self.subTest(attribute=attr, value=value):
                tree = ET.parse(NET)
                phase = tree.find(f"tlLogic[@id='{TLS['K2']}'][@programID='0']/phase")
                phase.set(attr, value)
                tree.write(self.net, encoding="utf-8")
                self.generate(invalid=True)

    def test_protect_input_paths(self):
        for path in (self.net, self.settings):
            with self.subTest(source=path.name):
                self.generate(output=path, invalid=True)

    def test_sumo_load(self):
        executable, home = find_sumo()
        if not executable:
            self.skipTest("SUMO proje ortamında, SUMO_HOME veya PATH içinde bulunamadı.")
        self.generate()
        env = os.environ.copy()
        if home:
            env["SUMO_HOME"] = str(home)
        result = subprocess.run(
            [executable, "-n", NET, "-a", self.output, "--xml-validation", "always",
             "--xml-validation.net", "always", "--end", "90"],
            cwd=self.work, env=env, capture_output=True, encoding="utf-8",
            errors="replace", timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
