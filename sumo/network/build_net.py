"""OpenStreetMap verisini netconvert ile SUMO yol ağına dönüştürür."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

NETWORK_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = NETWORK_DIR / "bagdat.osm.xml"
DEFAULT_OUTPUT = NETWORK_DIR / "bagdat.net.xml"


def find_netconvert() -> str:
    directories = [sysconfig.get_path("scripts")]
    if home := os.environ.get("SUMO_HOME"):
        directories.append(str(Path(home) / "bin"))
    for directory in [*directories, None]:
        if executable := shutil.which("netconvert", path=directory):
            return executable
    raise FileNotFoundError(
        "netconvert bulunamadı. Python ortamını, SUMO_HOME/bin ve PATH'i kontrol edin."
    )


def build_network(source: Path, output: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"OSM dosyası bulunamadı: {source}")
    if output in (source, DEFAULT_INPUT) or (
        output.exists() and output.samefile(source)
    ):
        raise ValueError("Çıktı yolu kaynak OSM dosyasıyla aynı olamaz.")

    executable = find_netconvert()
    output.parent.mkdir(parents=True, exist_ok=True)
    # Başarısız dönüşümlerde önceki ağı olduğu gibi bırak.
    with TemporaryDirectory(dir=output.parent) as directory:
        temporary = Path(directory) / output.name
        subprocess.run(
            [
                executable,
                "--osm-files", str(source),
                "--output-file", str(temporary),
                "--output.street-names",
                "--osm.lane-access",
                "--osm.turn-lanes",
                "--tls.guess-signals", "true",
                "--tls.guess-signals.dist", "30",
                "--tls.join", "true",
                "--tls.join-dist", "30",
                "--junctions.join", "true",
                "--tls.discard-simple", "true",
                "--tls.default-type", "static",
            ],
            check=True,
        )
        if not temporary.is_file() or not temporary.stat().st_size:
            raise OSError("netconvert geçerli bir çıktı dosyası üretmedi.")
        temporary.replace(output)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument("-i", "--input", type=Path, default=DEFAULT_INPUT, help="OSM XML girdisi")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="SUMO ağ çıktısı")
    args = parser.parse_args()
    try:
        output = args.output.resolve()
        build_network(args.input.resolve(), output)
    except subprocess.CalledProcessError as exc:
        print(f"netconvert dönüşümü başarısız (çıkış kodu {exc.returncode}).", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    print(f"SUMO yol ağı oluşturuldu: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
