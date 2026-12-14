"""Command builders and evidence summaries for the Godot L2/L3/L4 probes.

Pure helpers: they build argument lists and read output folders. They never launch an
engine themselves; engine_check.probe() does, so every run shares one log/marker rule.
"""
import hashlib
import json
import math
from pathlib import Path

from check import ROOT, Violation, existing

PROBES = ROOT / "tools/probes"
SCENARIO_ASSERT_KEYS = {"at_frame", "node", "exists", "property", "op", "value", "tolerance", "input_action"}


def parse_gate_command(godot, root, skips=(), include_imported=False):
    extra = [f"--skip={s}" for s in skips] + (["--include-imported"] if include_imported else [])
    return [str(godot), "--headless", "--path", str(root), "--script",
            str(PROBES / "godot_parse_gate.gd"), *(["--", *extra] if extra else [])]


def validate_scenario(root, scenario):
    """Static check so a typo cannot make a scenario silently assert nothing."""
    path = existing(root, scenario) if not Path(scenario).is_absolute() else Path(scenario)
    if not path.is_file():
        raise Violation("E_PATH", f"Scenario file missing: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, RecursionError) as exc:
        raise Violation("E_SCENARIO", f"Scenario is not valid JSON: {exc}")
    if not isinstance(data, dict) or not str(data.get("scene", "")).startswith("res://"):
        raise Violation("E_SCENARIO", "Scenario needs a res:// scene")
    frames = data.get("frames")
    steps = data.get("steps", [])
    assertions = data.get("assertions")
    _check(type(frames) is int and 1 <= frames <= 36000, "frames must be an integer in 1..36000")
    _check(isinstance(steps, list), "steps must be a list")
    _check(isinstance(assertions, list) and assertions, "Expected a non-empty assertions list")
    for group, items, key in (("steps", steps, "frame"), ("assertions", assertions, "at_frame")):
        for index, item in enumerate(items):
            label = f"{group}[{index}]"
            _check(isinstance(item, dict), f"{label} must be an object")
            frame = item.get(key)
            _check(type(frame) is int and 0 <= frame < frames, f"{label}.{key} outside [0, {frames})")
            _check(_name(item.get("node", ".")), f"{label}: invalid node")
            if group == "steps":
                _step(item, label)
            else:
                _assertion(item, label)
    return path, data


def _check(condition, message):
    if not condition:
        raise Violation("E_SCENARIO", message)


def _name(value):
    return isinstance(value, str) and value.strip()


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _step(item, label):
    unknown = set(item) - {"frame", "action", "name", "strength", "node", "method", "args"}
    _check(not unknown, f"{label}: unknown keys {sorted(unknown)}")
    action = item.get("action")
    _check(action in ("press", "release", "tap", "call"), f"{label}: invalid action")
    field = "method" if action == "call" else "name"
    _check(_name(item.get(field)), f"{label}: missing {field}")
    _check(isinstance(item.get("args", []), list), f"{label}: args must be a list")
    strength = item.get("strength", 1)
    _check(_number(strength) and 0 <= strength <= 1, f"{label}: invalid strength")


def _assertion(item, label):
    unknown = set(item) - SCENARIO_ASSERT_KEYS
    _check(not unknown, f"{label}: unknown keys {sorted(unknown)}")
    kinds = item.keys() & {"input_action", "exists", "property"}
    _check(len(kinds) == 1, f"{label}: use exactly one assertion type, split mixed checks into two records")
    kind = next(iter(kinds))
    _check(type(item[kind]) is bool if kind == "exists" else _name(item[kind]), f"{label}: invalid {kind}")
    _check(kind != "property" or "value" in item, f"{label}: property requires value")
    _check(item.get("op", "==") in ("==", "!=", "<", "<=", ">", ">=", "approx"), f"{label}: invalid op")
    tolerance = item.get("tolerance", 0)
    _check(_number(tolerance) and tolerance >= 0, f"{label}: invalid tolerance")


def complete(report, count, steps):
    """Match the marker against the submitted scenario, including out-of-order checks."""
    if not isinstance(report, dict) or report.get("passed") is not True:
        return False
    rows = report.get("assertions")
    if not isinstance(rows, list) or len(rows) != count or count < 1:
        return False
    for field, expected in (("assertions_declared", count), ("steps_declared", steps), ("steps_applied", steps)):
        if type(report.get(field)) is not int or report[field] != expected:
            return False
    return (report.get("steps_failed") == [] and report.get("assertions_never_reached", 0) == 0
            and all(isinstance(row, dict) and row.get("passed") is True
                    and type(row.get("id")) is int for row in rows)
            and {row["id"] for row in rows} == set(range(count)))


def scenario_command(godot, root, scenario_path, capture_dir=None, fps=30):
    """Headless scenario run, or a rendered run that also writes a PNG sequence.

    Capture needs a real renderer, so it is not --headless. The movie is a PNG sequence
    (no encoder dependency). Frame count follows the scenario length at fixed fps.
    """
    base = [str(godot)]
    if capture_dir is None:
        base.append("--headless")
    else:
        capture_dir.mkdir(parents=True, exist_ok=True)
        base += ["--write-movie", str(capture_dir / "frame.png"), "--fixed-fps", str(fps)]
    return base + ["--path", str(root), "--script", str(PROBES / "godot_scenario.gd"),
                   "--", f"--scenario={scenario_path}"]


def capture_summary(capture_dir):
    """Honest facts about a frame sequence. It cannot judge whether the picture is right."""
    frames = sorted(capture_dir.glob("frame*.png"))
    if not frames:
        return dict(frames=0, distinct=0, samples=[])
    hashes = [hashlib.sha256(f.read_bytes()).hexdigest() for f in frames]
    picks = sorted({0, len(frames) // 2, len(frames) - 1})
    return dict(frames=len(frames), distinct=len(set(hashes)),
                first_equals_last=hashes[0] == hashes[-1],
                samples=[str(frames[i]) for i in picks])
