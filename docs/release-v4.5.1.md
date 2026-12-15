# Tools_C 4.5.1 - Godot import timeout hotfix

Local candidate based on 4.5.0. All 34 canonical skill IDs and nine Blender aliases
are retained. The ConHub 0.8.0 adapter and project add-on are unchanged.

## Changes

- `engine_check.py` preserves partial stdout/stderr for a timed-out process,
  including bytes, text and absent streams. Timeout remains FAIL, with the
  command, cause, log path and log SHA-256. Partial output never makes it PASS.
- `--import-timeout SECONDS` optionally raises or lowers the Godot import
  deadline. It must be a positive integer; the default remains 120 seconds.
  The other probe deadlines remain unchanged.
- Regression tests cover both stream types, absent streams, a real child-process
  timeout and the import option. Existing error acceptance rules are unchanged.

Example for a large project on a disposable copy:

```powershell
python -B tools/engine_check.py --project P --godot auto --import-timeout 600
```

A successful import still requires the expected marker and no unaccepted error
lines. Terrain3D registration errors and resource leaks are outside this hotfix.
This patch does not change RockMind or its project settings.

## Distribution

The workspace plugin remains a thin router with its existing private bindings;
its version must match the local canonical manifest. The portable source archive
contains no account-specific bindings or local development state. The live
adapter's canonical root/version and Windows/Godot integration must be checked
separately before production acceptance. No GitHub publication is implied.
