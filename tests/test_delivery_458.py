"""Regression tests for the delivery and observation contracts, no connected services."""
import ast
import asyncio
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import artifact_transfer as at
import blender_roundtrip as visual
from session_trace import Trace
from mcp_runtime import context


class Client:
    def __init__(self, data, fault='', sdk=2):
        self.data, self.fault, self.sdk = data, fault, sdk

    async def call_tool(self, name, args):
        size = len(self.data)
        page = dict(status='ok', source_revision='a', truncated=False, next_cursor=None)
        if name == 'file_hash':
            page['items'] = [dict(size=size, algorithm='sha256', digest=hashlib.sha256(self.data).hexdigest())]
        else:
            start, n = args['offset'], args['length']
            data = self.data[start:start+n]
            if self.fault == 'corrupt':
                data = b'?' * n
            if self.fault == 'changed':
                page.update(source_revision='b')
            text = base64.b64encode(data).decode()
            index = 4 if args.get('cursor') else 0
            if not index:
                page.update(truncated=True, next_cursor='p2')
            page['items'] = [dict(size=size, offset=start, bytes=n, representation='base64',
                                  character_offset=index if self.fault != 'gap' else index+1,
                                  content=text[index:] if index else text[:4])]
        if self.sdk == 1:
            return SimpleNamespace(isError=False, structuredContent=page)
        return SimpleNamespace(is_error=False, structured_content=page)


class Delivery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.dest = self.directory/'received.glb'
        self.data = bytes(range(256))*135

    def test_paged_sdk(self):
        for sdk in (1, 2):
            dest = self.directory/str(sdk)
            receipt = asyncio.run(at.pull(Client(self.data, sdk=sdk), 'remote', dest))
            self.assertTrue(receipt['verified'])
            self.assertEqual(dest.read_bytes(), self.data)

    def test_invalid_source_never_published(self):
        for fault in ('corrupt', 'changed', 'gap'):
            with self.assertRaises(ValueError):
                asyncio.run(at.pull(Client(self.data, fault), 'remote', self.dest))
        with self.assertRaises(ValueError):
            asyncio.run(at.pull(Client(self.data), 'remote', self.dest, max_bytes=10))
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_local_copy_no_clobber(self):
        source = self.directory/'source'
        source.write_bytes(self.data)
        with self.assertRaises(ValueError):
            at.transfer(source, self.dest, expected_sha256='wrong')
        self.assertEqual(at.transfer(source, self.dest)['bytes'], len(self.data))
        source.write_bytes(b'changed')
        with self.assertRaises(FileExistsError):
            at.transfer(source, self.dest)
        self.assertEqual(self.dest.read_bytes(), self.data)

    def test_matched_lighting_and_delta(self):
        self.dest.write_bytes(self.data)
        before = dict(view='front', mode='material_preview', frame=1, resolution=[1,1], framing={},
                      camera_matrix=[], projection='ORTHO', ortho_scale=2, lighting='CPU',
                      channel='beauty', blender_version='5', pixel_aspect=[1,1],
                      path=str(self.dest), sha256=hashlib.sha256(self.data).hexdigest())
        with self.assertRaisesRegex(ValueError, 'lighting'):
            visual.compare_previews(before, dict(before, lighting='GPU'))
        with patch.object(visual, 'pixels', side_effect=[[1,0,0,1],[0,0,0,1]]):
            row = visual.compare_previews(before, before)
            self.assertEqual(row['fraction_above_002'], 1)
            self.assertEqual(row['status'], 'VISUAL REVIEW REQUIRED')

    def test_trace_redacts_and_distinguishes_evidence(self):
        trace = Trace(self.directory, ROOT)
        result = SimpleNamespace(isError=True, structuredContent={'error':'PRIVATE'})
        for failed in (True, False):
            result.isError = failed
            trace.record('execute_blender_python', {'code':'PRIVATE'}, result, time.monotonic())
        route = context(ROOT, 'Export a chair as GLB')['routing']
        self.assertEqual(route['reasons']['blender-export-validation'], 'export_or_roundtrip')
        result.structuredContent = context(ROOT, 'verification')
        trace.record('get_skill_context', {}, result, time.monotonic())
        self.dest.write_bytes(self.data)
        trace.evidence('verification', 'PASS', [self.dest])
        text = trace.path.read_text(encoding='utf-8')
        self.assertNotIn('PRIVATE', text)
        a,b,c,d = map(json.loads, text.splitlines())
        self.assertEqual((a['status'], b['attempt']), ('ERROR', 2))
        self.assertEqual(c['skills'][0]['reason'], 'explicit_identifier')
        self.assertEqual(c['skills'][0]['status'], 'CONTEXT_REQUESTED')
        self.assertEqual(d['artifacts'][0]['sha256'], hashlib.sha256(self.data).hexdigest())

    def test_sdk_capture_failure_is_not_success(self):
        trace = Trace(self.directory, ROOT)
        result = SimpleNamespace(isError=False, structuredContent={'result': [{}]},
                                 content=[SimpleNamespace(type='text', text='{"ok":false}')])
        trace.record('capture_viewport', {}, result, time.monotonic())
        self.assertEqual(json.loads(trace.path.read_text())['status'], 'ERROR')

    def test_capture_schema_matches_patch(self):
        ns = {}
        tree = ast.parse((ROOT/'tools/blender_capture.py').read_text(encoding='utf-8'))
        for node in tree.body:
            if isinstance(node, ast.Assign) and node.targets[0].id in ('NAMED_TARGETS','TARGETS'):
                exec(compile(ast.Module(body=[node], type_ignores=[]), '<targets>', 'exec'), ns)
        adapter = (ROOT/'adapters/blender-mcp-4.5.8.patch').read_text(encoding='utf-8')
        self.assertIn('target: Literal[' + json.dumps(ns['TARGETS'])[1:-1] + ']', adapter)
