"""Build a versioned Claude archive or thin Codex router from committed files."""
import argparse
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "plugins/tools-c/"


def build(target, out, *, private=False, root=ROOT):
    if target not in ("codex", "claude") or (private and target != "codex"):
        raise ValueError("Private bindings are for the Codex target only")
    if private and Path(out).resolve().is_relative_to(root.resolve()):
        raise ValueError("Keep private packages outside the checkout")
    raw = subprocess.check_output(["git", "archive", "--format=zip", "HEAD"], cwd=root)
    with ZipFile(BytesIO(raw)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        files = {path: archive.read(path) for path in archive.namelist()
                 if not path.endswith("/") and ".app.json" not in PurePosixPath(path).parts
                 and not {".local", "dist", "reports", "tasks", "__pycache__"} & set(PurePosixPath(path).parts)}
    version = manifest["version"]
    if target == "claude":
        entries = {p for p in files if PurePosixPath(p).match("skills/*/SKILL.md") and p.startswith("skills/")}
        if entries != {row["path"] for row in manifest["skills"]}:
            raise ValueError("Catalog mismatch")
        files[".claude-plugin/plugin.json"] = json.dumps(dict(name="tools-c", version=version)).encode()
    else:
        files = {p[len(PREFIX):]: data for p, data in files.items() if p.startswith(PREFIX)}
        if private:
            bindings = (root / ".local/.app.json").read_bytes()
            json.loads(bindings)
            files[".app.json"] = bindings
        for path in ("plugin.json", ".codex-plugin/plugin.json"):
            metadata = json.loads(files[path])
            if metadata["version"] != version:
                raise ValueError("Router version mismatch")
            owner = metadata["extensions"]["com.openai"] if path == "plugin.json" else metadata
            if "apps" in owner:
                raise ValueError("Public manifest contains private bindings")
            if private:
                owner["apps"] = "./.app.json"
                files[path] = json.dumps(metadata, ensure_ascii=False, indent=2).encode()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    suffix = "-private" if private else ""
    output = out / f"tools-c-{version}-{target}{suffix}.zip"
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as package:
        for path, data in sorted(files.items()):
            package.writestr(path, data)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("claude", "codex"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--private", action="store_true", help="Include .local/.app.json in a private Codex ZIP")
    print(build(**vars(parser.parse_args())))
