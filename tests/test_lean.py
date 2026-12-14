"""Contract checks only. Actual depth selection and TAS require fresh host tests."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from structured import CONFIG, ROLES, route_result, validate_run, validate_state, deduplicate


class LeanContracts(unittest.TestCase):
    def test_defaults(self):
        keys = ('default_routing','default_state','default_output_detail','processing_depth','max_review_cycles')
        self.assertEqual([CONFIG[k] for k in keys], ['selective','stateless','lean','adaptive',2])
        self.assertEqual(CONFIG['output_detail_modes'], ['lean','standard','audit'])
        for key in ('privacy_gate','quality_gate','structured_orchestration'):
            self.assertIs(CONFIG[key], True)

    def test_state_version_is_separate(self):
        self.assertEqual(CONFIG['state_schema_version'], '1.2.2')
        state = dict(version='1.2.2', run_id='demo', date='2026-12-14', scope='test',
                     roles=[], evidence=[], findings=[], challenges=[], alternatives=[],
                     open_questions=[], limitations=[], no_findings_roles=[])
        self.assertTrue(validate_state(state))
        with self.assertRaises(ValueError):
            validate_state(dict(state, version=CONFIG['version']))

    def test_full_trace(self):
        trace = route_result('full')
        self.assertEqual(len(set(trace['roles'])), 12)
        self.assertEqual(trace['roles'], ROLES)
        self.assertTrue(all(d['selected'] and d['reason_codes'] for d in trace['decisions']))

    def test_manual_exclusions(self):
        trace = route_result('manual', domains=['cybersecurity'], manual=['BO','PM'])
        self.assertEqual(set(trace['roles']), {'BO','PM'})
        self.assertEqual(len(trace['decisions']), 12)
        self.assertFalse(next(d['selected'] for d in trace['decisions'] if d['role']=='SEC'))

    def test_selective_security(self):
        roles = route_result('selective', domains=['cybersecurity'])['roles']
        self.assertIn('SEC', roles)
        self.assertLess(len(roles), 12)

    def test_context_origins(self):
        trace = route_result('context')
        self.assertEqual(trace['roles'], [])
        self.assertEqual(len(trace['decisions']), 12)
        def record(key, origin):
            return dict(id=key, origins=[origin], sources=[key], claim='outage', status='reported',
                        entity='P', scope='production', event_id='A', event_date='2026-05-01')
        merged = deduplicate([record('S1','S1'),record('S2','S1'),record('S3','S3')])
        self.assertEqual(merged['merge_map'], {'S2':'S1','S3':'S1'})
        self.assertEqual(merged['evidence'][0]['origins'], ['S1','S3'])

    def test_changed_evidence_requires_fresh_result(self):
        run = dict(roles=['QA'],no_findings_roles=[],
                   evidence=[dict(id='E1',claim='pass',sources=['S1'],status='reported')],
                   findings=[dict(id='F1',role='QA',kind='reported',statement='pass',evidence_ids=['E1'])])
        self.assertTrue(validate_run(run)['valid'])
        run['evidence'][0]['id']='E2'
        self.assertFalse(validate_run(run)['valid'])
        run['findings'][0]['evidence_ids']=['E2']
        self.assertTrue(validate_run(run)['valid'])
        run['roles'].append('SEC')
        self.assertFalse(validate_run(run)['valid'])

    def test_reference_integrity(self):
        for path in ROOT.rglob('*.md'):
            content = path.read_text(encoding='utf-8')
            for target in re.findall(r'\]\(([^)]+)\)', content):
                if ':' not in target and not target.startswith('#'):
                    self.assertTrue((path.parent / target.split('#')[0]).is_file(), target)
        for ref in re.findall(r'(?:references|assets|scripts)/[\w.-]+\.(?:md|py|json)', (ROOT/'SKILL.md').read_text(encoding='utf-8')):
            self.assertTrue((ROOT/ref).is_file(), ref)

    def test_acceptance_inventory(self):
        plan = (ROOT/'references/lean-acceptance.md').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'^\| (L\d+) \|',plan,re.M), [f'L{i:02}' for i in range(1,19)])
