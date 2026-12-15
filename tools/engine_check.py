"""Explicit bounded engine probes. L1 never launches an engine implicitly."""
import argparse
from datetime import datetime, timezone
from functools import partial
import hashlib
import tempfile
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import godot_runtime
from check import ROOT, Violation, existing, require


def windows_blender_candidates():
    """Bounded installed-app discovery; no drive scan or launcher/deployment mutation."""
    import winreg
    base = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
    paths = set(base.glob("Blender */blender.exe"))
    key_name = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, key_name, 0, winreg.KEY_READ | view) as parent:
                    for index in range(winreg.QueryInfoKey(parent)[0]):
                        try:
                            with winreg.OpenKey(parent, winreg.EnumKey(parent, index)) as key:
                                name = winreg.QueryValueEx(key, "DisplayName")[0]
                                if re.fullmatch(r"Blender(?: \d.*)?", name):
                                    location = winreg.QueryValueEx(key, "InstallLocation")[0]
                                    if location:
                                        paths.add(Path(location) / "blender.exe")
                        except OSError:
                            continue
            except OSError:
                continue
    return sorted({p.resolve() for p in paths if p.is_file()}, key=str)


def resolve_engine(engine, requested):
    """Opt-in only. An invalid explicit selection must never fall back silently."""
    if requested is None:
        return None, "Engine not requested"
    configured = requested if requested != "auto" else os.environ.get("TOOLS_C_" + engine.upper())
    if configured:
        path = Path(configured).expanduser().resolve()
        require(path.is_file(), f"Configured {engine} executable missing: {path}", "E_ENGINE")
        return path, "explicit argument" if requested != "auto" else "environment configuration"
    if engine == "blender" and os.name == "nt":
        candidates = []
        for path in windows_blender_candidates():
            info = engine_identity(engine, path, "Windows installed applications")
            match = re.match(r"\d+(?:\.\d+)+", info["version"])
            require(match is not None, f"Invalid Blender version: {info['version']}", "E_ENGINE")
            version = tuple(map(int, match[0].split(".")))
            candidates.append((version, path))
        if candidates:
            return max(candidates, key=lambda item: item[0])[1], "newest reported version: Windows installed applications"
    for name in (["godot", "godot4"] if engine == "godot" else ["blender"]):
        found = shutil.which(name)
        if found:
            return Path(found).resolve(), "PATH fallback"
    return None, "No executable discovered; supply an explicit path or TOOLS_C_" + engine.upper()


def engine_identity(engine, path, source):
    command = [str(path), "--version"]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    output = result.stdout + "\n" + result.stderr
    pattern = r"(?m)^Blender (\d+\.\d+[^\r\n]*)" if engine == "blender" else r"(?m)^(\d+\.\d+[^\r\n]*)"
    match = re.search(pattern, output)
    require(result.returncode == 0 and match is not None,
            f"Cannot identify {engine} version from {path}: {output[:500]}", "E_ENGINE")
    return dict(executable=str(path), version=match[1], resolution=source)


def evaluate(returncode, output, marker):
    errors = re.findall(r"(?im)^.*(?:SCRIPT ERROR:|\bERROR:|Traceback \(most recent call last\)|Error: Python:).*$", output)
    ok = returncode == 0 and marker in output and not errors
    return ok, errors


def _run_dir(parent, command):
    parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    digest = hashlib.sha256(json.dumps(command).encode()).hexdigest()[:10]
    return Path(tempfile.mkdtemp(prefix=f"{stamp}-{digest}-", dir=parent))


