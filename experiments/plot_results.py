"""Ş5.1 CSV çıktılarından çevrimdışı karşılaştırma grafikleri üret."""
import argparse
import csv
from itertools import product
import math
from pathlib import Path
from statistics import mean, stdev
import sys
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

if __package__:
    from . import analyze_results as analysis
else:
    import analyze_results as analysis


ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = {"normal": "Normal trafik", "main_surge": "Ana yol trafik artışı",
             "side_inflow": "Yan yol trafik artışı"}
COLORS = {"fixed": "#3979C5", "adaptive": "#E58B35"}
SEEDS = (11, 22, 33)
INK = "#20334A"
METRICS = """
planned_count tripinfo_count completed_count unfinished_count undeparted_tripinfo_count
mean_duration_s mean_wait_s mean_time_loss_s mean_depart_delay_s median_duration_s
p95_duration_s p95_wait_s mean_speed_kmh mean_stops inserted_count arrived_count
running_count pending_count
teleport_count collision_count last_step_time_s elapsed_s completion_pct completed_per_hour
mean_network_queue_m max_network_queue_m max_lane_queue_m records_sent_count
records_stored_count indicator_windows_count switches_count records_per_sec max_gap_ms
continuity_ratio wall_time_s
""".split() + [f"{group}_latency_{stat}_ms" for group in analysis.LATENCIES for stat in analysis.STATS]
PAIR_FIELDS = """pair_count paired_seeds fixed_mean adaptive_mean fixed_stddev adaptive_stddev
delta absolute_change change_pct improvement_pct""".split()
DONE = "Yalnızca tamamlanan yolculuklar."
QUEUE = "Her adımda ağdaki şeritlerin kuyruk uzunlukları metre cinsinden toplanır."
CHARTS = [
    ("01_mean_travel_time", "mean_duration_s", "Ortalama yolculuk süresi", "saniye", DONE),
    ("02_mean_waiting_time", "mean_wait_s", "Ortalama bekleme süresi", "saniye", DONE),
    ("03_mean_time_loss", "mean_time_loss_s", "Ortalama zaman kaybı", "saniye", DONE),
    ("04_completed_trips", "completed_count", "Tamamlanan yolculuklar", "araç", "Hedefine ulaşan araçlar."),
    ("05_unfinished_trips", "unfinished_count", "Tamamlanamayan yolculuklar", "araç",
     "Yola çıkmış ancak varmamış araçlar. Simülasyona girmeyi bekleyenler hariç."),
    ("06_mean_network_queue", "mean_network_queue_m", "Ortalama ağ kuyruğu", "metre", QUEUE),
    ("07_max_network_queue", "max_network_queue_m", "Maksimum ağ kuyruğu", "metre", QUEUE),
    ("09_records_per_second", "records_per_sec", "ClickHouse kayıt hızı", "kayıt/sn",
     "Her deneyde ilk ve son ClickHouse yazımı arasındaki ortalama kayıt hızı."),
    ("10_data_continuity", "continuity_ratio", "Veri sürekliliği", "%",
     "Beklenen yayın adımlarının ClickHouse’a ulaşan yüzdesi."),
    ("11_signal_switches", "switches_count", "Uygulanan sinyal programı değişiklikleri", "değişiklik",
     "Deney başına uygulanan değişiklik sayısı. Yüksek değer tek başına başarı göstermez."),
]


