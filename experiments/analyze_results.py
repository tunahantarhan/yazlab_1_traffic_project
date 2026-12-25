"""SUMO ve sistem çıktılarını okuyup aynı senaryo ve seed çiftlerini karşılaştırır."""

import argparse
import csv
import io
import itertools
import json
import math
from pathlib import Path
from statistics import mean, stdev
import sys
import tempfile
import xml.etree.ElementTree as ET

import yaml


ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / "config/settings.yaml"
LATENCIES = ("e2e", "control", "stream", "decision")
STATS = ("mean", "p50", "p95", "max")
LOWER = {
    "unfinished_count", "mean_duration_s", "mean_wait_s", "mean_time_loss_s",
    "mean_depart_delay_s", "median_duration_s", "p95_duration_s", "p95_wait_s",
    "mean_stops", "mean_network_queue_m", "max_network_queue_m", "max_lane_queue_m",
    "teleport_count", "collision_count", "pending_count",
}
HIGHER = {"completed_count", "completion_pct", "completed_per_hour", "mean_speed_kmh"}
IDENTITY = ("scenario", "mode", "seed", "run_id")


def number(value, label, *, integer=False, minimum=0):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{label}: geçersiz sayı {value!r}")
    try:
        n = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label}: geçersiz sayı {value!r}") from exc
    if not math.isfinite(n) or n < minimum or (integer and not n.is_integer()):
        raise ValueError(f"{label}: geçersiz sayı {value!r}")
    return int(n) if integer else n


def percentile(values, p):
    """0–100 arasındaki p için sıralı dizide (n-1)*p/100 konumunu kullan."""
    if not 0 <= p <= 100:
        raise ValueError("Yüzdelik 0 ile 100 arasında olmalı")
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * p / 100
    lo = math.floor(position)
    return ordered[lo] + (position - lo) * (ordered[math.ceil(position)] - ordered[lo])


def average(values):
    return mean(values) if values else None


def xml_rows(path, root_tag, row_tag):
    """Yalnızca kökün doğrudan çocuklarını işle. Büyük kuyruk dosyalarını bellekte tutma."""
    events = ET.iterparse(path, events=("start", "end"))
    _, root = next(events)
    if root.tag != root_tag:
        raise ValueError(f"{path.name}: {root_tag} kökü bekleniyor")
    depth = 0
    for event, node in events:
        if event == "start":
            depth += 1
            continue
        if depth == 1:
            if node.tag != row_tag:
                raise ValueError(f"{path.name}: beklenmeyen eleman {node.tag}")
            yield node
            root.clear()
        depth -= 1


def analyze_tripinfo(path):
    durations, waits, losses, delays, speeds, stops = [], [], [], [], [], []
    seen = set()
    not_departed = 0
    for trip in xml_rows(path, "tripinfos", "tripinfo"):
        a = trip.attrib
        if not a["id"] or a["id"] in seen:
            raise ValueError(f"tripinfo: boş veya tekrarlanan araç kimliği {a['id']}")
        seen.add(a["id"])
        for key in ("departPos", "departSpeed", "arrivalPos", "arrivalSpeed", "routeLength",
                    "waitingCount", "stopTime", "rerouteNo", "speedFactor"):
            if key in a:
                number(a[key], key, minimum=-1)
        depart = number(a["depart"], "depart", minimum=-1)
        arrival = number(a["arrival"], "arrival", minimum=-1)
        if any(-1 < t < 0 for t in (depart, arrival)) or (arrival >= 0 and arrival < depart):
            raise ValueError(f"Geçersiz kalkış/varış: {a['id']}")
        if depart == -1:
            if arrival >= 0:
                raise ValueError("Kalkmayan araç için varış bildirildi")
            for key in ("duration", "waitingTime", "timeLoss", "departDelay"):
                if key in a:
                    number(a[key], key, minimum=-1)
            not_departed += 1
            continue
        duration, wait, loss, delay = [
            number(a[k], k) for k in ("duration", "waitingTime", "timeLoss", "departDelay")
        ]
        if arrival == -1 or a.get("vaporized", "") not in ("", "false", "0"):
            continue
        durations.append(duration)
        waits.append(wait)
        losses.append(loss)
        delays.append(delay)
        # hız rota uzunluğu ve süreden km/sa olarak, duruş sayısı waitingCount alanından alınır
        if "routeLength" in a and duration > 0:
            speeds.append(number(a["routeLength"], "routeLength") / duration * 3.6)
        if "waitingCount" in a:
            stops.append(number(a["waitingCount"], "waitingCount", integer=True))
    return {
        "tripinfo_count": len(seen),
        "completed_count": len(durations),
        "unfinished_count": len(seen) - not_departed - len(durations),
        "undeparted_tripinfo_count": not_departed,
        "mean_duration_s": average(durations),
        "mean_wait_s": average(waits),
        "mean_time_loss_s": average(losses),
        "mean_depart_delay_s": average(delays),
        "median_duration_s": percentile(durations, 50),
        "p95_duration_s": percentile(durations, 95),
        "p95_wait_s": percentile(waits, 95),
        "mean_speed_kmh": average(speeds),
        "mean_stops": average(stops),
    }