def probe(command, marker, log, timeout=120, scenario=None, accept=(), reason=""):
    log = _run_dir(log.parent, command) / log.name
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=timeout,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        output = result.stdout + "\n" + result.stderr
        _, lines = evaluate(result.returncode, output, marker)
        accepted, errors = [], []
        for line in lines:
            pattern = next((rx for rx in accept if reason and line.lstrip().startswith("ERROR:")
                            and rx.search(line)), None)
            if pattern is None:
                errors.append(line)
            else:
                accepted.append(dict(line=line, pattern=pattern.pattern, reason=reason))
        ok = result.returncode == 0 and marker in output and not errors
        if scenario is not None:
            markers = [line[len(marker):] for line in output.splitlines() if line.startswith(marker)]
            try:
                report = json.loads(markers[0]) if len(markers) == 1 else None
            except (ValueError, RecursionError):
                report = None
            if not godot_runtime.complete(report, len(scenario["assertions"]), len(scenario.get("steps", []))):
                errors.append("Scenario marker invalid, incomplete or failed")
                ok = False
        raw = output.encode("utf-8")
        log.write_bytes(raw)
        return dict(status="PASS" if ok else "FAIL", command=command, exit_code=result.returncode,
                    log=str(log), log_sha256=hashlib.sha256(raw).hexdigest(), errors=errors[:20],
                    accepted_errors=accepted, accepted_error_count=len(accepted),
                    evidence=[line for line in output.splitlines() if marker in line])
    except (subprocess.TimeoutExpired, OSError) as exc:
        message = str(exc)
        raw = message.encode("utf-8")
        if isinstance(exc, subprocess.TimeoutExpired):
            def stream_bytes(value):
                if value is None:
                    return b""
                if isinstance(value, bytes):
                    return value
                return value.encode("utf-8", errors="replace")
            raw += b"\n" + stream_bytes(exc.stdout) + b"\n" + stream_bytes(exc.stderr)
        log.write_bytes(raw)
        return dict(status="FAIL", reason=message, command=command, exit_code=None,
                    log=str(log), log_sha256=hashlib.sha256(raw).hexdigest())


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Violation("E_ARGS", message)