def records(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(columns) or set(fields) != set(columns):
            raise ValueError(f"{path.name}: beklenmeyen veya yinelenen sütun. Eksik: {set(columns)-set(fields)}")
        for row in reader:
            where = f"{path.name}, satır {reader.line_num}"
            if None in row or None in row.values():
                raise ValueError(f"{where}: sütun sayısı hatalı")
            yield where, {k: v.strip() for k, v in row.items()}


def number(value, label, signed=False):
    if not value:
        return None
    return analysis.number(value, label, minimum=-math.inf if signed else 0)


def load(source, partial):
    expected = set(product(SCENARIOS, COLORS, SEEDS))
    runs, ids = {}, set()
    for where, row in records(source / "metrics_by_run.csv", [*analysis.IDENTITY, *METRICS]):
        row["seed"] = analysis.number(row["seed"], where + " seed", integer=True)
        key = row["scenario"], row["mode"], row["seed"]
        if key not in expected or key in runs or not row["run_id"] or row["run_id"] in ids:
            raise ValueError(f"{where}: geçersiz veya tekrarlı deney {key}, {row['run_id']}")
        ids.add(row["run_id"])
        for field in METRICS:
            value = number(row[field], f"{where} {field}")
            if value is not None and ((field.endswith("_count") and not value.is_integer())
                                      or (field == "continuity_ratio" and value > 1)):
                raise ValueError(f"{where}: geçersiz {field}")
            row[field] = value
        runs[key] = row
    if not runs:
        raise ValueError("Geçerli deney yok")
    if not partial and expected.difference(runs):
        raise ValueError(f"Eksik deneyler: {sorted(expected.difference(runs))}. Kısmi analiz için --allow-partial")

    # Yeniden hesaplanan değerler yalnızca doğrulama içindir. Grafikler CSV'yi kullanır.
    checks = {(r["scenario"], r["metric"]): r
              for r in analysis.compare_runs(list(runs.values()), SCENARIOS, SEEDS)}
    pairs = {}
    for where, row in records(source / "comparison.csv", ["scenario", "metric", *PAIR_FIELDS]):
        key = row["scenario"], row["metric"]
        if key not in checks:
            raise ValueError(f"{where}: bilinmeyen veya tekrarlı karşılaştırma {key}")
        check = checks.pop(key)
        for field in PAIR_FIELDS:
            value = row[field]
            if field != "paired_seeds":
                value = number(value, f"{where} {field}", field in ("delta", "change_pct", "improvement_pct"))
            ref = check[field]
            if value != ref and not (isinstance(value, float) and isinstance(ref, (int, float))
                                     and math.isclose(value, ref, rel_tol=1e-10, abs_tol=1e-12)):
                raise ValueError(f"{where}: {key} {field} uyuşmuyor ({value} yerine {ref} bekleniyor)")
            row[field] = value
        pairs[key] = row
    if checks:
        raise ValueError(f"Eksik karşılaştırma: {next(iter(checks))}")
    return runs, pairs


def fmt(value):
    if value == 0:
        return "0"
    if abs(value) < .01 or abs(value) >= 1e6:
        return f"{value:.2g}".replace(".", ",")
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def page(title, note, count, height=6, width=12):
    fig = plt.figure(figsize=(width, height), facecolor="white")
    scope = "TAM MATRİS" if count == 18 else "KISMİ MATRİS"
    fig.text(.055, 1-.33/height, f"BAĞDAT CADDESİ     /     {scope}    •    {count}/18 deney",
             color="#356889", size=10, weight="bold")
    fig.text(.055, 1-.75/height, title, size=19, weight="bold")
    fig.text(.055, 1-1.06/height, note, size=11, color="#50647A")
    return fig


def observations(runs, scenario, mode, metric):
    values = [runs.get((scenario, mode, seed), {}).get(metric) for seed in SEEDS]
    data = [v for v in values if v is not None]
    return (mean(data) if data else None, stdev(data) if len(data) > 1 else None, len(data))


def bars(ax, runs, pairs, metric, unit, policy="paired"):
    scale = 100 if metric == "continuity_ratio" else 1
    modes = ["adaptive"] if policy == "adaptive" else list(COLORS)
    ticks = []
    for i, (scenario, label) in enumerate(SCENARIOS.items()):
        p = pairs[scenario, metric]
        solo = policy == "adaptive" or (policy == "fallback" and not p["pair_count"])
        counts = []
        for j, mode in enumerate(modes):
            if solo:
                value, sd, n = observations(runs, scenario, mode, metric)
                if n:
                    counts.append(f"{mode.capitalize()} n={n}")
            else:
                value, sd = p[mode + "_mean"], p[mode + "_stddev"]
            if value is None:
                continue
            x = i if len(modes) == 1 else i + (j - .5) * .36
            y = value * scale
            ax.bar(x, y, width=.32, color=COLORS[mode], zorder=2,
                   hatch="//" if solo and policy == "fallback" else None, edgecolor="white")
            top = y
            if sd is not None:
                top += sd * scale
                ax.errorbar(x, y, yerr=sd * scale, fmt="none", color=INK, capsize=4, lw=1.2, zorder=3)
            ax.annotate(fmt(y), (x, top), xytext=(0, 6), textcoords="offset points",
                        ha="center", weight="bold", fontsize=9)
        detail = " · ".join(counts) if solo else p["paired_seeds"].replace(";", ", ")
        if detail and not solo:
            detail = "Seed " + detail
        if not detail:
            detail = "Veri yok"
        ticks.append(label + "\n" + detail)
    ax.set_xticks(range(3), ticks, fontsize=9)
    ax.set_xlim(-.54, 2.54)
    low, high = ax.dataLim.intervaly
    ax.set_ylim(min(0, low * 1.05), high * 1.32 if high > 0 else 1)
    ax.set_ylabel(unit)
    ax.grid(axis="y", color="#DFE6EE")
    ax.axhline(0, color="#93A5B8", lw=1)
    ax.tick_params(length=0, pad=7)
    for spine in ax.spines.values():
        spine.set_visible(False)


def footer(fig, adaptive=False, fallback=False):
    modes = ["adaptive"] if adaptive else COLORS
    handles = [matplotlib.patches.Patch(color=COLORS[m], label=m.capitalize()) for m in modes]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(.048, .012), ncol=2, frameon=False)
    note = "Hata çubukları ±1 örneklem standart sapmasıdır (n ≥ 2)."
    if fallback:
        note += "   Taralı sütunlar eşleşmemiştir."
    fig.text(.96, .04, note, ha="right", size=9, color="#50647A")