def analyze_summary(path, step_length):
    last = {}
    steps = 0
    cumulative = ("inserted", "arrived", "teleports", "collisions")
    for step in xml_rows(path, "summary", "step"):
        a = step.attrib
        time = number(a["time"], "summary.time")
        if not math.isclose(time, steps * step_length, abs_tol=0.001):
            raise ValueError(f"summary: zaman adımı eksik veya sırasız ({time})")
        for key in ("loaded", "ended", "halting", "stopped", "discarded"):
            if key in a:
                number(a[key], key, integer=True)
        for key in ("meanWaitingTime", "meanTravelTime", "meanSpeed", "meanSpeedRelative", "duration"):
            if key in a:
                number(a[key], key, minimum=-1)
        current = {}
        for key in (*cumulative, "running", "waiting"):
            if key in ("teleports", "collisions") and key not in a:
                continue
            current[key] = number(a[key], key, integer=True)
            if key in cumulative and current[key] < last.get(key, 0):
                raise ValueError(f"summary: azalan kümülatif sayaç {key}")
        last = current
        steps += 1
    if not steps:
        raise ValueError("summary: zaman adımı yok")
    return {
        "inserted_count": last["inserted"], "arrived_count": last["arrived"],
        "running_count": last["running"], "pending_count": last["waiting"],
        "teleport_count": last.get("teleports"), "collision_count": last.get("collisions"),
        "last_step_time_s": time, "elapsed_s": steps * step_length,
        "completion_pct": 100 * last["arrived"] / last["inserted"] if last["inserted"] else None,
        "completed_per_hour": last["arrived"] * 3600 / (steps * step_length),
    }


def analyze_queue(path, step_length, expected_steps):
    totals = []
    peak_lane = 0.0
    for data in xml_rows(path, "queue-export", "data"):
        time = number(data.attrib["timestep"], "queue.timestep")
        if not math.isclose(time, len(totals) * step_length, abs_tol=0.001):
            raise ValueError(f"queue: eksik veya sırasız zaman adımı ({time})")
        lanes = data.find("lanes")
        if lanes is None or len(data) != 1:
            raise ValueError(f"queue: {time} adımında lanes bloğu geçersiz")
        lengths = {}
        for lane in lanes:
            key = lane.attrib["id"]
            if lane.tag != "lane" or not key or key in lengths:
                raise ValueError(f"queue: geçersiz veya tekrarlanan şerit {key}")
            lengths[key] = number(lane.attrib["queueing_length"], "queueing_length")
            for attr in ("queueing_length_experimental", "queueing_time"):
                if attr in lane.attrib:
                    number(lane.attrib[attr], attr)
        totals.append(math.fsum(lengths.values()))
        peak_lane = max(peak_lane, max(lengths.values(), default=0))
    if not totals or len(totals) != expected_steps:
        raise ValueError(f"queue: {expected_steps} adım beklenirken {len(totals)} bulundu")
    return {
        "mean_network_queue_m": mean(totals),
        "max_network_queue_m": max(totals),
        "max_lane_queue_m": peak_lane,
    }


def read_json(path):
    def invalid(value):
        raise ValueError(f"{path.name}: geçersiz JSON sayısı {value}")

    data = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=invalid)
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: JSON nesnesi gerekli")
    return data


def system_values(metrics):
    result = {}
    for key in ("records_sent", "records_stored", "indicator_windows", "switches"):
        result[key + "_count"] = number(metrics[key], key, integer=True)
    for key in ("records_per_sec", "max_gap_ms", "continuity_ratio"):
        result[key] = None if metrics[key] is None else number(metrics[key], key)
    if result["continuity_ratio"] is not None and result["continuity_ratio"] > 1:
        raise ValueError("continuity_ratio 0–1 aralığında olmalı")
    result["wall_time_s"] = number(metrics["wall_seconds"], "wall_seconds")
    for kind in LATENCIES:
        obj = metrics[kind + "_latency_ms"]
        if obj is not None and not isinstance(obj, dict):
            raise ValueError(f"{kind}: gecikme nesnesi veya null gerekli")
        for stat in STATS:
            value = obj[stat] if obj is not None else None
            key = f"{kind}_latency_{stat}_ms"
            result[key] = None if value is None else number(value, key)
    return result


