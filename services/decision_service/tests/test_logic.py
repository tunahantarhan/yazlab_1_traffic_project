import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from logic import HIGH, LOW, MEDIUM, DecisionConfig, IntersectionController, metric_level  # noqa: E402

LIMITS = {"medium": 8, "high": 15}


def make_cfg(consecutive=2, interval=120):
    return DecisionConfig(
        queue_limits={"medium": 8, "high": 15},
        wait_limits={"medium": 30, "high": 60},
        consecutive_windows=consecutive,
        hysteresis=0.2,
        min_control_interval=interval,
        programs={"default": "fixed", "main": "main_priority", "side": "side_priority"},
    )


def window(t, mq=0, sq=0, mw=0, sw=0):
    return {"window_end": int(t * 1000), "sim_time_end": t,
            "main_queue": mq, "side_queue": sq, "main_wait": mw, "side_wait": sw}


# ---- SEVİYE VE HİSTEREZİS ----
def test_metric_level_thresholds():
    assert metric_level(3, LIMITS, LOW, 0.2) == LOW
    assert metric_level(8, LIMITS, LOW, 0.2) == MEDIUM
    assert metric_level(15, LIMITS, LOW, 0.2) == HIGH


def test_hysteresis_keeps_level_until_lower_threshold():
    # high eşiği 15, düşerken 12'nin altına inmesi gerekir
    assert metric_level(13, LIMITS, HIGH, 0.2) == HIGH
    assert metric_level(11, LIMITS, HIGH, 0.2) == MEDIUM
    # yükselirken histerezis uygulanmaz
    assert metric_level(13, LIMITS, MEDIUM, 0.2) == MEDIUM


# ---- ARDIŞIK PENCERE ----
def test_switch_needs_consecutive_windows():
    ctrl = IntersectionController(make_cfg(consecutive=2))
    state, cmd = ctrl.evaluate(window(60, mq=20))
    assert state["decision"] == "wait_consecutive" and cmd is None
    state, cmd = ctrl.evaluate(window(90, mq=20))
    assert state["decision"] == "switch"
    assert cmd["program_id"] == "main_priority" and cmd["previous_program"] == "fixed"
    assert ctrl.active_program == "main_priority"


def test_single_spike_does_not_switch():
    ctrl = IntersectionController(make_cfg(consecutive=2))
    ctrl.evaluate(window(60, mq=20))
    state, cmd = ctrl.evaluate(window(90, mq=2))
    assert cmd is None and state["decision"] == "keep"
    assert ctrl.active_program == "fixed"


# ---- MİNİMUM KONTROL ARALIĞI ----
def test_min_control_interval_blocks_fast_switch():
    ctrl = IntersectionController(make_cfg(consecutive=1, interval=120))
    _, cmd = ctrl.evaluate(window(60, mq=20))
    assert cmd["program_id"] == "main_priority"
    state, cmd = ctrl.evaluate(window(90, sq=20))
    assert cmd is None and state["decision"] == "wait_interval"
    _, cmd = ctrl.evaluate(window(180, sq=20))
    assert cmd["program_id"] == "side_priority"


# ---- PROGRAM SEÇİMİ ----
def test_medium_keeps_current_program():
    ctrl = IntersectionController(make_cfg(consecutive=1))
    ctrl.evaluate(window(60, mq=20))
    state, cmd = ctrl.evaluate(window(300, mq=10))
    assert cmd is None and state["level"] == "MEDIUM" and ctrl.active_program == "main_priority"


def test_low_returns_to_default():
    ctrl = IntersectionController(make_cfg(consecutive=1))
    ctrl.evaluate(window(60, sw=70))
    assert ctrl.active_program == "side_priority"
    _, cmd = ctrl.evaluate(window(300))
    assert cmd["program_id"] == "fixed"


def test_both_high_uses_pressure():
    ctrl = IntersectionController(make_cfg(consecutive=1))
    _, cmd = ctrl.evaluate(window(60, mq=16, sq=30))
    assert cmd["program_id"] == "side_priority"


# ---- DİĞER ----
def test_old_window_is_ignored():
    ctrl = IntersectionController(make_cfg())
    ctrl.evaluate(window(90, mq=20))
    state, cmd = ctrl.evaluate(window(60, mq=20))
    assert state is None and cmd is None


def test_fixed_mode_only_observes():
    ctrl = IntersectionController(make_cfg(consecutive=1), apply_commands=False)
    state, cmd = ctrl.evaluate(window(60, mq=20))
    assert cmd is None and state["decision"] == "observe"
    assert ctrl.active_program == "fixed"