def improvement(pairs, count):
    fig = page("Adaptive ile trafik performansındaki iyileşme",
               "Fixed değerine göre değişim (%)  •  Yeşil iyileşme, kırmızı kötüleşme, gri değişim yok.",
               count, 9, 14)
    labels = ["Yolculuk süresi", "Bekleme süresi", "Zaman kaybı", "Ortalama hız", "Duruş sayısı",
              "Tamamlanan yolculuk", "Tamamlanamayan yolculuk", "Ortalama ağ kuyruğu",
              "Maksimum ağ kuyruğu"]
    metrics = [c[1] for c in CHARTS[:3]] + ["mean_speed_kmh", "mean_stops"] + [c[1] for c in CHARTS[3:7]]
    limit = max(abs(pairs[s, m]["improvement_pct"] or 0) for s in SCENARIOS for m in metrics) or 1
    for i, (scenario, name) in enumerate(SCENARIOS.items()):
        ax = fig.add_axes([.205 + i*.263, .14, .247, .62])
        ax.set_title(name, weight="bold", pad=12)
        ax.axvline(0, color="#899AAE")
        for j, metric in enumerate(metrics):
            pair = pairs[scenario, metric]
            v = pair["improvement_pct"]
            if v is None:
                ax.text(0, j, "Veri yok" if not pair["pair_count"] else "N/A", ha="center",
                        va="center", color="#526479", backgroundcolor="white")
                continue
            color = "#14785C" if v > 0 else "#BD394A" if v < 0 else "#64748B"
            ax.barh(j, v, height=.42, color=color)
            if not v:
                ax.plot(0, j, "o", color=color)
            ax.annotate(fmt(v), (v, j), xytext=(5 if v >= 0 else -5, 0), textcoords="offset points",
                        ha="left" if v >= 0 else "right", va="center", color=color, weight="bold")
            ax.text(0, j+.33, "Seed " + pair["paired_seeds"].replace(";", ", "), ha="center",
                    va="center", size=8, color="#526479", backgroundcolor="white")
        ax.set(xlim=(-limit*1.85, limit*1.85), ylim=(len(metrics) - .4, -.55))
        ax.set_yticks(range(len(metrics)), labels if not i else [])
        ax.set_xticks([])
        ax.tick_params(length=0, pad=10)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.text(.055, .05, "N/A = Fixed ortalaması sıfır.   Veri yok = eşleşmiş ölçüm yok.   "
             "Süreler yalnızca tamamlanan yolculukları kapsar.", color="#50647A")
    return fig