def analyze_run(folder, scenario, mode, seed, sim):
    meta = read_json(folder / "run_meta.json")
    metrics = read_json(folder / "system_metrics.json")
    for doc in (meta, metrics):
        if (doc["scenario"], doc["mode"], doc["seed"]) != (scenario, mode, seed):
            raise ValueError("Dizin ve JSON deney kimlikleri uyuşmuyor")
    run_id = meta["run_id"]
    start = number(meta["start_epoch_ms"], "start_epoch_ms", integer=True)
    if run_id != metrics["run_id"] or run_id != f"{scenario}_{mode}_s{seed}_{start}":
        raise ValueError("run_id, başlangıç zamanı veya deney kimliği uyuşmuyor")
    if number(meta["end_epoch_ms"], "end_epoch_ms", integer=True) < start:
        raise ValueError("Geçersiz deney zamanları")
    dt = number(meta["step_length"], "step_length")
    steps = number(meta["steps"], "steps", integer=True)
    if not dt or dt != sim["step_length"] or number(meta["duration"], "duration") != sim["duration"]:
        raise ValueError("Süre veya adım settings.yaml ile uyuşmuyor")
    if meta["records_sent"] != metrics["records_sent"] or meta["wall_seconds"] != metrics["wall_seconds"]:
        raise ValueError("Bridge ve sistem sayaçları uyuşmuyor")
    route = sim["route_file"].format(scenario=scenario, seed=seed)
    if Path(meta["route_file"]) != Path(route):
        raise ValueError("Rota dosyası deneyle uyuşmuyor")
    planned = None
    if (ROOT / route).is_file():
        routes = ET.parse(ROOT / route).getroot()
        if routes.tag == "routes" and not any(routes.findall(k) for k in ("flow", "trip", "include")):
            planned = len(routes.findall("vehicle"))

    row = dict(scenario=scenario, mode=mode, seed=seed, run_id=run_id, planned_count=planned)
    row.update(analyze_tripinfo(folder / "tripinfo.xml"))
    row.update(analyze_summary(folder / "summary.xml", dt))
    if not math.isclose(row["elapsed_s"], steps * dt):
        raise ValueError("summary adım sayısı run_meta ile uyuşmuyor")
    row.update(analyze_queue(folder / "queue.xml", dt, steps))
    row.update(system_values(metrics))
    warnings = []
    if row["completed_count"] != row["arrived_count"]:
        warnings.append("tripinfo tamamlanan ve summary arrived farklı")
    if row["completed_count"] + row["unfinished_count"] != row["inserted_count"]:
        warnings.append("kalkmış tripinfo sayısı ve inserted farklı")
    if row["unfinished_count"] != row["running_count"]:
        warnings.append("tamamlanmayan ve çalışan sayıları farklı (ağdan çıkarılma olası)")
    if row["arrived_count"] + row["running_count"] != row["inserted_count"]:
        warnings.append("summary arrived + running ile inserted farklı")
    if planned is None or planned != row["inserted_count"] + row["pending_count"]:
        warnings.append("planlanan toplam doğrulanamadı veya eklenen + bekleyen ile farklı")
    if not math.isclose(row["elapsed_s"], sim["duration"]):
        warnings.append("gerçekleşen süre yapılandırılan süreden farklı")
    return row, warnings


def compare_runs(rows, scenarios, seeds):
    """Her metrikte yalnızca iki tarafı da ölçülmüş seed'leri kullan."""
    index = {(r["scenario"], r["mode"], r["seed"]): r for r in rows}
    comparisons = []
    for scenario in scenarios:
        for metric in rows[0]:
            if metric in IDENTITY:
                continue
            fixed, adaptive, paired = [], [], []
            for seed in seeds:
                f, a = [index.get((scenario, mode, seed), {}).get(metric)
                        for mode in ("fixed", "adaptive")]
                if f is not None and a is not None:
                    fixed.append(f)
                    adaptive.append(a)
                    paired.append(str(seed))
            fm, am = average(fixed), average(adaptive)
            delta = am - fm if paired else None
            change = 100 * delta / fm if fm else None
            improvement = None
            if change is not None:
                if metric in LOWER:
                    improvement = -change
                elif metric in HIGHER:
                    improvement = change
            comparisons.append(dict(
                scenario=scenario, metric=metric, pair_count=len(paired),
                paired_seeds=";".join(paired), fixed_mean=fm, adaptive_mean=am,
                fixed_stddev=stdev(fixed) if len(paired) > 1 else None,
                adaptive_stddev=stdev(adaptive) if len(paired) > 1 else None,
                delta=delta, absolute_change=abs(delta) if paired else None,
                change_pct=change, improvement_pct=improvement,
            ))
    return comparisons


