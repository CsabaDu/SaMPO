import sys, unittest, json, subprocess, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from structured import route,deduplicate,validate_run,validate_state,ROLES,route_result,remap_evidence_references
from validation import validate_evidence_records
from migration import migrate_state
class Tests(unittest.TestCase):
    def test_package_import_without_scripts_on_path(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, '-I', '-c',
             'import sys; sys.path.insert(0, sys.argv[1]); '
             'from scripts.structured import route; '
             'assert route("manual", manual=["QA"]) == ["QA"]',
             str(root)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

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
    def test_evidence_whitespace_and_types(self):
        for bad in (
            dict(id=' ',claim='test',sources=['S1'],status='observed'),
            dict(id='E1',claim=' ',sources=['S1'],status='observed'),
            dict(id='E1',claim='test',sources=[' '],status='observed'),
            dict(id='E1',claim='test',sources=[],status='observed'),
            dict(id='E1',claim='test',sources=['S1'],status='unknown'),
            dict(id='E1',claim='test',sources=['S1'],status='observed',origins=[' ']),
        ):
            self.assertTrue(validate_evidence_records([bad]))
    def test_exact_identity_differences_remain_separate(self):
        base=dict(id='E1',claim='Synthetic',entity='A',event_date='2026-01-01',scope='test',status='observed',event_id='I1',sources=['S1'])
        variants=[]
        for field,value in [('claim','Other'),('entity','B'),('event_date','2026-01-02'),('scope','other'),('status','reported'),('event_id','I2')]:
            r=dict(base,id='E'+str(len(variants)+2)); r[field]=value; variants.append(r)
        out=deduplicate([base]+variants)
        self.assertEqual(len(out['evidence']),7)
        self.assertEqual(out['merge_map'],{})
    def test_missing_identity_and_repeated_merge(self):
        a=dict(id='E1',claim='test',sources=['S1'],status='observed')
        b=dict(a,id='E2',sources=['S2'])
        c=dict(a,id='E3',sources=['S3'])
        out=deduplicate([a,b,c])
        self.assertEqual(len(out['evidence']),3)
        repeated=dict(id='E1',claim='Synthetic',entity='A',event_date='2026-01-01',scope='test',status='observed',event_id='I1',sources=['S1'],origins=['O1'])
        copies=[dict(repeated,id='E2',sources=['S2'],origins=['O2']),dict(repeated,id='E3',sources=['S3'],origins=['O1'])]
        repeated_out=deduplicate([repeated]+copies)
        self.assertEqual(len(repeated_out['evidence']),1)
        self.assertEqual(repeated_out['evidence'][0]['sources'],['S1','S2','S3'])
        self.assertEqual(repeated_out['evidence'][0]['origins'],['O1','O2'])
    def test_no_mutation_nested_provenance_and_remap(self):
        nested=dict(id='N1',claim='nested',sources=['SN'],status='observed')
        record=dict(id='E1',claim='Synthetic',entity='A',event_date='2026-01-01',scope='test',status='observed',event_id='I1',sources=['S1'],origins=['O1'],merged_records=[nested])
        original=__import__('copy').deepcopy(record)
        out=deduplicate([record])
        self.assertEqual(record,original)
        data={'evidence':[dict(record,id='E1')],'findings':[{'id':'F1','evidence_ids':['E2','E2','E1']}]}
        remapped=remap_evidence_references(data,{'E2':'E1'})
        self.assertEqual(remapped['findings'][0]['evidence_ids'],['E1'])
    def test_remap_cycles_and_dangling_targets(self):
        data={'evidence':[{'id':'E1','claim':'test','sources':['S1'],'status':'observed'}]}
        with self.assertRaises(ValueError): remap_evidence_references(data,{'E2':'E3'})
        with self.assertRaises(ValueError): remap_evidence_references(data,{'E1':'E2','E2':'E1'})
    def test_strict_state_rejects_malformed_references_and_coverage(self):
        evidence=[dict(id='E1',claim='test',sources=['S1'],status='observed')]
        findings=[dict(id='F1',role='SM',kind='fact',statement='test',evidence_ids=['E1'])]
        state=dict(version='1.2.2',run_id='R1',date='2026-01-01',scope='test',roles=['SM'],evidence=evidence,findings=findings,no_findings_roles=[],challenges=[],alternatives=[],open_questions=[],limitations=['limited'])
        self.assertTrue(validate_state(state))
        state['findings'][0]['evidence_ids']=['E2']
        with self.assertRaises(ValueError): validate_state(state)
        state['findings'][0]['evidence_ids']=['E1'];state['roles']=[];state['no_findings_roles']=[]
        with self.assertRaises(ValueError): validate_state(state)
    def test_migration_roundtrip_and_unknown_version(self):
        for version in ('1.0.0','1.1.0','1.1.2','1.2.0','1.2.1'):
            state=dict(version=version,run_id='R1',date='2026-01-01',scope='test',roles=['PM'],evidence=[],findings=[],challenges=[],alternatives=[],open_questions=[],limitations=[])
            migrated,status=migrate_state(state)
            self.assertEqual(state['version'],version)
            self.assertEqual(migrated['version'],'1.2.2')
            self.assertIn(status['migration_status'],('review_required','ready_for_strict_review'))
        unknown=dict(version='9.9.9')
        migrated,status=migrate_state(unknown)
        self.assertEqual(status['migration_status'],'unknown_version')
    def test_routing_detail_complete_deterministic(self):
        first=route_result('capacity' if False else 'selective',domains=['capacity'])
        second=route_result('selective',domains=['capacity'])
        self.assertEqual(first,second)
        self.assertEqual([d['role'] for d in first['decisions']],ROLES)
        self.assertEqual(first['roles'],['SM','SD'])
        selected={d['role']:d for d in first['decisions']}
        self.assertIn('domain_match',selected['SM']['reason_codes'])
        context=route_result('context')
        self.assertEqual(context['roles'],[])
        for entry in context['decisions']: self.assertEqual(entry['reason_codes'],['context_only'])
    def test_routing_multiple_reasons_manual_and_bo_sec(self):
        detailed=route_result('selective',domains=['capacity'],affected=['QA'],counter=['QA','SM'])
        by_role={d['role']:d for d in detailed['decisions']}
        self.assertEqual(by_role['QA']['reason_codes'],['affected_practitioner','counter_perspective'])
        manual=route_result('manual',manual=['SEC','BO'])
        self.assertEqual(manual['roles'],['BO','SEC'])
        full=route_result('full')
        self.assertEqual(full['roles'],ROLES)
        with self.assertRaises(ValueError): route_result('manual',manual=['X'])
        with self.assertRaises(ValueError): route_result('manual',manual=[])
        with self.assertRaises(ValueError): route_result('selective',domains=['bad'])
    def test_cli_sanitized_output_and_exit_codes(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            valid=td/'valid.json'; valid.write_text(json.dumps({'mode':'selective','domains':['capacity']}),encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'route-detail',str(valid)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0)
            self.assertEqual(len(json.loads(result.stdout)['decisions']),12)
            bad=td/'bad.json'; bad.write_text(json.dumps({'mode':'selective','domains':['secret-SENTINEL']}),encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'route-detail',str(bad)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertNotIn('secret-SENTINEL',result.stdout)
            malformed=td/'malformed.json'; malformed.write_text('{secret-SENTINEL',encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'validate-state',str(malformed)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertNotIn('secret-SENTINEL',result.stdout)
            missing=td/'missing.json'
            result=subprocess.run([sys.executable,str(script),'validate-state',str(missing)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
if __name__=='__main__': unittest.main()
