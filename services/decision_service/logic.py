from dataclasses import dataclass, field

LOW, MEDIUM, HIGH = 0, 1, 2
LEVEL_NAMES = {LOW: "LOW", MEDIUM: "MEDIUM", HIGH: "HIGH"}
DIRECTIONS = ("main", "side")
METRICS = ("queue_length", "waiting_time")


@dataclass
class DecisionConfig:
    thresholds: dict
    consecutive_windows: int
    hysteresis: float
    min_control_interval: float
    programs: dict
    overrides: dict = field(default_factory=dict)

    @classmethod
    def from_settings(cls, settings):
        dec = settings["decision"]
        return cls(
            thresholds=dec["thresholds"],
            consecutive_windows=dec["consecutive_windows"],
            hysteresis=dec["hysteresis"],
            min_control_interval=dec["min_control_interval"],
            programs=settings["programs"],
            overrides=dec.get("overrides") or {},
        )

    def limits_for(self, intersection):
        # yön bazlı varsayılan eşiklerin üstüne kavşağa özel değerler yazılır
        custom = self.overrides.get(intersection) or {}
        limits = {}
        for direction in DIRECTIONS:
            limits[direction] = {}
            for metric in METRICS:
                merged = dict(self.thresholds[direction][metric])
                merged.update((custom.get(direction) or {}).get(metric) or {})
                if merged["medium"] >= merged["high"]:
                    raise ValueError(f"{intersection} {direction} {metric}: medium eşiği high'dan küçük olmalı")
                limits[direction][metric] = merged
        return limits


def metric_level(value, limits, current, hysteresis):
    # seviye yükselirken eşiğin kendisi, düşerken (1 - hysteresis) katı kullanılır
    for level, key in ((HIGH, "high"), (MEDIUM, "medium")):
        threshold = limits[key]
        if current >= level:
            threshold *= 1 - hysteresis
        if value >= threshold:
            return level
    return LOW


def pressure(queue, wait, limits):
    # eşit seviyede hangi yönün daha sıkışık olduğu kendi high eşiğine oranla bulunur
    return max(queue / limits["queue_length"]["high"], wait / limits["waiting_time"]["high"])


@dataclass
class IntersectionController:
    cfg: DecisionConfig
    intersection: str = ""
    apply_commands: bool = True
    main_level: int = LOW
    side_level: int = LOW
    active_program: str = ""
    candidate: str = ""
    consecutive: int = 0
    last_switch: float = field(default=float("-inf"))
    last_window_end: int = -1
    limits: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.active_program:
            self.active_program = self.cfg.programs["default"]
        self.limits = self.cfg.limits_for(self.intersection)

    def direction_level(self, direction, queue, wait, current):
        limits = self.limits[direction]
        return max(
            metric_level(queue, limits["queue_length"], current, self.cfg.hysteresis),
            metric_level(wait, limits["waiting_time"], current, self.cfg.hysteresis),
        )

    def target_program(self, ind):
        level = max(self.main_level, self.side_level)
        if level == LOW:
            return self.cfg.programs["default"]
        if level == MEDIUM:
            # ara seviyede plan değiştirilmez, salınım önlenir
            return self.active_program
        if self.main_level != self.side_level:
            return self.cfg.programs["main"] if self.main_level > self.side_level else self.cfg.programs["side"]
        main_p = pressure(ind["main_queue"], ind["main_wait"], self.limits["main"])
        side_p = pressure(ind["side_queue"], ind["side_wait"], self.limits["side"])
        return self.cfg.programs["main"] if main_p >= side_p else self.cfg.programs["side"]

    def evaluate(self, ind):
        # aynı ya da eski pencere tekrar gelirse işlenmez
        if ind["window_end"] <= self.last_window_end:
            return None, None
        self.last_window_end = ind["window_end"]

        self.main_level = self.direction_level("main", ind["main_queue"], ind["main_wait"], self.main_level)
        self.side_level = self.direction_level("side", ind["side_queue"], ind["side_wait"], self.side_level)
        level = max(self.main_level, self.side_level)
        target = self.target_program(ind)
        now = ind["sim_time_end"]

        if target == self.active_program:
            self.candidate, self.consecutive = "", 0
            decision = "keep"
        else:
            # aynı hedef üst üste gelmeden plan değiştirilmez
            if target == self.candidate:
                self.consecutive += 1
            else:
                self.candidate, self.consecutive = target, 1

            if self.consecutive < self.cfg.consecutive_windows:
                decision = "wait_consecutive"
            elif now - self.last_switch < self.cfg.min_control_interval:
                decision = "wait_interval"
            elif not self.apply_commands:
                decision = "observe"
            else:
                decision = "switch"

        command = None
        previous = self.active_program
        if decision == "switch":
            command = {"level": LEVEL_NAMES[level], "program_id": target, "previous_program": previous,
                       "reason": f"main={LEVEL_NAMES[self.main_level]} side={LEVEL_NAMES[self.side_level]}"}
            self.active_program = target
            self.last_switch = now
            self.candidate, self.consecutive = "", 0

        state = {
            "main_level": LEVEL_NAMES[self.main_level],
            "side_level": LEVEL_NAMES[self.side_level],
            "level": LEVEL_NAMES[level],
            "candidate_program": self.candidate,
            "consecutive": self.consecutive,
            "active_program": self.active_program,
            "target_program": target,
            "decision": decision,
        }
        return state, command
