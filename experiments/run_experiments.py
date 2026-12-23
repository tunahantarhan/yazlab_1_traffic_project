import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ["kafka", "kafka-init", "clickhouse", "grafana", "stream-processor", "decision-service"]
STREAM_READY = "indicators akışı hazır"


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def load_env(path=ROOT / ".env"):
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def load_settings():
    path = Path(os.environ.get("SETTINGS_PATH", ROOT / "config" / "settings.yaml"))
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def compose(*args, capture=False):
    return subprocess.run(["docker", "compose", *args], cwd=ROOT, text=True, capture_output=capture)


# ---- CLICKHOUSE ----
class ClickHouse:
    def __init__(self, env):
        self.url = f"http://localhost:{env['CLICKHOUSE_HTTP_PORT']}/"
        self.auth = {"user": env["CLICKHOUSE_USER"], "password": env["CLICKHOUSE_PASSWORD"],
                     "database": env["CLICKHOUSE_DB"],
                     # 64 bit sayılar json'da string yerine sayı olarak döner
                     "output_format_json_quote_64bit_integers": 0}

    def query(self, sql, run_id=None):
        # run_id sorguya parametre olarak geçilir, string birleştirme yapılmaz
        params = dict(self.auth)
        if run_id is not None:
            params["param_run_id"] = run_id
        req = urllib.request.Request(self.url + "?" + urllib.parse.urlencode(params), data=sql.encode("utf-8"))
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8")

    def rows(self, sql, run_id=None):
        text = self.query(sql + " FORMAT JSONEachRow", run_id)
        return [json.loads(line) for line in text.splitlines() if line]

    def wait_ready(self, timeout=120):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                self.query("SELECT 1")
                return
            except (urllib.error.URLError, ConnectionError):
                time.sleep(2)
        raise RuntimeError("clickhouse'a bağlanılamadı")


# ---- PIPELINE ----
def start_pipeline(ch, build=True):
    if build:
        log("imajlar build ediliyor")
        if compose("build", "sumo-bridge", "stream-processor", "decision-service").returncode:
            raise SystemExit("build başarısız")
    if compose("up", "-d", *PIPELINE).returncode:
        raise SystemExit("servisler başlatılamadı")
    # karar servisi settings.yaml'daki güncel eşiklerle başlasın diye bir kez yeniden oluşturulur
    compose("up", "-d", "--force-recreate", "--no-deps", "decision-service", capture=True)
    ch.wait_ready()


