"""Opt-in local Blender MCP trace. Do not retain prompts, code, arguments or payloads."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import threading
import time
import uuid


class Trace:
    def __init__(self, directory, root):
        self.path = Path(directory) / 'Tools_C_Session_Trace.jsonl'
        self.root = Path(root)
        self.session = uuid.uuid4().hex
        self.failures = {}
        self.lock = threading.Lock()

    def record(self, name, arguments, result, start, error=None):
        elapsed = round((time.monotonic() - start) * 1000, 2)
        manifest = json.loads((self.root/'manifest.json').read_text(encoding='utf-8'))
        skills = {s['id']: s['path'] for s in manifest['skills']}
        body = getattr(result, 'structuredContent', None) or {}
        if isinstance(body.get('result'), dict):
            body = body['result']
        if name == 'capture_viewport' and 'ok' not in body and not body.get('code'):
            for part in getattr(result, 'content', []):
                if part.type == 'text':
                    try:
                        body = json.loads(part.text)
                    except ValueError:
                        pass
                    break
        data = body.get('data', {})
        nested = data.get('result') if isinstance(data, dict) else None
        failed = bool(error or getattr(result, 'isError', False) or body.get('ok') is False)
        row = dict(schema=1, session=self.session, time=datetime.now(timezone.utc).isoformat(),
                   tool=name, duration_ms=elapsed, version=manifest['version'], skills=[])
        route = body.get('routing', {}) if name == 'get_skill_context' else {}
        if route.get('procedures'):
            row['procedures'] = route['procedures']
        if route.get('sequence'):
            row['sequence'] = route['sequence']
        owners = route.get('owners', [])
        if name == 'read_skill' and body.get('ok'):
            owners = [body.get('name')]
        for owner in owners:
            if owner in manifest.get('blender_aliases', {}):
                owner = manifest['blender_aliases'][owner]['reference'].split('/')[1]
            if owner not in skills:
                continue
            digest = hashlib.sha256((self.root/skills[owner]).read_bytes()).hexdigest()
            row['skills'].append(dict(id=owner, sha256=digest, version=manifest['version'],
                                      reason=route.get('reasons', {}).get(owner, route.get('reason', 'explicit_read')),
                                      status='DEFERRED' if owner in route.get('deferred_owners', [])
                                      else 'CONTEXT_REQUESTED'))
        if name == 'execute_blender_python' and isinstance(nested, dict) and nested.get('ok') is False:
            failed = True
        if name == 'tools_c_check':
            row['check'] = 'FAIL' if failed else 'PASS'
        if name == 'capture_viewport' and body.get('sha256'):
            row.update(artifact_sha256=body['sha256'], check='VISUAL REVIEW REQUIRED')
        if name == 'save_blend_file' and isinstance(nested, dict) and nested.get('saved'):
            row['artifact'] = Path(nested['filepath']).name
            check = nested.get('verification')
            if check:
                row.update(check=check['status'], artifact_sha256=check.get('sha256'))
                failed |= not check['ok']
        row['status'] = 'ERROR' if failed else 'OK'
        if failed:
            code = body.get('code', '')
            row['error'] = error or (code if re.fullmatch('E_[A-Z0-9_]{1,60}', str(code)) else 'E_TOOL')
        # In-memory signature only. Identical calls after failure are possible retries.
        key = hashlib.sha256(json.dumps([name, arguments], sort_keys=True).encode()).digest()
        with self.lock:
            row['attempt'] = 1 + self.failures.pop(key, 0)
            if failed:
                if len(self.failures) >= 256:
                    self.failures.pop(next(iter(self.failures)))
                self.failures[key] = row['attempt']
            self._write(row)

    def evidence(self, owner, status, artifacts=()):
        """Explicit caller attestation, kept separate from observed tool events."""
        from artifact_transfer import identity
        if status not in ('PASS', 'FAIL', 'WARN', 'SKIP', 'REVIEW'):
            raise ValueError('Invalid verification status')
        manifest = json.loads((self.root/'manifest.json').read_text(encoding='utf-8'))
        paths = {s['id']: s['path'] for s in manifest['skills']}
        if owner not in paths:
            raise ValueError('Unknown skill')
        files = []
        for path in artifacts:
            size, digest = identity(path)
            files.append(dict(name=Path(path).name, bytes=size, sha256=digest))
        row = dict(schema=1, session=self.session, time=datetime.now(timezone.utc).isoformat(),
                   source='caller_attestation', version=manifest['version'], skill=owner,
                   sha256=hashlib.sha256((self.root/paths[owner]).read_bytes()).hexdigest(),
                   check=status, artifacts=files)
        with self.lock:
            self._write(row)

    def _write(self, row):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(row, separators=(',', ':')) + '\n')