def csv_text(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


LABELS = {
    "completed_count": "Tamamlanan araç", "unfinished_count": "Tamamlanmayan araç",
    "pending_count": "Giriş bekleyen araç", "completion_pct": "Tamamlanma (%)",
    "completed_per_hour": "Tamamlanan araç/saat",
    "mean_duration_s": "Yolculuk (s)", "mean_wait_s": "Bekleme (s)",
    "mean_time_loss_s": "Zaman kaybı (s)", "mean_depart_delay_s": "Kalkış gecikmesi (s)",
    "median_duration_s": "Medyan yolculuk (s)", "p95_duration_s": "Yolculuk p95 (s)",
    "p95_wait_s": "Bekleme p95 (s)", "mean_speed_kmh": "Ortalama hız (km/sa)",
    "mean_stops": "Araç başına duruş", "mean_network_queue_m": "Ortalama ağ kuyruğu (m)",
    "max_network_queue_m": "En yüksek ağ kuyruğu (m)", "max_lane_queue_m": "En uzun şerit kuyruğu (m)",
    "teleport_count": "Teleport", "collision_count": "Çarpışma",
    "records_sent_count": "Gönderilen kayıt", "records_stored_count": "Kaydedilen kayıt",
    "records_per_sec": "ClickHouse kayıt/sn", "indicator_windows_count": "Gösterge penceresi",
    "max_gap_ms": "En uzun üretim aralığı (ms)", "continuity_ratio": "Süreklilik (0–1)",
    "switches_count": "Uygulanan değişiklik", "wall_time_s": "Duvar saati süresi (s)",
}


def fmt(x):
    if x is None:
        return "—"
    return f"{x:.4f}".rstrip("0").rstrip(".").replace(".", ",")


def markdown(rows, comparisons, scenarios, issues, warnings):
    status = "Kısmi" if issues else "Tam"
    seeds = ", ".join(map(str, sorted({r["seed"] for r in rows})))
    lines = [f"# {status} deney karşılaştırması", "",
             f"{len(rows)} deney analiz edildi. Kullanılan seed değerleri {seeds}.", ""]
    for heading, notes in (("Eksik veya geçersiz deneyler", issues), ("Tutarlılık uyarıları", warnings)):
        if notes:
            lines.extend([f"## {heading}", "", *("- " + note for note in notes), ""])
    for scenario in scenarios:
        lines.extend([f"## {scenario}", "",
                      "| Ölçüm | Seed | Çift | Fixed | Adaptive | Fark | İyileşme (%) |",
                      "|---|---|---:|---:|---:|---:|---:|"])
        for item in comparisons:
            key = item["metric"]
            if item["scenario"] != scenario or key not in LABELS:
                continue
            values = " | ".join(fmt(item[k]) for k in
                                ("fixed_mean", "adaptive_mean", "delta", "improvement_pct"))
            lines.append(f"| {LABELS[key]} | {item['paired_seeds'] or '—'} | {item['pair_count']} | {values} |")
        lines.extend(["", "### Deney bazında gecikme (ms)", "",
                      "| Mod | Seed | Ölçüm | Ortalama | p50 | p95 | En yüksek |",
                      "|---|---:|---|---:|---:|---:|---:|"])
        for row in rows:
            if row["scenario"] != scenario:
                continue
            for kind, name in zip(LATENCIES, ("Uçtan uca", "Kontrol", "Akış", "Karar")):
                vals = " | ".join(fmt(row[f"{kind}_latency_{stat}_ms"]) for stat in STATS)
                lines.append(f"| {row['mode']} | {row['seed']} | {name} | {vals} |")
        lines.append("")
    lines.extend([
        "## Yöntem ve sınırlar", "",
        "- Her ölçüm için aynı senaryo ve seed ile eşleşen koşular eşit ağırlıklıdır. "
        "Fark adaptive − fixed, yüzde değişim 100 × fark / fixed. Azalması istenenlerde "
        "işaret ters çevrilir. Negatif iyileşme kötüleşmedir. Sistem ölçümlerine yön atanmaz.",
        "- Çizgi eksik veya tanımsız değerdir. Fixed sıfırsa yüzde, iki çiftten azsa "
        "örneklem standart sapması hesaplanmaz. Az sayıda seed istatistiksel üstünlük göstermez.",
        "- Yolculuk süreleri, bekleme, kayıp ve kalkış gecikmesi yalnızca varan araçlara aittir. "
        "Deney sonunda süren yolculukların dışlanması ortalamaları etkileyebilir. "
        "Yüzdelikler sıralı dizide (n−1)×p konumunda doğrusal interpolasyonla hesaplanır. "
        "Seed p95 ortalaması tüm araçların ortak p95 değeri değildir.",
        "- Tamamlanma yüzdesi 100 × arrived / inserted. Saatlik çıkış için arrived, "
        "gerçek simülasyon süresinin saat cinsinden değerine bölünür. Plan sayısı mevcut rota "
        "dosyasından gelir. Rota dosyası deneyden sonra değiştirilmiş olabilir.",
        "- Her adımda tüm şeritlerin queueing_length değerleri metre cinsinden toplanır. "
        "Ortalama bu toplamların boş adımlar dahil adım sayısına bölümüdür. "
        "Ağ tepe değeri ve tek şerit tepe değeri ayrıdır. Bunlar duran araç sayısı değildir.",
        "- Süreklilik ClickHouse'a ulaşan benzersiz adımların beklenen yayın adımlarına oranıdır. "
        "Kayıt hızı ilk ve son ClickHouse yazımı arasındaki ortalamadır. Gecikmeler kaynak "
        "JSON özetleridir. Aksiyon gecikmeleri yalnızca uygulanmış komutları kapsar.",
    ])
    return "\n".join(lines) + "\n"


def write_outputs(source, output, files):
    if output == source or source in output.parents:
        raise ValueError("Çıktı dizini ham veri dizininin içinde olamaz")
    output.mkdir(parents=True, exist_ok=True)
    for name in files:
        target = output / name
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f"Güvenli olmayan çıktı yolu: {target}")
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        for name, text in files.items():
            (Path(tmp) / name).write_bytes(text.encode("utf-8"))
        for name in files:
            (Path(tmp) / name).replace(output / name)