def reset_stream(timeout=180):
    # spark watermark'ı tüm run'lar için ortak, sim 10 kat hızlı aktığı için bir önceki run'ın
    # event time'ı ileride kalır ve yeni run'ın kayıtları geç sayılır. bu yüzden her run öncesi
    # container boş checkpoint ile yeniden oluşturulur ve latest offset'ten başlar
    compose("up", "-d", "--force-recreate", "--no-deps", "stream-processor", capture=True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if STREAM_READY in compose("logs", "stream-processor", capture=True).stdout:
            return
        time.sleep(2)
    raise RuntimeError("stream-processor hazır olmadı")


def wait_ingested(ch, run_id, expected, timeout=120):
    # ham kayıtlar tamamlanıp her pencere için karar yazıldıktan ve sayılar iki ölçümde
    # değişmedikten sonra bitti sayılır
    sql = """SELECT
        (SELECT count() FROM traffic.raw_lane_metrics WHERE run_id = {run_id:String}) AS raw,
        (SELECT count() FROM traffic.intersection_indicators WHERE run_id = {run_id:String}) AS ind,
        (SELECT count() FROM traffic.intersection_states WHERE run_id = {run_id:String}) AS st,
        (SELECT count() FROM traffic.control_actions WHERE run_id = {run_id:String}) AS act"""
    last = None
    deadline = time.time() + timeout
    while time.time() < deadline:
        counts = ch.rows(sql, run_id)[0]
        if counts["raw"] >= expected and counts["st"] >= counts["ind"] and counts == last:
            return counts
        last = counts
        time.sleep(5)
    log(f"uyarı: kayıtlar {timeout} sn içinde tamamlanmadı: {last}")
    return last


# ---- SİSTEM METRİKLERİ ----
def latency_stats(ch, run_id, table, expr, where=""):
    sql = f"""SELECT count() AS n, round(avg(x)) AS mean, round(quantile(0.5)(x)) AS p50,
        round(quantile(0.95)(x)) AS p95, max(x) AS max
        FROM (SELECT {expr} AS x FROM traffic.{table} WHERE run_id = {{run_id:String}} {where})"""
    row = ch.rows(sql, run_id)[0]
    # fixed modda komut uygulanmadığı için kontrol gecikmeleri boş kalır
    if not int(row.pop("n")):
        return None
    return {k: int(float(v)) for k, v in row.items()}


def system_metrics(ch, meta, publish_every):
    run_id = meta["run_id"]
    raw = ch.rows("""SELECT count() AS stored, uniqExact(sim_time) AS covered,
        dateDiff('millisecond', min(ingested_at), max(ingested_at)) AS span_ms,
        arrayMax(arrayDifference(arraySort(groupUniqArray(toUnixTimestamp64Milli(produced_at))))) AS max_gap_ms
        FROM traffic.raw_lane_metrics WHERE run_id = {run_id:String}""", run_id)[0]
    other = ch.rows("""SELECT
        (SELECT count() FROM traffic.intersection_indicators WHERE run_id = {run_id:String}) AS windows,
        (SELECT countIf(applied) FROM traffic.control_actions WHERE run_id = {run_id:String}) AS switches""",
                    run_id)[0]
    stored, span_ms = int(raw["stored"]), int(raw["span_ms"])
    expected_steps = meta["steps"] // publish_every
    return {
        "run_id": run_id,
        "scenario": meta["scenario"],
        "mode": meta["mode"],
        "seed": meta["seed"],
        "records_sent": meta["records_sent"],
        "records_stored": stored,
        # clickhouse'a yazılan kayıtların ilk ve son yazılma anı arasındaki hız
        "records_per_sec": round(stored / (span_ms / 1000), 1) if span_ms else None,
        "wall_seconds": meta["wall_seconds"],
        "indicator_windows": int(other["windows"]),
        # ardışık iki ham kayıt grubu arasındaki en uzun üretim boşluğu
        "max_gap_ms": int(raw["max_gap_ms"]),
        # verisi clickhouse'a ulaşan sim adımlarının oranı
        "continuity_ratio": round(int(raw["covered"]) / expected_steps, 4) if expected_steps else None,
        "switches": int(other["switches"]),
        "e2e_latency_ms": latency_stats(ch, run_id, "control_actions", "e2e_latency_ms", "AND applied"),
        "control_latency_ms": latency_stats(ch, run_id, "control_actions", "control_latency_ms", "AND applied"),
        # her iki modda da ölçülür: ham kayıttan spark çıktısına ve karara kadar geçen süre
        "stream_latency_ms": latency_stats(ch, run_id, "intersection_indicators",
                                           "dateDiff('millisecond', source_produced_at, emitted_at)"),
        "decision_latency_ms": latency_stats(ch, run_id, "intersection_states",
                                             "dateDiff('millisecond', source_produced_at, decided_at)"),
    }


def export_tables(ch, run_id, out_dir):
    # pencere, karar ve komut kayıtları analiz ve grafikler için csv olarak saklanır
    tables = {
        "indicators.csv": ("intersection_indicators", "intersection, window_end"),
        "states.csv": ("intersection_states", "intersection, window_end"),
        "actions.csv": ("control_actions", "intersection, applied_at"),
    }
    for name, (table, order) in tables.items():
        sql = f"SELECT * FROM traffic.{table} WHERE run_id = {{run_id:String}} ORDER BY {order} FORMAT CSVWithNames"
        (out_dir / name).write_text(ch.query(sql, run_id), encoding="utf-8")


# ---- DENEY DÖNGÜSÜ ----
def run_one(ch, settings, scenario, mode, seed):
    out_dir = ROOT / settings["experiment"]["output_dir"] / scenario / mode / f"seed_{seed}"
    reset_stream()
    started = time.time()
    result = compose("run", "--rm", "--no-deps", "sumo-bridge",
                     "--scenario", scenario, "--mode", mode, "--seed", str(seed))
    if result.returncode:
        raise RuntimeError(f"sumo-bridge {result.returncode} koduyla çıktı")

    meta = json.loads((out_dir / "run_meta.json").read_text(encoding="utf-8"))
    if "end_epoch_ms" not in meta or meta["start_epoch_ms"] < started * 1000 - 5000:
        raise RuntimeError("run_meta.json bu run'a ait değil")
    counts = wait_ingested(ch, meta["run_id"], meta["records_sent"])
    log(f"clickhouse: {counts}")

    publish_every = max(1, int(settings["simulation"].get("publish_interval", 1)))
    metrics = system_metrics(ch, meta, publish_every)
    export_tables(ch, meta["run_id"], out_dir)
    (out_dir / "system_metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    return metrics


def parse_args(exp):
    parser = argparse.ArgumentParser(description="senaryo × mod × seed deneylerini sırayla çalıştırır")
    parser.add_argument("--scenarios", nargs="+", default=exp["scenarios"], choices=exp["scenarios"])
    parser.add_argument("--modes", nargs="+", default=exp["modes"], choices=exp["modes"])
    parser.add_argument("--seeds", nargs="+", type=int, default=exp["seeds"])
    parser.add_argument("--skip-existing", action="store_true", help="system_metrics.json'u olan run'lar atlanır")
    parser.add_argument("--no-build", action="store_true", help="imajlar yeniden build edilmez")
    return parser.parse_args()


def main():
    settings = load_settings()
    exp = settings["experiment"]
    args = parse_args(exp)
    ch = ClickHouse(load_env())

    # aynı senaryo ve seed'in fixed ve adaptive run'ları art arda koşulur
    runs = [(s, m, seed) for s in args.scenarios for seed in args.seeds for m in args.modes]
    if args.skip_existing:
        runs = [r for r in runs
                if not (ROOT / exp["output_dir"] / r[0] / r[1] / f"seed_{r[2]}" / "system_metrics.json").exists()]
    if not runs:
        log("çalıştırılacak run yok")
        return

    start_pipeline(ch, build=not args.no_build)

    failed = []
    for i, (scenario, mode, seed) in enumerate(runs, 1):
        log(f"[{i}/{len(runs)}] {scenario} {mode} seed={seed} başladı")
        try:
            m = run_one(ch, settings, scenario, mode, seed)
            log(f"[{i}/{len(runs)}] bitti: {m['records_stored']} kayıt, {m['indicator_windows']} pencere, "
                f"{m['switches']} plan değişimi, e2e={m['e2e_latency_ms']}")
        except (RuntimeError, OSError, urllib.error.URLError) as exc:
            log(f"[{i}/{len(runs)}] hata: {exc}")
            failed.append((scenario, mode, seed))

    if failed:
        log(f"başarısız run'lar: {failed}")
        sys.exit(1)
    log("tüm run'lar tamamlandı")


if __name__ == "__main__":
    main()
