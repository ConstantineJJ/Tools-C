"""Inspect saved data blocks without reopening or changing the active scene."""
import hashlib
from pathlib import Path
import tempfile


def verify_saved_blend(path=None, *, objects=(), collections=(), materials=()):
    import bpy
    active = bpy.data.filepath
    if not path and not active:
        raise ValueError('The current document has no saved path')
    source = Path(bpy.path.abspath(str(path or active))).resolve(strict=True)
    if source.suffix.lower() != '.blend' or not source.is_file():
        raise ValueError('Expected an existing .blend file')
    required = dict(objects=objects, collections=collections, materials=materials)
    for names in required.values():
        if not isinstance(names, (list, tuple, set)) or not all(isinstance(n, str) and n for n in names):
            raise ValueError('Expected explicit data-block names')
    before = source.stat()
    digest = hashlib.sha256()
    # Always isolate the read, including hard links and the active file.
    with tempfile.TemporaryDirectory(prefix='tools-c-verify-') as folder:
        copy = Path(folder) / 'snapshot.blend'
        with source.open('rb') as src, copy.open('xb') as dst:
            while chunk := src.read(1024 * 1024):
                digest.update(chunk)
                dst.write(chunk)
        if not before.st_size or copy.stat().st_size != before.st_size:
            raise ValueError('Incomplete saved document')
        with bpy.data.libraries.load(str(copy), link=False) as (available, _):
            names = {key: set(getattr(available, key)) for key in required}
    after = source.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError('Saved document changed during verification')
    missing = {key: sorted(set(values) - names[key]) for key, values in required.items()}
    ok = not any(missing.values())
    return dict(ok=ok, status='PASS' if ok else 'FAIL', bytes=before.st_size,
                sha256=digest.hexdigest(), counts={k: len(v) for k, v in names.items()},
                missing=missing, scope='Saved data-block index only')