def analyze(source, output, settings, allow_partial=False):
    exp = settings["experiment"]
    scenarios, seeds = exp["scenarios"], exp["seeds"]
    if set(exp["modes"]) != {"fixed", "adaptive"}:
        raise ValueError("fixed ve adaptive modları gerekli")
    rows, issues, warnings = [], [], []
    for scenario, mode, seed in itertools.product(scenarios, exp["modes"], seeds):
        key = f"{scenario}/{mode}/seed_{seed}"
        folder = source / key
        if not folder.is_dir():
            issues.append(f"{key} eksik")
            continue
        try:
            row, notes = analyze_run(folder, scenario, mode, seed, settings["simulation"])
        except FileNotFoundError as exc:
            issues.append(f"{key} geçersiz ({Path(exc.filename).name} eksik)")
            continue
        except (ValueError, KeyError, TypeError, ET.ParseError, OSError, OverflowError) as exc:
            issues.append(f"{key} geçersiz ({exc})")
            continue
        rows.append(row)
        warnings.extend(f"{key} — {note}" for note in notes)
    for note in issues + warnings:
        print(note, file=sys.stderr)
    if not rows or (issues and not allow_partial):
        raise ValueError("Deney matrisi eksik veya geçersiz. Çıktı yazılmadı.")
    comparisons = compare_runs(rows, scenarios, seeds)
    write_outputs(source.resolve(), output.resolve(), {
        "metrics_by_run.csv": csv_text(rows),
        "comparison.csv": csv_text(comparisons),
        "comparison.md": markdown(rows, comparisons, scenarios, issues, warnings),
    })
    print(f"{len(rows)} deney analiz edildi. Eksik veya geçersiz deney sayısı {len(issues)}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, help="Ham deney dizini (results/raw)")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/summary",
                        help="Rapor dizini (results/summary)")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Eksik ve geçersiz deneyleri raporlayıp geçerli olanları işle")
    args = parser.parse_args()
    try:
        settings = yaml.safe_load(SETTINGS.read_bytes())
        source = args.input_dir or ROOT / settings["experiment"]["output_dir"]
        analyze(source, args.output_dir, settings, args.allow_partial)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
