"""Offline analysis contract tests. All run data and reports live in TEMP."""
import csv
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "analyze_results.py"
sys.path.insert(0, str(SCRIPT.parent))
try:
    import analyze_results as analysis
finally:
    sys.path.pop(0)

SCENARIOS = ("normal", "main_surge", "side_inflow")
MODES = ("fixed", "adaptive")
SEEDS = (11, 22, 33)
GROUPS = ("e2e", "control", "stream", "decision")
STATS = ("mean", "p50", "p95", "max")
RUN_COLUMNS = """
scenario mode seed run_id planned_count tripinfo_count completed_count unfinished_count
undeparted_tripinfo_count mean_duration_s mean_wait_s mean_time_loss_s mean_depart_delay_s
median_duration_s p95_duration_s p95_wait_s mean_speed_kmh mean_stops
inserted_count arrived_count running_count
pending_count teleport_count collision_count last_step_time_s elapsed_s completion_pct
completed_per_hour mean_network_queue_m max_network_queue_m max_lane_queue_m
records_sent_count records_stored_count indicator_windows_count switches_count
records_per_sec max_gap_ms continuity_ratio wall_time_s
""".split() + [f"{g}_latency_{s}_ms" for g in GROUPS for s in STATS]
PAIR_COLUMNS = """
scenario metric pair_count paired_seeds fixed_mean adaptive_mean fixed_stddev
adaptive_stddev delta absolute_change change_pct improvement_pct
""".split()
ROUTE = "sumo/routes/{scenario}/seed_{seed}.rou.xml"


def trip(key, duration, wait=0, loss=0, delay=0, depart=0, arrival=None, vaporized="",
         length=None, stops=None):
    if arrival is None:
        arrival = duration
    extra = "" if length is None else f' routeLength="{length}"'
    extra += "" if stops is None else f' waitingCount="{stops}"'
    return (f'<tripinfo id="{key}" depart="{depart}" arrival="{arrival}" '
            f'duration="{duration}" waitingTime="{wait}" timeLoss="{loss}" '
            f'departDelay="{delay}" vaporized="{vaporized}"{extra}/>')


def step(t, inserted=2, arrived=1, running=1, waiting=0, teleports=0, collisions=0):
    return (f'<step time="{t}" loaded="81" inserted="{inserted}" arrived="{arrived}" '
            f'running="{running}" waiting="{waiting}" teleports="{teleports}" '
            f'collisions="{collisions}"/>')


def queue(t, *lengths):
    lanes = "".join(f'<lane id="road_{i}" queueing_length="{v}" queueing_time="50" '
                    'queueing_length_experimental="99"/>' for i, v in enumerate(lengths))
    return f'<data timestep="{t}"><lanes>{lanes}</lanes></data>'


def write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def snapshot(folder):
    return {p.relative_to(folder): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file()}


