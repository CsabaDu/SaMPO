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
             'import sys\n'
             'sys.path.insert(0, sys.argv[1])\n'
             'import jsonschema\n'
             'from scripts.structured import route, validate_run\n'
             'assert route("manual", manual=["QA"]) == ["QA"]\n'
             'try:\n'
             '    validate_run({})\n'
             'except jsonschema.ValidationError:\n'
             '    pass\n'
             'else:\n'
             '    raise AssertionError("schema exception was suppressed")\n',
             str(root)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_historical_findings_use_their_legacy_contracts(self):
        state=dict(run_id='legacy',date='not-iso-date',scope='historical',roles=['PM'],
                   evidence=[],findings=[{'id':'F1','role':'PM','statement':'historic'}],
                   challenges=[],alternatives=[],open_questions=[],limitations=[])
        for version in ('1.0.0','1.1.0','1.1.2','1.2.0','1.2.1'):
            state['version']=version
            self.assertTrue(validate_state(state), version)
        state['version']='1.2.1'
        state['roles']=['BO','SEC']
        self.assertTrue(validate_state(state))

    def test_migration_rejects_source_that_violates_historical_persona_contract(self):
        state=dict(version='1.0.0',run_id='legacy',date='not-iso-date',scope='historical',
                   roles=['BO'],evidence=[],findings=[],challenges=[],alternatives=[],
                   open_questions=[],limitations=[])
        migrated,status=migrate_state(state)
        self.assertIsNone(migrated)
        self.assertEqual(status['migration_status'],'source_invalid')
        self.assertFalse(status['source_validated'])

    def test_migration_does_not_invent_no_findings_coverage(self):
        state=dict(version='1.2.1',run_id='legacy',date='2026-01-01',scope='historical',
                   roles=['PM','SM'],evidence=[],
                   findings=[{'id':'F1','role':'PM','kind':'recommendation',
                              'statement':'legacy finding','evidence_ids':[]}],
                   challenges=[],alternatives=[],open_questions=[],limitations=[])
        migrated,status=migrate_state(state)
        self.assertEqual(migrated,state)
        self.assertNotIn('no_findings_roles',migrated)
        self.assertFalse(status['target_validated'])
        self.assertEqual(status['migration_status'],'review_required')

    def test_state_cli_reports_validation_level_actually_performed(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'state.json'
            historical=dict(version='1.2.1',run_id='legacy',date='not-iso-date',
                            scope='historical',roles=['PM'],evidence=[],
                            findings=[{'statement':'legacy'}],challenges=[],
                            alternatives=[],open_questions=[],limitations=[])
            path.write_text(json.dumps(historical),encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'validate-state',str(path)],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)['validation_level'],
                             'historical_compatibility')
            self.assertEqual(json.loads(result.stdout)['migration_status'],
                             'historical_readable')

    def test_validation_cli_reports_missing_dependency_without_assurance(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'state.json'
            state=dict(version='1.2.1',run_id='legacy',date='2026-01-01',
                       scope='historical',roles=[],evidence=[],findings=[],
                       challenges=[],alternatives=[],open_questions=[],limitations=[])
            path.write_text(json.dumps(state),encoding='utf-8')
            for command in ('validate-state','migrate-state'):
                result=subprocess.run([sys.executable,'-S',str(script),command,str(path)],
                                      capture_output=True,text=True)
                self.assertEqual(result.returncode,1,result.stdout)
                output=json.loads(result.stdout)
                if command=='validate-state':
                    self.assertEqual(output['validation_level'],'unavailable')
                else:
                    self.assertFalse(output['valid'])
                    self.assertEqual(output['status']['migration_status'],
                                     'validation_unavailable')

    def test_current_state_cli_reports_strict_validation_only_when_complete(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        state=dict(version='1.2.2',run_id='current',date='2026-01-01',scope='test',
                   roles=[],evidence=[],findings=[],no_findings_roles=[],
                   challenges=[],alternatives=[],open_questions=[],limitations=[])
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'state.json'
            path.write_text(json.dumps(state),encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'validate-state',str(path)],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            out=json.loads(result.stdout)
            self.assertTrue(out['valid'])
            self.assertEqual(out['validation_level'],'strict_current')
            self.assertEqual(out['migration_status'],'strict_current_valid')
            for invalid_date in ('2026-02-30','2026-1-2'):
                state['date']=invalid_date
                path.write_text(json.dumps(state),encoding='utf-8')
                invalid=subprocess.run([sys.executable,str(script),'validate-state',str(path)],
                                       capture_output=True,text=True)
                self.assertEqual(invalid.returncode,1)
                invalid_out=json.loads(invalid.stdout)
                self.assertEqual(invalid_out['validation_level'],'strict_current')
                self.assertEqual(invalid_out['migration_status'],'strict_validation_failed')
                self.assertNotEqual(invalid_out['migration_status'],'unknown_version')

    def test_bundled_schema_references_resolve_without_network(self):
        from unittest.mock import patch
        evidence=[dict(id='E1',claim='synthetic',sources=['S1'],status='reported')]
        run=dict(roles=['PM'],evidence=evidence,
                 findings=[dict(id='F1',role='PM',kind='reported',
                                statement='synthetic',evidence_ids=['E1'])],
                 no_findings_roles=[])
        state=dict(version='1.2.2',run_id='R1',date='2026-01-01',scope='test',
                   roles=['PM'],evidence=evidence,findings=run['findings'],
                   no_findings_roles=[],challenges=[],alternatives=[],
                   open_questions=[],limitations=[])
        with patch('urllib.request.urlopen',side_effect=AssertionError('network access')):
            self.assertTrue(validate_run(run)['valid'])
            self.assertTrue(validate_state(state))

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

    def test_cross_entry_malformed_evidence_is_reported(self):
        record=dict(id='E1',claim='synthetic',sources=['S1'],status='reported')
        run=dict(
            roles=['PM'],
            evidence=[record,dict(record,sources=['S2'])],
            findings=[dict(id='F1',role='PM',kind='reported',
                           statement='synthetic',evidence_ids=['E1'])],
            no_findings_roles=[],
        )
        result=validate_run(run)
        self.assertFalse(result['valid'])
        self.assertEqual(result['errors'],['DUPLICATE_EVIDENCE_ID'])

    def test_shared_extension_dictionary_is_detached_by_remap(self):
        a=dict(id='A',claim='same',sources=['S'],status='reported')
        a['merged_records']=[dict(a,id='B')]
        finding=dict(id='F',role='PM',kind='reported',
                     statement='same',evidence_ids=['B'])
        state=dict(version='1.2.2',run_id='R',date='2026-01-01',scope='S',
                   roles=['PM'],no_findings_roles=[],evidence=[a],
                   findings=[finding],challenges=[],alternatives=[],
                   open_questions=[],limitations=[],extension=finding)
        before=__import__('copy').deepcopy(state)
        out=remap_evidence_references(state,{'B':'A'})
        self.assertEqual(state,before)
        self.assertEqual(out['findings'][0]['evidence_ids'],['A'])
        self.assertEqual(out['extension']['evidence_ids'],['B'])
        self.assertTrue(validate_state(out))

    def test_malformed_evidence_matrix_reaches_all_strict_entry_points(self):
        import jsonschema
        base=dict(id='E1',claim='synthetic',sources=['S1'],status='reported')
        malformed=[
            [dict(base,id=' ')],
            [dict(base,claim=' ')],
            [dict(base,sources=[])],
            [dict(base,sources=[' '])],
            [dict(base,status='invalid')],
            [dict(base,status=['reported'])],
            [dict(base,sources='S1')],
            [dict(base,id=None)],
            [dict(base,claim=None)],
            [dict(base,origins=[' '])],
            [dict(base,origins='S1')],
            [dict(base,entity=None)],
            [dict(base,merged_records='bad')],
            [dict(base,merged_records=[None])],
            [dict(base,merged_records=[dict(base,id='E1')])],
            [base,dict(base)],
            [dict(base,merged_records=[dict(base,id='NEST') ,
                                        dict(base,id='NEST')])],
            [dict(base,merged_records=[dict(base,id='NEST',
                                            merged_records=[{'id':'NEST'}])])],
        ]
        for evidence in malformed:
            with self.subTest(evidence=evidence):
                evidence_list=evidence if isinstance(evidence,list) else [evidence]
                with self.assertRaises((ValueError,jsonschema.ValidationError)):
                    deduplicate(evidence_list)
                run=dict(roles=['PM'],evidence=evidence_list,findings=[],
                         no_findings_roles=['PM'])
                try:
                    run_result=validate_run(run)
                    self.assertFalse(run_result['valid'])
                except (ValueError,jsonschema.ValidationError):
                    pass
                state=dict(version='1.2.2',run_id='R1',date='2026-01-01',
                           scope='test',roles=['PM'],evidence=evidence_list,
                           findings=[],no_findings_roles=['PM'],challenges=[],
                           alternatives=[],open_questions=[],limitations=[])
                with self.assertRaises((ValueError,jsonschema.ValidationError)):
                    validate_state(state)

    def test_duplicate_finding_identifier_is_isolated(self):
        evidence=[dict(id='E1',claim='synthetic',sources=['S1'],status='reported')]
        findings=[
            dict(id='F1',role='PM',kind='reported',statement='first',evidence_ids=['E1']),
            dict(id='F1',role='PM',kind='reported',statement='second',evidence_ids=['E1']),
        ]
        result=validate_run(dict(roles=['PM'],evidence=evidence,findings=findings,
                                 no_findings_roles=[]))
        self.assertFalse(result['valid'])
        self.assertEqual(result['errors'],['INVALID_FINDING_ID'])

    def test_hypothesis_without_evidence_is_structurally_allowed(self):
        result=validate_run(dict(
            roles=['PM'],evidence=[],
            findings=[dict(id='F1',role='PM',kind='hypothesis',
                           statement='Synthetic unverified possibility',
                           evidence_ids=[])],
            no_findings_roles=[],
        ))
        self.assertTrue(result['valid'],result['errors'])

    def test_state_rejects_dangling_evidence_references_in_all_review_collections(self):
        base=dict(version='1.2.2',run_id='R1',date='2026-01-01',scope='test',
                  roles=[],evidence=[],findings=[],no_findings_roles=[],
                  challenges=[],alternatives=[],open_questions=[],limitations=[])
        for collection in ('challenges','alternatives','open_questions'):
            for reference_field in ('evidence_ids','finding_ids'):
                state=__import__('copy').deepcopy(base)
                state[collection]=[{reference_field:['MISSING']}]
                with self.subTest(collection=collection,reference=reference_field):
                    with self.assertRaises(ValueError):
                        validate_state(state)

    def test_inactive_only_reference_cycle_is_rejected_as_cycle(self):
        from validation import remap_references
        evidence=[
            dict(id='A',claim='A',sources=['A'],status='observed',
                 merged_records=[
                     dict(id='B',claim='B',sources=['B'],status='observed'),
                     dict(id='C',claim='C',sources=['C'],status='observed'),
                 ]),
        ]
        data=dict(evidence=evidence,findings=[{'evidence_ids':['B']}])
        _,errors=remap_references(data,{'B':'C','C':'B'})
        codes=[error['code'] for error in errors]
        self.assertIn('CYCLIC_REMAP',codes)
        self.assertNotIn('ACTIVE_REMAP_SOURCE',codes)

    def test_complete_routed_synthetic_tas_export_import_roundtrip(self):
        thesis='Thesis fixture: role-specific findings remain linked to source evidence.'
        antithesis='Antithesis fixture: a counterargument tests the thesis against the same source.'
        synthesis='Synthesis fixture: retain the supported conclusion and unresolved dissent.'
        roles=route('full')
        self.assertEqual(roles,ROLES)
        evidence=[dict(id='E1',claim='Synthetic shared observation',sources=['S1'],
                       status='reported')]
        findings=[
            dict(id='F-'+role,role=role,kind='reported',statement=thesis,
                 evidence_ids=['E1'])
            for role in roles
        ]
        state=dict(
            version='1.2.2',run_id='synthetic-tas',date='2026-01-01',
            scope='automated synthetic acceptance',roles=roles,evidence=evidence,
            findings=findings,no_findings_roles=[],
            challenges=[dict(id='C1',statement=antithesis,evidence_ids=['E1'],
                             finding_ids=['F-SEC'])],
            alternatives=[dict(id='A1',summary=synthesis,evidence_ids=['E1'],
                               finding_ids=['F-BO','F-SEC'])],
            open_questions=[dict(id='Q1',question='Synthetic unresolved question',
                                 evidence_ids=['E1'],finding_ids=['F-SEC'])],
            limitations=['Synthetic fixture; not live behavioral acceptance.'],
            tas={'thesis':thesis,'antithesis':antithesis,'synthesis':synthesis},
            routing=route_result('full'),
        )
        self.assertTrue(validate_run({key:state[key] for key in
                                      ('roles','evidence','findings','no_findings_roles')})['valid'])
        self.assertTrue(validate_state(state))
        imported=json.loads(json.dumps(state))
        self.assertEqual(imported,state)
        self.assertEqual(imported['roles'],ROLES)
        self.assertEqual(imported['challenges'][0]['evidence_ids'],['E1'])
        self.assertEqual(imported['challenges'][0]['finding_ids'],['F-SEC'])
        self.assertEqual(imported['alternatives'][0]['finding_ids'],['F-BO','F-SEC'])
        self.assertEqual(imported['open_questions'][0]['evidence_ids'],['E1'])
        self.assertEqual(imported['tas'],state['tas'])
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

    def test_role_schema_and_configuration_share_all_personas(self):
        root=Path(__file__).resolve().parents[1]
        configuration=json.loads((root/'assets'/'configuration.json').read_text())
        definitions=json.loads((root/'assets'/'structural-definitions.json').read_text())
        self.assertEqual(definitions['$defs']['role']['enum'],configuration['roles'])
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
    def test_invalid_status_type_is_reported_without_type_error(self):
        invalid=dict(id='E1',claim='test',sources=['S1'],status=['reported'])
        self.assertTrue(validate_evidence_records([invalid]))
        with self.assertRaises(ValueError):
            deduplicate([invalid])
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
        data={'evidence':[dict(record,id='E1',merged_records=[dict(nested,id='E2')])],
              'findings':[{'id':'F1','evidence_ids':['E2','E2','E1']}]}
        remapped=remap_evidence_references(data,{'E2':'E1'})
        self.assertEqual(remapped['findings'][0]['evidence_ids'],['E1'])
        left=dict(id='L1',claim='duplicate',entity='A',event_date='2026-01-01',
                  scope='test',status='observed',event_id='I1',sources=['SL'],
                  merged_records=[dict(id='N1',claim='nested left',sources=['SNL'],status='reported')])
        right=dict(id='L2',claim='duplicate',entity='A',event_date='2026-01-01',
                   scope='test',status='observed',event_id='I1',sources=['SR'],
                   merged_records=[dict(id='N2',claim='nested right',sources=['SNR'],status='reported')])
        merged=deduplicate([left,right])
        self.assertEqual([item['id'] for item in merged['evidence'][0]['merged_records']],
                         ['N1','L2'])
        self.assertEqual(merged['evidence'][0]['merged_records'][1]['merged_records'][0]['id'],'N2')
    def test_remap_cycles_and_dangling_targets(self):
        data={'evidence':[{'id':'E1','claim':'test','sources':['S1'],'status':'observed'}]}
        with self.assertRaises(ValueError): remap_evidence_references(data,{'E2':'E3'})
        with self.assertRaises(ValueError): remap_evidence_references(data,{'E1':'E2','E2':'E1'})
        active=dict(evidence=[{'id':i,'claim':'test','sources':[i],'status':'observed'}
                              for i in ('A','B')],
                    findings=[{'id':'F1','evidence_ids':['B','X']}])
        with self.assertRaises(ValueError): remap_evidence_references(active,{'B':'A'})
        with self.assertRaises(ValueError): remap_evidence_references(active,{'C':'A'})
        transitive=dict(evidence=[{'id':'A','claim':'test','sources':['A'],'status':'observed',
                                   'merged_records':[{'id':'B','claim':'test','sources':['B'],
                                                      'status':'observed','merged_records':[
                                                          {'id':'C','claim':'test','sources':['C'],
                                                           'status':'observed'}]}]}],
                        findings=[{'id':'F1','evidence_ids':['C']}],
                        extension={'evidence_ids':['C']})
        remapped=remap_evidence_references(transitive,{'C':'B','B':'A'})
        self.assertEqual(remapped['findings'][0]['evidence_ids'],['A'])
        self.assertEqual(remapped['extension']['evidence_ids'],['C'])
        with self.assertRaises(ValueError):
            remap_evidence_references(transitive,{'C':[]})
        with self.assertRaises(ValueError):
            remap_evidence_references(transitive,{'C':'B','B':[]})

    def test_remap_requires_merge_provenance_ownership(self):
        from copy import deepcopy
        def evidence(eid, merged=()):
            record=dict(id=eid,claim=eid,sources=[eid],status='observed')
            if merged:
                record['merged_records']=list(merged)
            return record

        a=dict(id='A',claim='same',entity='entity',event_date='2026-01-01',
               scope='scope',status='observed',event_id='event',sources=['A'])
        b=dict(a,id='B',sources=['B'])
        merged=deduplicate([a,b])
        self.assertEqual(merged['merge_map'],{'B':'A'})
        valid=dict(evidence=merged['evidence'],
                   findings=[{'id':'F1','evidence_ids':['B']}])
        self.assertEqual(remap_evidence_references(valid,merged['merge_map'])['findings'][0]['evidence_ids'],['A'])

        unrelated=dict(evidence=merged['evidence']+[evidence('C')],
                       findings=[{'id':'F1','evidence_ids':['B']}])
        original=deepcopy(unrelated)
        with self.assertRaises(ValueError):
            remap_evidence_references(unrelated,{'B':'C'})
        self.assertEqual(unrelated,original)
        with self.assertRaises(ValueError):
            validate_state(dict(
                version='1.2.2',run_id='R1',date='2026-01-01',scope='test',
                roles=['PM'],evidence=unrelated['evidence'],
                findings=[dict(id='F1',role='PM',kind='reported',
                               statement='synthetic',evidence_ids=['B'])],
                no_findings_roles=[],challenges=[],alternatives=[],
                open_questions=[],limitations=[],
            ))

    def test_remap_transitive_ownership_and_conflicts(self):
        def evidence(eid, merged=()):
            record=dict(id=eid,claim=eid,sources=[eid],status='observed')
            if merged:
                record['merged_records']=list(merged)
            return record

        chain=dict(evidence=[evidence('A',[evidence('B',[evidence('C')])]),
                             evidence('X')],
                   findings=[{'id':'F1','evidence_ids':['C']}])
        valid=remap_evidence_references(chain,{'C':'B','B':'A'})
        self.assertEqual(valid['findings'][0]['evidence_ids'],['A'])
        with self.assertRaises(ValueError):
            remap_evidence_references(chain,{'C':'B','B':'X'})
        with self.assertRaises(ValueError):
            remap_evidence_references(chain,{'C':'B','B':'C'})
        with self.assertRaises(ValueError):
            remap_evidence_references(chain,{'C':'MISSING'})

        ambiguous=dict(evidence=[evidence('A',[evidence('B')]),
                                 evidence('X',[evidence('B')])],
                       findings=[{'id':'F1','evidence_ids':['B']}])
        with self.assertRaises(ValueError):
            remap_evidence_references(ambiguous,{'B':'A'})

    def test_remap_all_supported_collections_is_transactional(self):
        from copy import deepcopy
        evidence=dict(id='A',claim='A',sources=['A'],status='observed',
                     merged_records=[dict(id='B',claim='B',sources=['B'],
                                          status='observed')])
        data=dict(
            evidence=[evidence],
            findings=[{'evidence_ids':['B']}],
            challenges=[{'evidence_ids':['B']}],
            alternatives=[{'evidence_ids':['B']}],
            open_questions=[{'evidence_ids':['B']}],
            extension={'evidence_ids':['B'],'nested':{'keep':True}},
        )
        original=deepcopy(data)
        result=remap_evidence_references(data,{'B':'A'})
        for field in ('findings','challenges','alternatives','open_questions'):
            self.assertEqual(result[field][0]['evidence_ids'],['A'])
        self.assertEqual(result['extension'],data['extension'])
        self.assertEqual(data,original)

        invalid=deepcopy(data)
        invalid['findings'][0]['evidence_ids']=['B']
        invalid['challenges'][0]['evidence_ids']=['DANGLING']
        original=deepcopy(invalid)
        from validation import remap_references
        unchanged,errors=remap_references(invalid,{'B':'A'})
        self.assertTrue(errors)
        self.assertEqual(unchanged,original)
        self.assertEqual(invalid,original)

    def test_cli_rejects_duplicate_json_mapping_keys(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        payload=('{"data":{"evidence":[{"id":"A","claim":"A","sources":["A"],'
                 '"status":"observed","merged_records":[{"id":"B","claim":"B",'
                 '"sources":["B"],"status":"observed"}]},{"id":"C","claim":"C",'
                 '"sources":["C"],"status":"observed"}],"findings":'
                 '[{"evidence_ids":["B"]}]},"merge_map":{"B":"A","B":"C"}}')
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'duplicate.json'
            path.write_text(payload,encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'remap-references',str(path)],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(json.loads(result.stdout)['error_type'],'DUPLICATE_JSON_KEY')
    def test_strict_state_rejects_malformed_references_and_coverage(self):
        evidence=[dict(id='E1',claim='test',sources=['S1'],status='observed')]
        findings=[dict(id='F1',role='SM',kind='fact',statement='test',evidence_ids=['E1'])]
        state=dict(version='1.2.2',run_id='R1',date='2026-01-01',scope='test',roles=['SM'],evidence=evidence,findings=findings,no_findings_roles=[],challenges=[],alternatives=[],open_questions=[],limitations=['limited'])
        self.assertTrue(validate_state(state))
        state['findings'][0]['evidence_ids']=['E2']
        with self.assertRaises(ValueError): validate_state(state)
        state['findings'][0]['evidence_ids']=['E1'];state['roles']=[];state['no_findings_roles']=[]
        with self.assertRaises(ValueError): validate_state(state)
        state['roles']=['SM'];state['no_findings_roles']=['SM']
        for date in ('2026-1-2','2026-02-30'):
            state['date']=date
            with self.assertRaises((ValueError, __import__('jsonschema').ValidationError)):
                validate_state(state)
    def test_migration_roundtrip_and_unknown_version(self):
        for version in ('1.0.0','1.1.0','1.1.2','1.2.0','1.2.1'):
            state=dict(version=version,run_id='R1',date='2026-01-01',scope='test',roles=['PM'],evidence=[],findings=[],challenges=[],alternatives=[],open_questions=[],limitations=[])
            migrated,status=migrate_state(state)
            self.assertEqual(state['version'],version)
            self.assertEqual(migrated,state)
            self.assertEqual(status['migration_status'],'review_required')
            self.assertFalse(status['target_validated'])
        unknown=dict(version='9.9.9')
        migrated,status=migrate_state(unknown)
        self.assertIsNone(migrated)
        self.assertEqual(status['migration_status'],'source_invalid')

    def test_migration_validates_target_and_is_idempotent(self):
        state=dict(version='1.2.1',run_id='R1',date='2026-01-01',scope='test',
                   roles=['PM'],evidence=[],
                   findings=[dict(id='F1',role='PM',kind='recommendation',
                                  statement='supported historical finding',
                                  evidence_ids=[])],
                   challenges=[],alternatives=[],open_questions=[],limitations=[],
                   extension={'source':'synthetic'})
        original=__import__('copy').deepcopy(state)
        migrated,status=migrate_state(state)
        self.assertEqual(status['migration_status'],'migrated_and_strict_valid')
        self.assertTrue(status['source_validated'])
        self.assertTrue(status['target_validated'])
        self.assertEqual(migrated['version'],'1.2.2')
        self.assertEqual(migrated['migration_provenance']['source_version'],'1.2.1')
        self.assertEqual(migrated['no_findings_roles'],[])
        self.assertEqual(migrated['extension'],{'source':'synthetic'})
        self.assertTrue(validate_state(migrated))
        self.assertEqual(state,original)
        repeated,repeated_status=migrate_state(migrated)
        self.assertEqual(repeated,migrated)
        self.assertEqual(repeated_status['migration_status'],'already_current')

    def test_current_migration_source_flags_match_validation_result(self):
        current=dict(version='1.2.2',run_id='R1',date='2026-01-01',scope='test',
                     roles=[],evidence=[],findings=[],no_findings_roles=[],
                     challenges=[],alternatives=[],open_questions=[],limitations=[])
        migrated,status=migrate_state(current)
        self.assertEqual(migrated,current)
        self.assertEqual(status['migration_status'],'already_current')
        self.assertTrue(status['source_validated'])
        self.assertTrue(status['target_validated'])

        invalid=dict(current)
        invalid.pop('date')
        migrated,status=migrate_state(invalid)
        self.assertIsNone(migrated)
        self.assertEqual(status['migration_status'],'source_invalid')
        self.assertFalse(status['source_validated'])
        self.assertFalse(status['target_validated'])

    def test_state_cli_distinguishes_schema_logical_unknown_and_unavailable(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        states={
            'schema':{'version':'1.2.2'},
            'logical':dict(version='1.2.2',run_id='R1',date='2026-01-01',
                           scope='test',roles=['PM'],evidence=[],findings=[],
                           no_findings_roles=[],challenges=[],alternatives=[],
                           open_questions=[],limitations=[]),
            'unknown':{'version':'9.9.9'},
        }
        with tempfile.TemporaryDirectory() as td:
            for name,state in states.items():
                path=Path(td)/(name+'.json')
                path.write_text(json.dumps(state),encoding='utf-8')
                result=subprocess.run([sys.executable,str(script),'validate-state',str(path)],
                                      capture_output=True,text=True)
                self.assertEqual(result.returncode,1)
                output=json.loads(result.stdout)
                self.assertEqual(output['error_code'],
                                 'SCHEMA_VALIDATION_FAILED' if name=='schema'
                                 else 'LOGICAL_VALIDATION_FAILED' if name=='logical'
                                 else 'UNKNOWN_VERSION')
                self.assertNotIn('R1',result.stdout)
            path=Path(td)/'unavailable.json'
            path.write_text(json.dumps(states['schema']),encoding='utf-8')
            unavailable=subprocess.run([sys.executable,'-S',str(script),
                                        'validate-state',str(path)],
                                       capture_output=True,text=True)
            self.assertEqual(unavailable.returncode,1)
            self.assertEqual(json.loads(unavailable.stdout)['error_code'],
                             'VALIDATION_DEPENDENCY_MISSING')

    def test_basic_route_api_accepts_sets_without_jsonschema(self):
        root=Path(__file__).resolve().parents[1]
        code=('import sys; sys.path.insert(0,sys.argv[1]); '
              'from structured import route; '
              'assert route("manual",manual={"QA","PM"}) == ["PM","QA"]; '
              'assert route("selective",domains={"capacity","business"}) == '
              '["PM","PO","SM","SD","BO"]; print("ok")')
        result=subprocess.run([sys.executable,'-S','-c',code,
                               str(root/'scripts')],
                              capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout.strip(),'ok')

        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'route.json'
            path.write_text(json.dumps({'mode':'manual','manual':['QA']}),
                            encoding='utf-8')
            detailed=subprocess.run(
                [sys.executable,'-S',str(root/'scripts'/'structured.py'),
                 'route-detail',str(path)],
                capture_output=True,text=True,
            )
            self.assertNotEqual(detailed.returncode,0)
            self.assertIn('VALIDATION_DEPENDENCY_MISSING',detailed.stdout)

    def test_validate_run_preserves_schema_exception_api(self):
        import jsonschema
        with self.assertRaises(jsonschema.ValidationError):
            validate_run({})

    def test_validate_run_cli_schema_logical_and_dependency_diagnostics(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        cases={
            'schema':{},
            'logical':dict(roles=['PM'],evidence=[],
                           findings=[],no_findings_roles=[]),
            'success':dict(roles=['PM'],evidence=[],
                           findings=[],no_findings_roles=['PM']),
        }
        with tempfile.TemporaryDirectory() as td:
            for name,payload in cases.items():
                path=Path(td)/(name+'.json')
                path.write_text(json.dumps(payload),encoding='utf-8')
                result=subprocess.run([sys.executable,str(script),
                                       'validate-run',str(path)],
                                      capture_output=True,text=True)
                output=json.loads(result.stdout)
                if name=='schema':
                    self.assertEqual(result.returncode,1)
                    self.assertEqual(output['error_code'],'SCHEMA_VALIDATION_FAILED')
                elif name=='logical':
                    self.assertEqual(result.returncode,1)
                    self.assertEqual(output['error_code'],'LOGICAL_VALIDATION_FAILED')
                else:
                    self.assertEqual(result.returncode,0)
                    self.assertTrue(output['valid'])
            path=Path(td)/'dependency.json'
            path.write_text(json.dumps(cases['schema']),encoding='utf-8')
            unavailable=subprocess.run([sys.executable,'-S',str(script),
                                        'validate-run',str(path)],
                                       capture_output=True,text=True)
            self.assertEqual(unavailable.returncode,1)
            self.assertEqual(json.loads(unavailable.stdout)['error_code'],
                             'VALIDATION_DEPENDENCY_MISSING')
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
        ignored=route_result('full',domains=['capacity'])
        self.assertEqual(ignored['domains'],[])
        self.assertEqual(route('full',domains=None,manual=None,affected=None,counter=None),ROLES)
        self.assertEqual(route('full',domains=['not-a-domain']),ROLES)
        self.assertEqual(route('context',manual=['not-a-role']),[])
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
    def test_routing_result_rejects_duplicate_and_inconsistent_decisions(self):
        import jsonschema
        from structured import validate_routing_result
        trace=route_result('full')
        trace['decisions'][-1]=dict(trace['decisions'][0])
        with self.assertRaises(jsonschema.ValidationError): validate_routing_result(trace)
        trace=route_result('selective',domains=['capacity'])
        trace['roles']=['QA']
        with self.assertRaises(ValueError): validate_routing_result(trace)

    def test_routing_result_rejects_unproducible_traces(self):
        from structured import validate_routing_result

        manual=route_result('manual',manual=['QA'])
        manual['roles']=[]
        for decision in manual['decisions']:
            decision['selected']=False
            decision['reason_codes']=['not_manually_selected']
        with self.assertRaises(ValueError):
            validate_routing_result(manual)

        selective=route_result('selective',domains=['capacity'])
        selective['domains']=[]
        selective['roles']=[]
        for decision in selective['decisions']:
            decision['selected']=False
            decision.pop('matching_domains',None)
            decision['reason_codes']=['no_matching_rule']
        with self.assertRaises(ValueError):
            validate_routing_result(selective)

        nonselective=route_result('full')
        nonselective['domains']=['capacity']
        for decision in nonselective['decisions']:
            if decision['role'] in ('SM','SD'):
                decision['matching_domains']=['capacity']
        with self.assertRaises(ValueError):
            validate_routing_result(nonselective)

        mismatched=route_result('selective',domains=['capacity'])
        next(d for d in mismatched['decisions'] if d['role']=='SM')[
            'matching_domains']=['business']
        with self.assertRaises(ValueError):
            validate_routing_result(mismatched)

    def test_routing_trace_normalizes_domains_and_accepts_frozenset_selectors(self):
        from structured import validate_routing_result
        trace=route_result('selective',
                           domains=['capacity','business'])
        reversed_trace=__import__('copy').deepcopy(trace)
        reversed_trace['domains']=list(reversed(trace['domains']))
        self.assertTrue(validate_routing_result(reversed_trace))

        manual=route_result('manual',manual=frozenset({'SEC','BO'}))
        self.assertTrue(validate_routing_result(manual,
                                               manual=frozenset({'SEC','BO'})))

        mismatched=route_result('selective',domains=['capacity'])
        next(d for d in mismatched['decisions'] if d['role']=='SM')[
            'reason_codes']=['counter_perspective']
        with self.assertRaises(ValueError):
            validate_routing_result(mismatched)
    def test_exhaustive_routing_subsets_preserve_baseline_contract(self):
        baseline_routes={
            'business':['PM','PO','BO'],
            'strategic_business':['PM','BO'],
            'cybersecurity':['SA','SD','SEC'],
            'flow':['RTE','SM'],
            'architecture':['SA','SD'],
            'implementation':['SD','JD','PO'],
            'capacity':['SM','SD'],
            'operations':['OP','SD'],
            'quality':['QA','SD'],
            'knowledge':['JD','SM'],
            'documentation':['OP','QA','JD'],
            'infrastructure':['IS','SA'],
        }
        from structured import ROUTES
        self.assertEqual(ROUTES,baseline_routes)
        domains=list(baseline_routes)
        checked=0
        for mask in range(1,1<<len(domains)):
            selected_domains=[domain for bit,domain in enumerate(domains) if mask & (1<<bit)]
            expected={role for domain in selected_domains for role in baseline_routes[domain]}
            result=route_result('selective',domains=selected_domains)
            self.assertEqual(route('selective',domains=selected_domains),
                             [role for role in ROLES if role in expected])
            self.assertEqual(result['roles'],[role for role in ROLES if role in expected])
            for decision in result['decisions']:
                relevant=sorted(domain for domain in selected_domains
                                if decision['role'] in baseline_routes[domain])
                self.assertEqual(decision['selected'],decision['role'] in expected)
                self.assertEqual(decision.get('matching_domains',[]),relevant)
                self.assertEqual(decision['reason_codes'],
                                 ['domain_match'] if relevant else ['no_matching_rule'])
            checked+=1
        for mask in range(1,1<<len(ROLES)):
            selected=[role for bit,role in enumerate(ROLES) if mask & (1<<bit)]
            result=route_result('manual',manual=selected)
            self.assertEqual(route('manual',manual=selected),selected)
            self.assertEqual(result['roles'],selected)
            for decision in result['decisions']:
                self.assertEqual(decision['selected'],decision['role'] in selected)
                self.assertEqual(decision['reason_codes'],
                                 ['manual_selection'] if decision['selected']
                                 else ['not_manually_selected'])
            checked+=1
        self.assertEqual(checked,8190)
    def test_cli_sanitized_output_and_exit_codes(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            valid=td/'valid.json'; valid.write_text(json.dumps({'mode':'selective','domains':['capacity']}),encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'route-detail',str(valid)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0)
            self.assertEqual(result.stderr,'')
            self.assertEqual(len(json.loads(result.stdout)['decisions']),12)
            bad=td/'bad.json'; bad.write_text(json.dumps({'mode':'selective','domains':['secret-SENTINEL']}),encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'route-detail',str(bad)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(result.stderr,'')
            self.assertNotIn('secret-SENTINEL',result.stdout)
            malformed=td/'malformed.json'; malformed.write_text('{secret-SENTINEL',encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'validate-state',str(malformed)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(result.stderr,'')
            self.assertNotIn('secret-SENTINEL',result.stdout)
            missing=td/'missing.json'
            result=subprocess.run([sys.executable,str(script),'validate-state',str(missing)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(result.stderr,'')
    def test_invalid_migration_cli_fails_without_echoing_input(self):
        script=Path(__file__).resolve().parents[1]/'scripts'/'structured.py'
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'invalid.json'
            path.write_text(json.dumps({'version':'9','extra':'SECRET-SENTINEL'}),encoding='utf-8')
            result=subprocess.run([sys.executable,str(script),'migrate-state',str(path)],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(result.stderr,'')
            self.assertNotIn('SECRET-SENTINEL',result.stdout)
            self.assertIsNone(json.loads(result.stdout)['migrated'])

    def test_complete_structural_import_export_flow(self):
        from structured import remap_evidence_references
        evidence=[
            dict(id='E1',claim='Synthetic outage',entity='Service A',
                 event_date='2026-01-01',scope='test',status='reported',
                 event_id='I1',sources=['S1']),
            dict(id='E2',claim='Synthetic outage',entity='Service A',
                 event_date='2026-01-01',scope='test',status='reported',
                 event_id='I1',sources=['S2']),
        ]
        roles=route('selective',domains=['cybersecurity'])
        self.assertEqual(roles,['SA','SD','SEC'])
        deduped=deduplicate(evidence)
        run={
            'roles':['SEC'],
            'evidence':deduped['evidence'],
            'findings':[dict(id='F1',role='SEC',kind='reported',
                             statement='Synthetic security observation',
                             evidence_ids=['E2'])],
            'no_findings_roles':[],
        }
        remapped=remap_evidence_references(run,deduped['merge_map'])
        self.assertTrue(validate_run(remapped)['valid'])
        state=dict(version='1.2.2',run_id='synthetic',date='2026-01-01',
                   scope='test',roles=remapped['roles'],
                   evidence=remapped['evidence'],findings=remapped['findings'],
                   no_findings_roles=remapped['no_findings_roles'],
                   challenges=[],alternatives=[],open_questions=[],limitations=[])
        serialized=json.loads(json.dumps(state))
        self.assertTrue(validate_state(serialized))

    def test_complete_routed_merge_remap_tas_import_export_roundtrip(self):
        evidence=[
            dict(id='E1',claim='Synthetic complete event',entity='System',
                 event_date='2026-01-01',scope='test',status='reported',
                 event_id='I1',sources=['S1']),
            dict(id='E2',claim='Synthetic complete event',entity='System',
                 event_date='2026-01-01',scope='test',status='reported',
                 event_id='I1',sources=['S2']),
        ]
        roles=route('full')
        deduped=deduplicate(evidence)
        self.assertEqual(deduped['merge_map'],{'E2':'E1'})
        thesis='Fixed thesis for complete routed structural integration.'
        antithesis='Fixed antithesis challenges the thesis.'
        synthesis='Fixed synthesis preserves dissent and supported evidence.'
        run=dict(
            roles=roles,
            evidence=deduped['evidence'],
            findings=[
                dict(id='F-'+role,role=role,kind='reported',
                     statement='Fixed role finding',
                     evidence_ids=['E2'])
                for role in roles
            ],
            no_findings_roles=[],
            challenges=[dict(id='C1',statement=antithesis,
                             evidence_ids=['E2'],finding_ids=['F-SEC'])],
            alternatives=[dict(id='A1',summary=synthesis,
                               evidence_ids=['E2'],
                               finding_ids=['F-BO','F-SEC'])],
            open_questions=[dict(id='Q1',question='Fixed open question',
                                 evidence_ids=['E2'],finding_ids=['F-SEC'])],
            tas={'thesis':thesis,'antithesis':antithesis,'synthesis':synthesis},
        )
        remapped=remap_evidence_references(run,deduped['merge_map'])
        self.assertTrue(validate_run(remapped)['valid'])
        for collection in ('findings','challenges','alternatives','open_questions'):
            items=remapped[collection]
            for item in items:
                self.assertEqual(item['evidence_ids'],['E1'])
        state=dict(version='1.2.2',run_id='complete-tas',date='2026-01-01',
                   scope='test',roles=remapped['roles'],
                   evidence=remapped['evidence'],findings=remapped['findings'],
                   no_findings_roles=[],challenges=remapped['challenges'],
                   alternatives=remapped['alternatives'],
                   open_questions=remapped['open_questions'],
                   limitations=['Synthetic fixture only'],tas=remapped['tas'])
        self.assertTrue(validate_state(state))
        imported=json.loads(json.dumps(state))
        self.assertEqual(imported,state)
        self.assertTrue(validate_state(imported))
if __name__=='__main__': unittest.main()