def latency(runs, pairs, adaptive):
    groups = (("e2e", "Uçtan uca"), ("control", "Kontrol")) if adaptive else (
        ("stream", "Akış işleme"), ("decision", "Karar"))
    title = "Adaptive kontrol ve uçtan uca gecikme" if adaptive else "Akış işleme ve karar gecikmesi"
    fig = page(title, "P95 sütunları, her seed için hesaplanan p95 değerlerinin ortalamasıdır.",
               len(runs), 10, 16)
    for i, (group, label) in enumerate(groups):
        for j, stat in enumerate(("mean", "p95")):
            ax = fig.add_axes([.065 + j*.49, .575 - i*.43, .415, .235])
            ax.set_title(label + ("  ·  Ortalama" if not j else "  ·  P95 ortalaması"), weight="bold")
            bars(ax, runs, pairs, f"{group}_latency_{stat}_ms", "ms",
                 "adaptive" if adaptive else "fallback")
    footer(fig, adaptive, not adaptive)
    return fig


def generate(source, output, dpi, partial):
    source, output = source.resolve(), output.resolve()
    raw = (ROOT / "results/raw").resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("Girdi ve çıktı dizinleri çakışıyor")
    if raw == output or raw in output.parents or any(
            (p / "run_meta.json").exists() or (p.name == "raw" and p.parent.name == "results")
            for p in (output, *output.parents)):
        raise ValueError("Ham deney dizinine grafik yazılamaz")
    runs, pairs = load(source, partial)
    output.mkdir(parents=True, exist_ok=True)
    names = [c[0] for c in CHARTS] + ["08_traffic_improvement", "12_control_and_e2e_latency",
                                     "13_stream_and_decision_latency"]
    targets = {name: output / (name + ".png") for name in names}
    for path in targets.values():
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Güvenli olmayan hedef: {path}")
    with TemporaryDirectory(dir=output) as tmp, plt.rc_context({
            "font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": INK,
            "xtick.color": INK, "ytick.color": INK, "axes.formatter.useoffset": False}):
        def save(fig, name):
            try:
                fig.savefig(Path(tmp) / targets[name].name, dpi=dpi)
            finally:
                plt.close(fig)

        for name, metric, title, unit, note in CHARTS:
            fig = page(title, note, len(runs))
            bars(fig.add_axes([.1, .215, .86, .55]), runs, pairs, metric, unit)
            footer(fig)
            save(fig, name)
        save(improvement(pairs, len(runs)), "08_traffic_improvement")
        save(latency(runs, pairs, True), "12_control_and_e2e_latency")
        save(latency(runs, pairs, False), "13_stream_and_decision_latency")
        for target in targets.values():
            (Path(tmp) / target.name).replace(target)
    print(f"{len(runs)}/18 deney, {len(targets)} grafik, {dpi} DPI: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "results/summary", help="Analiz CSV dizini")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/figures", help="PNG dizini")
    parser.add_argument("--dpi", type=int, default=300, help="Çözünürlük (varsayılan 300)")
    parser.add_argument("--allow-partial", action="store_true", help="Eksik deney matrisine izin ver")
    args = parser.parse_args()
    if args.dpi <= 0:
        parser.error("DPI pozitif olmalı")
    try:
        generate(args.input_dir, args.output_dir, args.dpi, args.allow_partial)
    except (ValueError, OSError, csv.Error, OverflowError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
