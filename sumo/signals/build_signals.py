"""SUMO ağındaki sabit programlardan kavşaklara özel sinyal planları üretir."""

import argparse
from copy import deepcopy
from decimal import Decimal, DecimalException, Inexact, localcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import yaml


ROOT = Path(__file__).resolve().parents[2]
NET = ROOT / "sumo/network/bagdat.net.xml"
SETTINGS = ROOT / "config/settings.yaml"
OUTPUT = ROOT / "sumo/signals/bagdat.add.xml"


def read_targets(path):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    items = data.get("intersections") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise ValueError("YAML içinde dolu bir intersections listesi gerekli.")

    targets = {}
    for item in items:
        tls = item.get("tls_id") if isinstance(item, dict) else None
        if type(tls) not in (str, int) or not str(tls).strip():
            raise ValueError("Eksik veya geçersiz tls_id.")
        tls = str(tls)
        if tls in targets:
            raise ValueError(f"Tekrarlanan TLS kimliği: {tls}")
        directions = {}
        for key in ("main_edges", "side_edges"):
            edges = item.get(key)
            if not isinstance(edges, list) or not edges:
                raise ValueError(f"{tls}: {key} boş veya eksik.")
            for edge in edges:
                if type(edge) not in (str, int) or not str(edge).strip():
                    raise ValueError(f"{tls}: geçersiz {key} kaydı.")
                if str(edge) in directions:
                    raise ValueError(f"{tls}: tekrarlanan veya belirsiz edge: {edge}")
                directions[str(edge)] = key
        targets[tls] = directions
    return targets


def green_phases(tls, directions, links, states):
    # State içindeki konumu XML sırası değil, linkIndex belirler.
    indices = {}
    for link in links:
        edge = link.get("from")
        if edge not in directions:
            raise ValueError(f"{tls}: YAML içinde sınıflandırılmamış giriş: {edge}")
        index = int(link.get("linkIndex", "-1"))
        if index in indices and indices[index] != directions[edge]:
            raise ValueError(f"{tls}: linkIndex {index} iki farklı yöne ait.")
        indices[index] = directions[edge]
    missing = directions.keys() - {link.get("from") for link in links}
    if missing:
        raise ValueError(f"{tls}: TLS kontrolünde bulunmayan girişler: {sorted(missing)}")
    if set(indices) != set(range(len(indices))) or any(
        len(state) != len(indices) for state in states
    ):
        raise ValueError(f"{tls}: state uzunluğu ve linkIndex değerleri uyuşmuyor.")

    # Sürekli yeşil dönüşler, hangi yaklaşımın yeşil aldığını belirlemez.
    variable = {i for i in indices if not all(s[i] in "Gg" for s in states)}
    phases = {}
    for n, state in enumerate(states):
        if set(state) - set("GgYyrR"):
            raise ValueError(f"{tls}: desteklenmeyen sinyal durumu: {state}")
        if "y" in state.lower():
            continue
        active = {indices[i] for i in variable if state[i] in "Gg"}
        if not active:
            continue
        if len(active) != 1 or active.intersection(phases):
            raise ValueError(f"{tls}: {n + 1}. fazda ana/yan yol ayrımı belirsiz.")
        phases[active.pop()] = n
    if len(phases) != 2:
        raise ValueError(f"{tls}: ana ve yan yol için ayrı yeşil fazlar bulunamadı.")
    return phases["main_edges"], phases["side_edges"]


def durations(phases, tls):
    values = [Decimal(p.get("duration", "NaN")) for p in phases]
    if any(not v.is_finite() or v <= 0 for v in values):
        raise ValueError(f"{tls}: faz süreleri pozitif ve sonlu olmalı.")
    return values


def build_programs(net, targets, shift):
    if net.tag != "net":
        raise ValueError("Kaynak XML kökü net olmalı.")
    if not shift.is_finite() or shift < 0:
        raise ValueError("--green-shift sonlu ve negatif olmayan bir sayı olmalı.")
    result = ET.Element("additional", {
        "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
        "xsi:noNamespaceSchemaLocation": "http://sumo.dlr.de/xsd/additional_file.xsd",
    })
    result.append(ET.Comment(
        " Actuator fazı koruyabilmek için aynı faz sırası ve state dizilerini gerektirir. "
    ))
    for tls, directions in targets.items():
        sources = [t for t in net.findall("tlLogic")
                   if t.get("id") == tls and t.get("programID") == "0"]
        if len(sources) != 1 or sources[0].get("type") != "static":
            raise ValueError(f"{tls}: tam bir adet statik programID=0 gerekli.")
        source = sources[0]
        links = [c for c in net.findall("connection") if c.get("tl") == tls]
        phases = source.findall("phase")
        states = [p.get("state", "") for p in phases]
        original = durations(phases, tls)
        main, side = green_phases(tls, directions, links, states)
        if shift >= min(original[main], original[side]):
            raise ValueError(f"{tls}: --green-shift yeşil sürelerden küçük olmalı.")

        # SUMO son yüklenen programı etkinleştirir.
        for name, delta in (("main_priority", shift), ("side_priority", -shift),
                            ("fixed", Decimal(0))):
            program = deepcopy(source)
            program.set("programID", name)
            new = program.findall("phase")
            if delta:
                new[main].set("duration", str(original[main] + delta))
                new[side].set("duration", str(original[side] - delta))
            values = durations(new, tls)
            if [p.get("state") for p in new] != states:
                raise ValueError(f"{tls}/{name}: faz sayısı, sırası veya state değişti.")
            if any(values[i] != original[i] for i in range(len(states))
                   if i not in (main, side)):
                raise ValueError(f"{tls}/{name}: geçiş süresi değişti.")
            if sum(values) != sum(original):
                raise ValueError(f"{tls}/{name}: çevrim süresi değişti.")
            result.append(program)
    return result


def generate(net, settings, output, shift):
    output = output.resolve()
    for path in (net, settings):
        if not path.is_file():
            raise FileNotFoundError(f"Kaynak dosya bulunamadı: {path}")
        if output == path.resolve() or (output.exists() and output.samefile(path)):
            raise ValueError(f"Çıktı kaynak dosyayla aynı olamaz: {path}")
    with localcontext() as ctx:
        ctx.traps[Inexact] = True
        root = build_programs(ET.parse(net).getroot(), read_targets(settings), shift)
    ET.indent(root, space="    ")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as directory:
        temp = Path(directory) / "signals.add.xml"
        temp.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n")
        ET.parse(temp)
        temp.replace(output)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument("--net", type=Path, default=NET, help="SUMO ağı")
    parser.add_argument("--settings", type=Path, default=SETTINGS, help="Kavşak YAML dosyası")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="Additional XML çıktısı")
    parser.add_argument("--green-shift", default="5", help="Aktarılacak yeşil süre (s)")
    args = parser.parse_args()
    try:
        shift = Decimal(args.green_shift)
        generate(args.net, args.settings, args.output, shift)
    except DecimalException:
        parser.error("Geçersiz veya aşırı hassas --green-shift ya da faz süresi.")
    except (OSError, ValueError, ET.ParseError, yaml.YAMLError) as exc:
        parser.error(str(exc))
    print(f"Sinyal programları oluşturuldu: {args.output}")


if __name__ == "__main__":
    main()