def _main():
    parser = Parser(description=__doc__)
    parser.add_argument("--require-l3", action="store_true")
    parser.add_argument("--accept-error", action="append", default=[], metavar="REGEX")
    parser.add_argument("--accept-reason", default="")
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--godot", nargs="?", const="auto", help="Executable or auto; opt in to headless import")
    parser.add_argument("--import-timeout", type=int, default=120, help="Godot import timeout in seconds (positive; default 120)")
    parser.add_argument("--blender", nargs="?", const="auto", help="Executable or auto; opt in to factory background probe")
    parser.add_argument("--asset", action="append", default=[], help="Project-relative .glb/.gltf/.blend for Blender")
    parser.add_argument("--runtime-scene", help="Explicit res:// scene-load smoke; no input/visual acceptance")
    parser.add_argument("--parse-gate", action="store_true", help="Load every script/scene/resource, including unreferenced ones")
    parser.add_argument("--skip", action="append", default=[], help="res:// prefix the parse gate skips (e.g. vendored addons)")
    parser.add_argument("--include-imported", action="store_true", help="Parse gate also loads imported assets")
    parser.add_argument("--scenario", help="Scenario JSON (project-relative or absolute): input, frames, assertions")
    parser.add_argument("--capture", action="store_true", help="With --scenario: rendered run writing a PNG sequence (needs a GPU/display)")
    parser.add_argument("--fps", type=int, default=30, help="Fixed fps for capture")
    parser.add_argument("--logs", type=Path, default=ROOT / ".local/engine")
    args = parser.parse_args()
    require(args.import_timeout > 0, "--import-timeout must be positive", "E_ARGS")
    require(not (args.scenario and args.runtime_scene), "Choose --scenario or --runtime-scene", "E_ARGS")
    require(not args.capture or args.scenario, "--capture needs --scenario", "E_ARGS")
    require(not args.accept_error or args.accept_reason.strip(), "--accept-error needs --accept-reason", "E_ARGS")
    require(all(rx.strip() for rx in args.accept_error), "Empty error pattern", "E_ARGS")
    try:
        accepted = [re.compile(rx) for rx in args.accept_error]
    except re.error as exc:
        raise Violation("E_ARGS", str(exc)) from exc
    run_godot = partial(probe, accept=accepted, reason=args.accept_reason)
    root = args.project.resolve()
    rows = []
    try:
        if args.scenario:
            scenario_path, scenario = godot_runtime.validate_scenario(root, args.scenario)
        assets = [str(existing(root, path)) for path in args.asset]
        godot, godot_source = resolve_engine("godot", args.godot)
        blender, blender_source = resolve_engine("blender", args.blender)
        if godot:
            identity = engine_identity("godot", godot, godot_source)
            existing(root, "project.godot")
            row = run_godot([str(godot), "--headless", "--path", str(root), "--editor", "--import"],
                        "Godot Engine v", args.logs / "godot-import.log", timeout=args.import_timeout)
            rows.append(dict(level="L2", engine="godot", **identity, **row))
            imported = row["status"] == "PASS"
            if args.parse_gate and imported:
                rows.append(dict(level="L2", engine="godot", **identity,
                                 scope="whole-project load gate; shaders, C# and behavior unchecked",
                                 **run_godot(godot_runtime.parse_gate_command(godot, root, args.skip, args.include_imported),
                                         "TOOLS_C_GODOT_PARSE_GATE ", args.logs / "godot-parse-gate.log")))
                imported = rows[-1]["status"] == "PASS"
            elif args.parse_gate:
                rows.append(dict(level="L2", status="SKIP", reason="Import failed; parse gate not run"))
            if args.scenario and imported:
                capture_dir = _run_dir(args.logs, ["capture", str(scenario_path)]) if args.capture else None
                rows.append(dict(level="L3", engine="godot", **identity,
                                 scope="scripted scenario; proves only its own assertions", **run_godot(
                    godot_runtime.scenario_command(godot, root, scenario_path.resolve(), capture_dir, args.fps),
                    "TOOLS_C_GODOT_SCENARIO ", args.logs / "godot-scenario.log", timeout=300, scenario=scenario)))
                if capture_dir is not None and rows[-1]["status"] == "PASS":
                    summary = godot_runtime.capture_summary(capture_dir)
                    if summary["frames"] == 0:
                        rows.append(dict(level="L4", status="FAIL", reason="Capture requested but no frames were written"))
                    else:
                        note = "frames never changed" if summary["distinct"] == 1 else "frames differ"
                        rows.append(dict(level="L4", status="WARN", capture=summary,
                                         reason=f"{summary['frames']} frames captured ({note}); VISUAL REVIEW REQUIRED, "
                                                "capture alone is not acceptance"))
            elif args.runtime_scene and imported:
                if not args.runtime_scene.startswith("res://"):
                    raise Violation("E_PATH", "Runtime scene must use res://")
                existing(root, args.runtime_scene[6:])
                rows.append(dict(level="L3", engine="godot", **identity, scope="scene-load smoke only", **run_godot(
                    [str(godot), "--headless", "--path", str(root), "--script",
                     str(ROOT / "tools/probes/godot_load.gd"), "--", args.runtime_scene],
                    "TOOLS_C_GODOT_RUNTIME ", args.logs / "godot-runtime.log")))
            else:
                rows.append(dict(level="L3", status="SKIP", reason="No runtime scene or scenario requested, or a prerequisite failed"))
        else:
            rows += [dict(level="L2", engine="godot", status="SKIP", reason=godot_source),
                     dict(level="L3", status="SKIP", reason=godot_source)]
        if blender:
            identity = engine_identity("blender", blender, blender_source)
            rows.append(dict(level="L2", engine="blender", **identity, **probe(
                [str(blender), "--background", "--factory-startup", "--disable-autoexec",
                 "--python-exit-code", "1", "--python", str(ROOT / "tools/probes/blender_import.py"), "--", *assets],
                "TOOLS_C_BLENDER ", args.logs / "blender-import.log")))
        else:
            rows.append(dict(level="L2", engine="blender", status="SKIP", reason=blender_source))
        if not any(row["level"] == "L4" for row in rows):
            rows.append(dict(level="L4", status="SKIP", reason="No capture requested; visual and input-feel acceptance need reviewed frames or a human"))
    except (Violation, OSError, subprocess.TimeoutExpired) as exc:
        rows.append(dict(level="L2", status="FAIL", code=getattr(exc, "code", "E_ENGINE"), reason=str(exc)))
    if args.require_l3 and not any(r["level"] == "L3" and r["status"] in ("PASS", "FAIL") for r in rows):
        rows.append(dict(level="L3", status="FAIL", reason="Required L3 did not run"))
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return int(any(row["status"] == "FAIL" for row in rows))


def main():
    try:
        return _main()
    except (Violation, OSError, ValueError, RuntimeError, OverflowError, subprocess.SubprocessError) as exc:
        print(json.dumps([dict(level="L2", status="FAIL", code=getattr(exc, "code", "E_ENGINE"), reason=str(exc))]))
        return 1


if __name__ == "__main__":
    sys.exit(main())
