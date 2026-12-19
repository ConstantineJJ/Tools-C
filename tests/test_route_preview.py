"""Route selection, delivery parity and scope, isolated from the bridge."""
from contextlib import contextmanager
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from test_diorama_intent import BRIEF, DESIGN, EXPORT, ROBOT, m


class PreviewTests(unittest.TestCase):
    def test_header_reads_only(self):
        original = Path.open
        reads = []

        @contextmanager
        def guarded(path, *args, **kwargs):
            with original(path, *args, **kwargs) as f:
                if path.suffix != '.md':
                    yield f
                    return
                self.assertEqual(path.name, 'SKILL.md')
                reads.append(path.parent.name)

                class Header:
                    boundaries = 0

                    def readline(self, size):
                        if self.boundaries == 2:
                            raise AssertionError('read past frontmatter')
                        line = f.readline(size)
                        self.boundaries += (line.strip() == '---')
                        return line

                yield Header()

        with patch.object(Path, 'open', guarded):
            result = m.context(m.ROOT, BRIEF, mode='preview')
            self.assertCountEqual(reads, result['routing']['owners'])
            self.assertEqual(result['mode_order'], ['design', 'model', 'export'])
            self.assertEqual(result['next_mode'], 'design')
            self.assertEqual(result['routing']['plan']['design'], [DESIGN])
            self.assertEqual(result['routing']['plan']['export'], [EXPORT])
            self.assertIn(ROBOT, result['routing']['plan']['model'])
            self.assertFalse(result['context_loaded'])
            self.assertNotIn('receipts', result)
            self.assertNotIn('SOURCE: ', json.dumps(result))
            unknown = m.context(m.ROOT, 'zzzzunknown', mode='preview')
            self.assertFalse(unknown['ok'])
            self.assertFalse(unknown['mode_order'])

    def test_alias_chain_and_fail_closed(self):
        alias = 'Blender_Character_Modeling_SKILL'
        result = m.context(m.ROOT, alias, mode='preview')
        self.assertEqual(result['cards'][0]['canonical'], 'blender-character-modeling')
        chain = 'Create a robot then rig it then export GLB'
        result = m.context(m.ROOT, chain, mode='preview')
        self.assertEqual(result['routing']['plan']['context'], result['routing']['sequence'][0])
        for options in [dict(mode='wrong'), dict(mode='preview', requested_documents=['../secret.md']),
                        dict(mode='preview', known_documents={'x': '0'*64}), dict(mode='export')]:
            with self.assertRaises(ValueError):
                m.context(m.ROOT, 'verification', **options)

    def test_receipts_and_deferred_documents(self):
        receipts = {}
        required = set()
        conditional = set()
        for mode in ('design', 'model', 'export'):
            with patch.object(m, 'catalog', wraps=m.catalog) as validated:
                r = m.context(m.ROOT, BRIEF, known_documents=receipts, mode=mode)
                self.assertEqual(validated.call_count, 1)
            self.assertTrue(r['ok'], r['missing_documents'])
            self.assertEqual(r['acceptance_status'], 'NOT_EVALUATED')
            for doc in r['documents']:
                if doc['status'] == 'delivered':
                    self.assertNotIn(doc['path'], receipts)
                required.add(doc['path'])
            conditional.update(d['path'] for d in r['conditional_documents'])
            receipts.update(r['receipts'])
        full = m.context(m.ROOT, BRIEF, 200000)
        self.assertTrue(full['ok'])
        self.assertTrue(set(full['receipts']) <= required)
        self.assertTrue({d['path'] for d in full['conditional_documents']} <= conditional | required)
        tiny = m.context(m.ROOT, BRIEF, 10, mode='design')
        self.assertFalse(tiny['ok'])
        self.assertTrue(tiny['missing_documents'])
        stale = {'docs/foundation.md': '0'*64}
        updated = m.context(m.ROOT, BRIEF, known_documents=stale, mode='design')
        self.assertNotEqual(updated['receipts']['docs/foundation.md'], stale['docs/foundation.md'])
