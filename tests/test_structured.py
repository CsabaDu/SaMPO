import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from structured import route,deduplicate,validate_run,validate_state,ROLES
class Tests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(route('full'),ROLES)
        self.assertEqual(route('manual',manual=['QA']),['QA'])
        self.assertEqual(route('selective',domains=['capacity']),['SM','SD'])
        self.assertEqual(route('context'),[])
        with self.assertRaises(ValueError): route('manual',manual=['X'])
    def test_merge(self):
        a=dict(id='E1',claim='Synthetic event',entity='A',event_date='2026-01-01',scope='test',status='reported',event_id='I1',sources=['S1'])
        b=dict(a,id='E2',sources=['S2']); c=dict(a,id='E3',event_id='I2'); d=dict(a,id='E4',status='observed'); e=dict(a,id='E5',event_id='')
        out=deduplicate([a,b,c,d,e]); self.assertEqual(out['merge_map'],{'E2':'E1'}); self.assertEqual(len(out['evidence']),4); self.assertEqual(out['evidence'][0]['sources'],['S1','S2'])
    def test_validation(self):
        d=dict(roles=['SM'],evidence=[dict(id='E1',claim='test',sources=['S1'],status='reported')],findings=[dict(id='F1',role='SM',kind='reported',statement='test',evidence_ids=['E1'])],no_findings_roles=[])
        self.assertTrue(validate_run(d)['valid']); d['findings'][0]['evidence_ids']=['E2']; self.assertFalse(validate_run(d)['valid']); d['findings']=[]; self.assertFalse(validate_run(d)['valid'])
    def test_legacy_state(self):
        d=dict(version='1.1.2',run_id='test',date='2026-01-01',scope='test',roles=[],evidence=[],findings=[],challenges=[],alternatives=[],open_questions=[],limitations=[])
        self.assertTrue(validate_state(d)); d['version']='1.2.0'; self.assertTrue(validate_state(d))
    def test_persona_routes(self):
        self.assertEqual(len(ROLES),12)
        self.assertEqual(route('full')[-2:],['BO','SEC'])
        self.assertEqual(route('selective',domains=['business']),['PM','PO','BO'])
        self.assertEqual(route('selective',domains=['strategic_business']),['PM','BO'])
        self.assertEqual(route('selective',domains=['cybersecurity']),['SA','SD','SEC'])
        self.assertEqual(route('selective',domains=['architecture']),['SA','SD'])
        self.assertEqual(route('manual',manual=['SEC','BO']),['BO','SEC'])
    def test_persona_findings(self):
        d=dict(roles=['BO','SEC'],evidence=[],findings=[dict(id='F1',role='BO',kind='recommendation',statement='Assess business outcomes',evidence_ids=[])],no_findings_roles=['SEC'])
        self.assertTrue(validate_run(d)['valid'])
        d['findings'].append(dict(id='F2',role='SEC',kind='recommendation',statement='Assess controls',evidence_ids=[]))
        d['no_findings_roles']=[]
        self.assertTrue(validate_run(d)['valid'])
        d['roles']=['BO'];self.assertFalse(validate_run(d)['valid'])
    def test_persona_state(self):
        import jsonschema
        d=dict(version='1.2.1',run_id='test',date='2026-01-01',scope='test',roles=['BO','SEC'],evidence=[],findings=[],challenges=[],alternatives=[],open_questions=[],limitations=[])
        self.assertTrue(validate_state(d))
        for version in ['1.0.0','1.1.0','1.1.2','1.2.0']:
            d['version']=version
            with self.assertRaises(jsonschema.ValidationError): validate_state(d)
            d['roles']=['PM'];self.assertTrue(validate_state(d));d['roles']=['BO','SEC']
if __name__=='__main__': unittest.main()
