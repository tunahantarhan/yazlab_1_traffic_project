import time

from sumolib import checkBinary

from config import resolve_path


def route_file(sim, scenario, seed):
    # rota dosyası senaryo ve seed'e göre seçilir, iki kontrol modunda aynı dosya kullanılır
    return resolve_path(sim["route_file"].format(scenario=scenario, seed=seed))


def build_command(sim, scenario, seed, out_dir, gui=False):
    sumocfg = resolve_path(sim["sumocfg"])
    routes = route_file(sim, scenario, seed)
    for path in (sumocfg, routes):
        if not path.exists():
            raise FileNotFoundError(f"simülasyon dosyası bulunamadı: {path}")
    return [
        checkBinary("sumo-gui" if gui else "sumo"),
        "-c", str(sumocfg),
        "--route-files", str(routes),
        "--seed", str(seed),
        "--step-length", str(sim["step_length"]),
        "--end", str(sim["duration"]),
        # trafik metrikleri deney sonrası bu dosyalardan hesaplanır
        "--tripinfo-output", str(out_dir / "tripinfo.xml"),
        # süre dolduğunda ağda kalan araçlar da tripinfo'ya yazılır
        "--tripinfo-output.write-unfinished", "true",
        "--summary-output", str(out_dir / "summary.xml"),
        "--queue-output", str(out_dir / "queue.xml"),
        "--no-step-log", "true",
        "--duration-log.statistics", "true",
    ]


class Pacer:
    # sim zamanı duvar saatine speed_factor oranında bağlanır, 0 verilirse beklenmez
    def __init__(self, step_length, speed_factor):
        self.step_wall = step_length / speed_factor if speed_factor > 0 else 0
        self.next_tick = time.perf_counter()
        self.lag_steps = 0

    def wait(self):
        if not self.step_wall:
            return
        self.next_tick += self.step_wall
        delay = self.next_tick - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        else:
            # adım süreye yetişemediyse geride kalınan adımlar sayılır
            self.lag_steps += 1
