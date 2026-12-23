"""YAML talebinden senaryo ve seed bazında deterministik SUMO rotaları üretir."""

import argparse
import math
import random
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import sumolib
import yaml

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / "config/settings.yaml"
NET = ROOT / "sumo/network/bagdat.net.xml"
OUTPUT = ROOT / "sumo/routes"


def validate_settings(cfg):
    duration = cfg["simulation"]["duration"]
    if type(duration) is not int or duration <= 0:
        raise ValueError("simulation.duration pozitif tam sayı olmalı")
    demand = cfg["demand"]
    if demand["unit"] != "vehicles_per_hour":
        raise ValueError("Desteklenmeyen demand.unit")
    generation = demand["generation"]
    if generation["method"] != "uniform_seconds_fixed_count":
        raise ValueError("Desteklenmeyen üretim yöntemi")
    if generation["departLane"] != "best":
        raise ValueError("Bu üretim yöntemi departLane=best gerektirir")
    vehicle = demand["vehicle_type"]
    if vehicle["vClass"] != "passenger" or not vehicle["id"]:
        raise ValueError("Kimliği olan bir passenger araç tipi gerekli")

    names = cfg["experiment"]["scenarios"]
    seeds = cfg["experiment"]["seeds"]
    if not isinstance(names, list) or not names or any(
        not isinstance(s, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", s)
        or Path(s).is_reserved() for s in names
    ):
        raise ValueError("Geçersiz senaryo listesi veya dizin adı")
    if not isinstance(seeds, list) or not seeds or any(
        type(s) is not int or s < 0 for s in seeds
    ):
        raise ValueError("Seed listesi negatif olmayan tam sayılardan oluşmalı")
    if len(set(seeds)) != len(seeds) or len(set(map(str.lower, names))) != len(names):
        raise ValueError("Senaryo ve seed listelerinde tekrar olamaz")

    routes = demand["routes"]
    if not isinstance(routes, dict) or not routes:
        raise ValueError("demand.routes boş olamaz")
    for name, edges in routes.items():
        if not isinstance(name, str) or not name or not isinstance(edges, list) or not edges:
            raise ValueError(f"Geçersiz rota veya boş edge listesi: {name}")
    if set(demand["scenarios"]) != set(names):
        raise ValueError("demand.scenarios ve experiment.scenarios uyuşmuyor")
    for scenario, rates in demand["scenarios"].items():
        if not isinstance(rates, dict) or rates.keys() != routes.keys():
            raise ValueError(f"{scenario}: eksik veya tanımsız rota talebi")
        for name, rate in rates.items():
            if type(rate) not in (int, float) or not math.isfinite(rate) or rate < 0:
                raise ValueError(f"{scenario}/{name}: geçersiz talep {rate}")
    return [(s, seed) for s in names for seed in seeds]


def validate_routes(path, routes):
    if not path.is_file():
        raise ValueError(f"SUMO ağı bulunamadı: {path}")
    net = sumolib.net.readNet(str(path))
    for name, ids in routes.items():
        previous = None
        for edge_id in ids:
            if not isinstance(edge_id, str) or not net.hasEdge(edge_id):
                raise ValueError(f"{name}: ağda bulunmayan edge {edge_id}")
            edge = net.getEdge(edge_id)
            if not edge.allows("passenger"):
                raise ValueError(f"{name}: passenger erişimi yok: {edge_id}")
            if previous is not None:
                links = previous.getOutgoing().get(edge, [])
                if not any(c.allows("passenger") and c.getFromLane().allows("passenger")
                           and c.getToLane().allows("passenger") for c in links):
                    raise ValueError(
                        f"{name}: passenger bağlantısı yok: {previous.getID()} -> {edge_id}"
                    )
            previous = edge


def build_xml(cfg, scenario, seed):
    demand = cfg["demand"]
    duration = cfg["simulation"]["duration"]
    vehicle = demand["vehicle_type"]
    rates = demand["scenarios"][scenario]
    root = ET.Element("routes", {
        "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
        "xsi:noNamespaceSchemaLocation": "http://sumo.dlr.de/xsd/routes_file.xsd",
    })
    ET.SubElement(root, "vType", {k: str(v) for k, v in vehicle.items()})
    names = list(demand["routes"])
    departures = []
    for i, name in enumerate(names):
        edges = demand["routes"][name]
        ET.SubElement(root, "route", id=name, edges=" ".join(edges))
        rng = random.Random(seed * 100 + i)
        count = round(rates[name] * duration / 3600)
        departures.extend((rng.randrange(duration), i, j) for j in range(count))

    for depart, i, j in sorted(departures):
        name = names[i]
        ET.SubElement(root, "vehicle", id=f"{name}.{j}", type=vehicle["id"],
                      route=name, depart=str(depart), departLane=demand["generation"]["departLane"])
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def output_path(directory, scenario, seed):
    return directory / scenario / f"seed_{seed}.rou.xml"


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        temporary.write_bytes(data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def generate(args):
    cfg = yaml.safe_load(args.settings.read_text(encoding="utf-8"))
    pairs = validate_settings(cfg)
    if not args.all:
        if (args.scenario, args.seed) not in pairs:
            raise ValueError("Senaryo veya seed experiment listesinde yok")
        pairs = [(args.scenario, args.seed)]
    validate_routes(args.net, cfg["demand"]["routes"])

    directory = args.output_dir.resolve()
    sources = {args.settings.resolve(), args.net.resolve()}
    outputs = {}
    for scenario, seed in pairs:
        path = output_path(directory, scenario, seed)
        if path.is_symlink() or path.resolve() in sources or path.parent.resolve().parent != directory:
            raise ValueError(f"Güvenli olmayan çıktı yolu: {path}")
        data = build_xml(cfg, scenario, seed)
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"Farklı içerikli mevcut dosya korunuyor: {path}")
        outputs[path] = data

    for path, data in outputs.items():
        if not path.exists():
            write_atomic(path, data)
        print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Tüm senaryo ve seed çiftlerini üret")
    group.add_argument("--scenario", help="Tek senaryo adı")
    parser.add_argument("--seed", type=int, help="Tek senaryonun seed değeri")
    parser.add_argument("--settings", type=Path, default=SETTINGS, help="Talep YAML dosyası")
    parser.add_argument("--net", type=Path, default=NET, help="SUMO ağı")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT, help="Rota kök dizini")
    args = parser.parse_args()
    if args.all == (args.seed is not None):
        parser.error("--all tek başına veya --scenario ile --seed birlikte kullanılmalı")
    try:
        generate(args)
    except KeyError as exc:
        parser.error(f"Eksik alan: {exc}")
    except (OSError, ValueError, TypeError, OverflowError, yaml.YAMLError, ET.ParseError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