class TempCase(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def xml(self, tag, *rows):
        path = self.root / "fixture.xml"
        path.write_text(f"<{tag}>" + "".join(rows) + f"</{tag}>", encoding="utf-8")
        return path


class XmlTests(TempCase):
    def test_only_completed_trips_contribute(self):
        path = self.xml("tripinfos", trip("a", 10, 2, 3, 1), trip("b", 30, 6, 7, 5),
                        trip("c", 900, 800, 850, 700, arrival=-1),
                        trip("d", 999, 900, 950, 700, vaporized="collision"),
                        trip("e", -1, depart=-1, arrival=-1))
        row = analysis.analyze_tripinfo(path)
        self.assertEqual(list(row.values())[:4], [5, 2, 2, 1])
        self.assertEqual(row["mean_duration_s"], 20)
        self.assertEqual(row["mean_wait_s"], 4)
        self.assertEqual(row["mean_time_loss_s"], 5)
        self.assertEqual(row["mean_depart_delay_s"], 3)
        self.assertEqual(row["median_duration_s"], 20)
        self.assertAlmostEqual(row["p95_duration_s"], 29)
        self.assertAlmostEqual(row["p95_wait_s"], 5.8)

    def test_speed_and_stops_use_completed_trips(self):
        path = self.xml("tripinfos", trip("a", 10, length=100, stops=1),
                        trip("b", 20, length=100, stops=3),
                        trip("c", 50, length=100, stops=9, arrival=-1))
        row = analysis.analyze_tripinfo(path)
        self.assertAlmostEqual(row["mean_speed_kmh"], 27)
        self.assertEqual(row["mean_stops"], 2)
        row = analysis.analyze_tripinfo(self.xml("tripinfos", trip("a", 10)))
        self.assertIsNone(row["mean_speed_kmh"])
        self.assertIsNone(row["mean_stops"])

    def test_no_arrivals_and_real_zero(self):
        row = analysis.analyze_tripinfo(self.xml("tripinfos", trip("a", 900, arrival=-1)))
        self.assertEqual(row["completed_count"], 0)
        for key in RUN_COLUMNS[9:18]:
            self.assertIsNone(row[key])
        row = analysis.analyze_tripinfo(self.xml("tripinfos", trip("a", 10)))
        for key in ("mean_wait_s", "p95_wait_s", "mean_time_loss_s", "mean_depart_delay_s"):
            self.assertEqual(row[key], 0)

    def test_invalid_trips(self):
        for item in (trip("a", 1, wait="NaN"), trip("a", 1, loss="inf"),
                     trip("a", 1, delay=-2), trip("a", "abc", arrival=10),
                     trip("a", 1, depart=-1), trip("a", 1) * 2):
            with self.subTest(item=item), self.assertRaises(ValueError):
                analysis.analyze_tripinfo(self.xml("tripinfos", item))

    def test_final_counters_and_elapsed_time(self):
        path = self.xml("summary", step(0, 3, 1, 2, 1, 1, 1), step(0.5, 4, 3, 1, 2, 2, 1))
        self.assertEqual(analysis.analyze_summary(path, 0.5), dict(
            inserted_count=4, arrived_count=3, running_count=1, pending_count=2,
            teleport_count=2, collision_count=1, last_step_time_s=0.5, elapsed_s=1,
            completion_pct=75, completed_per_hour=10800))

    def test_zero_inserted(self):
        row = analysis.analyze_summary(self.xml("summary", step(0, 0, 0, 0)), 1)
        self.assertIsNone(row["completion_pct"])
        self.assertEqual(row["completed_per_hour"], 0)

    def test_invalid_summary(self):
        for rows in ("", '<step time="0"/>', step(0) + step(2), step(0, -1),
                     step(0) + step(1, 1), step(0, arrived="nan")):
            with self.subTest(rows=rows), self.assertRaises((KeyError, ValueError)):
                analysis.analyze_summary(self.xml("summary", rows), 1)

    def test_standard_queue_including_empty_steps(self):
        path = self.xml("queue-export", queue(0), queue(1, 3, 7), queue(2, 2, 4), queue(3))
        self.assertEqual(analysis.analyze_queue(path, 1, 4), dict(
            mean_network_queue_m=4, max_network_queue_m=10, max_lane_queue_m=7))

    def test_zero_queue_ignores_experimental_length(self):
        path = self.xml("queue-export", queue(0), queue(1, 0))
        self.assertEqual(list(analysis.analyze_queue(path, 1, 2).values()), [0, 0, 0])

    def test_queue_timeline(self):
        for times in ((0, 1), (0, 2, 3), (0, 1, 1), (0, 2, 1)):
            with self.subTest(times=times), self.assertRaises(ValueError):
                analysis.analyze_queue(self.xml("queue-export", *map(queue, times)), 1, 3)

    def test_invalid_queue_length(self):
        for length in ("bad", -1, "NaN", "inf", "-inf"):
            with self.subTest(length=length), self.assertRaises(ValueError):
                analysis.analyze_queue(self.xml("queue-export", queue(0, length)), 1, 1)


class StatisticsTests(unittest.TestCase):
    def test_empty_and_unsorted_samples(self):
        self.assertIsNone(analysis.average([]))
        self.assertIsNone(analysis.percentile([], 95))
        self.assertEqual(analysis.average([1, 2, 9]), 4)
        self.assertEqual(analysis.percentile([10, 0, 4, 2], 50), 3)
        self.assertAlmostEqual(analysis.percentile([10, 0, 4, 2], 95), 9.1)

    def test_paired_sample_statistics(self):
        rows = [dict(scenario="normal", mode=mode, seed=seed, mean_duration_s=value)
                for mode, values in zip(MODES, ((100, 120, 140), (90, 110, 130)))
                for seed, value in zip(SEEDS, values)]
        pair, = analysis.compare_runs(rows, ["normal"], SEEDS)
        for key, value in dict(pair_count=3, fixed_mean=120, adaptive_mean=110,
                               fixed_stddev=20, adaptive_stddev=20, delta=-10,
                               absolute_change=10, change_pct=-25/3, improvement_pct=25/3).items():
            self.assertAlmostEqual(pair[key], value)

    def test_metric_specific_pairs_and_direction(self):
        rows = [dict(scenario="normal", mode=mode, seed=seed, mean_wait_s=wait,
                     completed_count=count, records_per_sec=count, mean_time_loss_s=loss)
                for mode, seed, wait, count, loss in (
                    ("fixed", 11, 10, 4, 0), ("adaptive", 11, 12, 5, 1),
                    ("fixed", 22, None, 6, 0), ("adaptive", 22, 99, 7, 2),
                    ("fixed", 33, 700, 700, 700))]
        rows.append(dict(rows[-1], scenario="main_surge", mode="adaptive"))
        pairs = {p["metric"]: p for p in analysis.compare_runs(rows, ["normal"], SEEDS)}
        wait = pairs["mean_wait_s"]
        self.assertEqual(wait["paired_seeds"], "11")
        self.assertIsNone(wait["fixed_stddev"])
        self.assertIsNone(wait["adaptive_stddev"])
        self.assertAlmostEqual(wait["improvement_pct"], -20)
        self.assertEqual(pairs["completed_count"]["paired_seeds"], "11;22")
        self.assertAlmostEqual(pairs["completed_count"]["improvement_pct"], 20)
        self.assertIsNone(pairs["records_per_sec"]["improvement_pct"])
        self.assertIsNone(pairs["mean_time_loss_s"]["change_pct"])
        self.assertIsNone(pairs["mean_time_loss_s"]["improvement_pct"])


class RunTests(TempCase):
    def setUp(self):
        super().setUp()
        self.raw = self.root / "raw"
        self.out = self.root / "reports"
        self.sim = dict(step_length=1, duration=3600, route_file=ROUTE)

    def fixture(self, scenario="normal", mode="fixed", seed=11):
        folder = self.raw / scenario / mode / f"seed_{seed}"
        folder.mkdir(parents=True)
        offset = 100 * SCENARIOS.index(scenario) + 20 * SEEDS.index(seed)
        duration = 100 + offset - (10 if mode == "adaptive" else 0)
        start = 1700000000000 + duration
        identity = dict(scenario=scenario, mode=mode, seed=seed,
                        run_id=f"{scenario}_{mode}_s{seed}_{start}",
                        records_sent=20400, wall_seconds=40)
        # Short, deliberately truncated run with a configured limit of 3600 s.
        steps = 400
        write_json(folder / "run_meta.json", dict(
            identity, start_epoch_ms=start, end_epoch_ms=start + 40000,
            duration=3600, step_length=1, steps=steps, speed_factor=10, intersections=[],
            route_file=ROUTE.format(scenario=scenario, seed=seed)))
        metrics = dict(identity, records_stored=20399, records_per_sec=510.5,
                       indicator_windows=48, switches=3 if mode == "adaptive" else 0,
                       max_gap_ms=115, continuity_ratio=0.975)
        for i, group in enumerate(GROUPS):
            base = duration + 10 * i
            latency = dict(mean=base, p50=base-1, p95=base+5, max=base+9)
            metrics[group + "_latency_ms"] = None if mode == "fixed" and i < 2 else latency
        write_json(folder / "system_metrics.json", metrics)
        (folder / "tripinfo.xml").write_text(
            "<tripinfos>" + trip("done", duration, length=10 * duration, stops=1) +
            trip("running", steps, arrival=-1, vaporized="end") + "</tripinfos>", encoding="utf-8")
        summary = "".join(step(t, 2, int(t >= duration), 1 if t >= duration else 2)
                          for t in range(steps))
        (folder / "summary.xml").write_text(f"<summary>{summary}</summary>", encoding="utf-8")
        data = "".join(queue(t) for t in range(steps))
        (folder / "queue.xml").write_text(f"<queue-export>{data}</queue-export>", encoding="utf-8")
        return folder

    def matrix(self):
        for args in itertools.product(SCENARIOS, MODES, SEEDS):
            self.fixture(*args)

    def cli(self, *args, success=True, output=None):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--input-dir", str(self.raw),
             "--output-dir", str(output or self.out), *args],
            cwd=self.root, capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def table(self, name, columns):
        with (self.out / name).open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(reader.fieldnames, columns)
            rows = list(reader)
            for row in rows:
                self.assertNotIn(None, row)
                self.assertNotIn(None, row.values())
            return rows

    def report(self):
        return (self.out / "comparison.md").read_text(encoding="utf-8")

    def test_consistency_and_route_plan(self):
        folder = self.fixture()
        row, notes = analysis.analyze_run(folder, "normal", "fixed", 11, self.sim)
        self.assertEqual(row["planned_count"], 1600)  # loaded=81
        self.assertEqual(row["unfinished_count"], 1)
        self.assertEqual(len(notes), 2)  # short run and incomplete demand
        path = folder / "tripinfo.xml"
        path.write_text("<tripinfos>" + trip("removed", 12, vaporized="collision") +
                        "</tripinfos>", encoding="utf-8")
        _, notes = analysis.analyze_run(folder, "normal", "fixed", 11, self.sim)
        self.assertIn("tripinfo tamamlanan ve summary arrived farklı", notes)
        self.assertIn("kalkmış tripinfo sayısı ve inserted farklı", notes)

    def test_identity_mismatches(self):
        folder = self.fixture()
        for name in ("system_metrics.json", "run_meta.json"):
            path = folder / name
            original = json.loads(path.read_bytes())
            for key, value in dict(scenario="side_inflow", mode="adaptive", seed=33,
                                   run_id="other").items():
                with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, "kimli|run_id"):
                    write_json(path, {**original, key: value})
                    analysis.analyze_run(folder, "normal", "fixed", 11, self.sim)
            write_json(path, original)
        for name in ("system_metrics.json", "run_meta.json"):
            path = folder / name
            write_json(path, dict(json.loads(path.read_bytes()), run_id="wrong_but_shared"))
        with self.assertRaisesRegex(ValueError, "run_id"):
            analysis.analyze_run(folder, "normal", "fixed", 11, self.sim)

    def test_zero_latency_and_null_in_csv(self):
        path = self.fixture() / "system_metrics.json"
        metrics = json.loads(path.read_bytes())
        metrics["stream_latency_ms"] = dict.fromkeys(STATS, 0)
        write_json(path, metrics)
        self.cli("--allow-partial")
        row, = self.table("metrics_by_run.csv", RUN_COLUMNS)
        for stat in STATS:
            self.assertEqual(float(row[f"stream_latency_{stat}_ms"]), 0)
            self.assertEqual(row[f"control_latency_{stat}_ms"], "")

    def test_matrix_and_deterministic_reports(self):
        self.matrix()
        before = snapshot(self.raw)
        self.cli()
        files = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.assertEqual(set(files), {"metrics_by_run.csv", "comparison.csv", "comparison.md"})
        self.cli()
        self.assertEqual(files, {p.name: p.read_bytes() for p in self.out.iterdir()})
        self.assertEqual(snapshot(self.raw), before)
        runs = self.table("metrics_by_run.csv", RUN_COLUMNS)
        pairs = self.table("comparison.csv", PAIR_COLUMNS)
        self.assertEqual((len(runs), len(RUN_COLUMNS)), (18, 55))
        self.assertEqual((len(pairs), len(PAIR_COLUMNS)), (153, 12))
        self.assertEqual(len({r["run_id"] for r in runs}), 18)
        self.assertEqual([(r["scenario"], r["mode"], int(r["seed"])) for r in runs],
                         list(itertools.product(SCENARIOS, MODES, SEEDS)))
        self.assertEqual([(p["scenario"], p["metric"]) for p in pairs],
                         list(itertools.product(SCENARIOS, RUN_COLUMNS[4:])))
        report = self.report()
        self.assertIn("# Tam deney karşılaştırması", report)
        self.assertIn("18 deney analiz edildi. Kullanılan seed değerleri 11, 22, 33.", report)
        for row in runs:
            fixed = row["mode"] == "fixed"
            index = SCENARIOS.index(row["scenario"])
            expected = (100 if fixed else 90) + index * 100 + {11: 0, 22: 20, 33: 40}[int(row["seed"])]
            self.assertEqual(float(row["mean_duration_s"]), expected)
            for key, value in dict(records_sent_count=20400, records_stored_count=20399,
                                   indicator_windows_count=48, switches_count=0 if fixed else 3,
                                   records_per_sec=510.5, max_gap_ms=115, continuity_ratio=.975,
                                   wall_time_s=40).items():
                self.assertAlmostEqual(float(row[key]), value)
            for group, offset in zip(GROUPS, (0, 10, 20, 30)):
                for stat, diff in zip(STATS, (0, -1, 5, 9)):
                    value = row[f"{group}_latency_{stat}_ms"]
                    if fixed and group in ("control", "e2e"):
                        self.assertEqual(value, "")
                    else:
                        self.assertEqual(float(value), expected + offset + diff)
            if not fixed:
                self.assertIn(f"| adaptive | {row['seed']} | Uçtan uca | {expected} | "
                              f"{expected-1} | {expected+5} | {expected+9} |", report)
        for pair in pairs:
            if pair["metric"].startswith(("control_latency_", "e2e_latency_")):
                self.assertEqual(pair["pair_count"], "0")
                self.assertEqual(pair["change_pct"], "")
                self.assertEqual(pair["improvement_pct"], "")
                continue
            self.assertEqual(pair["pair_count"], "3")
            self.assertEqual(pair["paired_seeds"], "11;22;33")
            if pair["metric"] == "mean_duration_s":
                baseline = {"normal": 120, "main_surge": 220, "side_inflow": 320}[pair["scenario"]]
                self.assertEqual(float(pair["fixed_mean"]), baseline)
                self.assertEqual(float(pair["adaptive_mean"]), baseline - 10)
                self.assertAlmostEqual(float(pair["improvement_pct"]), 1000 / baseline)

    def test_missing_run_preserves_reports_and_partial_pairs(self):
        self.matrix()
        self.cli()
        original = snapshot(self.out)
        key = "normal/adaptive/seed_11"
        (self.raw / key).rename(self.root / "omitted")
        self.assertIn(key, self.cli(success=False).stderr)
        self.assertEqual(snapshot(self.out), original)
        self.cli("--allow-partial")
        rows = self.table("metrics_by_run.csv", RUN_COLUMNS)
        self.assertEqual(len(rows), 17)
        self.assertIn(("normal", "fixed", "11"), [(r["scenario"], r["mode"], r["seed"]) for r in rows])
        pair, = [p for p in self.table("comparison.csv", PAIR_COLUMNS)
                 if p["scenario"] == "normal" and p["metric"] == "mean_duration_s"]
        self.assertEqual(pair["paired_seeds"], "22;33")
        self.assertEqual(pair["pair_count"], "2")
        self.assertEqual(float(pair["fixed_mean"]), 130)
        self.assertEqual(float(pair["adaptive_mean"]), 120)
        self.assertIn("# Kısmi", self.report())
        self.assertIn("17 deney analiz edildi", self.report())
        self.assertIn(key + " eksik", self.report())

    def test_invalid_runs_are_reported(self):
        self.fixture()
        cases = [
            ("tripinfo.xml", "<tripinfos>"),
            ("system_metrics.json", "{"),
            ("summary.xml", None),
            ("queue.xml", "<queue-export>" + queue(0, -1) + "</queue-export>"),
            ("run_meta.json", "identity"),
        ]
        keys = []
        for (mode, seed), (name, content) in zip(list(itertools.product(MODES, SEEDS))[1:], cases):
            folder = self.fixture(mode=mode, seed=seed)
            path = folder / name
            keys.append(folder.relative_to(self.raw).as_posix())
            if content is None:
                path.unlink()
            elif content == "identity":
                write_json(path, dict(json.loads(path.read_bytes()), seed=999))
            else:
                path.write_text(content, encoding="utf-8")
        result = self.cli(success=False)
        self.assertFalse(self.out.exists())
        self.cli("--allow-partial")
        report = self.report()
        for key in keys:
            self.assertIn(key + " geçersiz", result.stderr)
            self.assertIn(key + " geçersiz", report)
        self.assertIn("summary.xml eksik", report)
        self.assertIn("queueing_length", report)
        self.assertIn("main_surge/fixed/seed_11 eksik", report)
        self.assertEqual(len(self.table("metrics_by_run.csv", RUN_COLUMNS)), 1)

    def test_no_valid_run_fails_even_in_partial_mode(self):
        (self.fixture() / "run_meta.json").write_text("{", encoding="utf-8")
        self.cli("--allow-partial", success=False)
        self.assertFalse(self.out.exists())

    def test_reject_output_inside_input(self):
        folder = self.fixture()
        before = snapshot(self.raw)
        for target in (self.raw, folder):
            with self.subTest(target=target):
                result = self.cli("--allow-partial", output=target, success=False)
                self.assertIn("ham veri dizininin içinde olamaz", result.stderr)
                self.assertEqual(snapshot(self.raw), before)

    def test_help(self):
        result = self.cli("--help")
        for option in ("--input-dir", "--output-dir", "--allow-partial"):
            self.assertIn(option, result.stdout)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
