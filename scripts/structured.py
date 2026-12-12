"""Offline structural checks; no model calls or external storage."""
import argparse
import json
from pathlib import Path
import copy

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'assets/configuration.json').read_text())
ROLES = CONFIG['roles']
ROUTES = {'business':['PM','PO','BO'], 'strategic_business':['PM','BO'], 'cybersecurity':['SA','SD','SEC'], 'flow':['RTE','SM'], 'architecture':['SA','SD'], 'implementation':['SD','JD','PO'], 'capacity':['SM','SD'], 'operations':['OP','SD'], 'quality':['QA','SD'], 'knowledge':['JD','SM'], 'documentation':['OP','QA','JD'], 'infrastructure':['IS','SA']}
if __package__:
    from .validation import validate_evidence_records, remap_references, validate_remap_mapping
    from .migration import SUPPORTED_VERSIONS, PERSONA_LIMITED_VERSIONS, migration_status, migrate_state
else:
    from validation import validate_evidence_records, remap_references, validate_remap_mapping
    from migration import SUPPORTED_VERSIONS, PERSONA_LIMITED_VERSIONS, migration_status, migrate_state


ROUTING_CODES = {
    'domain_match', 'affected_practitioner', 'counter_perspective',
    'manual_selection', 'full_mode', 'context_only', 'no_matching_rule',
    'not_manually_selected'
}


def _sanitize_issue(code, path):
    return {'code': code, 'path': path}


def _schema_errors(instance, schema_name):
    """Validate against bundled Draft 2020-12 schemas without network resolution."""
    try:
        import jsonschema
        from jsonschema.validators import validator_for
        schema = json.loads((ROOT/'assets'/schema_name).read_text(encoding='utf-8'))
        jsonschema.Draft202012Validator.check_schema(schema)
        cls = validator_for(schema)
        cls.check_schema(schema)
        errors = []
        for error in cls(schema).iter_errors(instance):
            parts = []
            for part in list(error.absolute_path):
                parts.append(str(part))
            errors.append(_sanitize_issue('SCHEMA_' + error.validator.upper().replace('-', '_'), '/'.join(parts) or '$'))
        return errors
    except ImportError:
        return [_sanitize_issue('VALIDATION_DEPENDENCY_MISSING', '$')]
    except Exception:
        return [_sanitize_issue('SCHEMA_VALIDATION_ERROR', '$')]


def route_result(mode, domains=(), manual=(), affected=(), counter=()):
    """Return one deterministic routing decision per configured role."""
    if not isinstance(mode, str):
        raise ValueError('Invalid mode')
    if mode not in ('full', 'context', 'manual', 'selective'):
        raise ValueError('Unknown mode')
    for name, value in (('domains', domains), ('manual', manual), ('affected', affected), ('counter', counter)):
        if not isinstance(value, (list, tuple)):
            raise ValueError('Invalid ' + name)
        if any(not isinstance(item, str) for item in value):
            raise ValueError('Invalid ' + name)

    domain_set = set(domains) if mode == 'selective' else set()
    unknown_domains = domain_set - set(ROUTES)
    if unknown_domains:
        raise ValueError('Unknown domain')
    manual_set = set(manual) if mode == 'manual' else set()
    affected_set = set(affected) if mode == 'selective' else set()
    counter_set = set(counter) if mode == 'selective' else set()
    if manual_set - set(ROLES):
        raise ValueError('Unknown role')
    if affected_set - set(ROLES):
        raise ValueError('Unknown role')
    if counter_set - set(ROLES):
        raise ValueError('Unknown role')

    decisions = []
    selected_set = set()
    reasons_by_role = {}
    domain_by_role = {}

    if mode == 'full':
        selected_set = set(ROLES)
    elif mode == 'manual':
        selected_set = manual_set
    elif mode == 'selective':
        for domain in domains:
            for role in ROUTES[domain]:
                domain_by_role.setdefault(role, []).append(domain)
        selected_set |= set(domain_by_role)
        selected_set |= affected_set
        selected_set |= counter_set
    if mode == 'manual' and not selected_set:
        raise ValueError('Invalid or empty role selection')
    if mode == 'selective' and not selected_set:
        raise ValueError('Invalid or empty role selection')

    for role in ROLES:
        if mode == 'full':
            reasons = ['full_mode']
        elif mode == 'context':
            reasons = ['context_only']
        elif mode == 'manual':
            reasons = ['manual_selection'] if role in selected_set else ['not_manually_selected']
        else:
            reasons = []
            if role in domain_by_role:
                reasons.append('domain_match')
            if role in affected_set:
                reasons.append('affected_practitioner')
            if role in counter_set:
                reasons.append('counter_perspective')
            if not reasons:
                reasons.append('no_matching_rule')
        reasons_by_role[role] = reasons
        entry = {'role': role, 'selected': role in selected_set, 'reason_codes': reasons}
        if role in domain_by_role:
            entry['matching_domains'] = sorted(set(domain_by_role[role]))
        decisions.append(entry)

    roles = [entry['role'] for entry in decisions if entry['selected']]
    return {'mode': mode, 'domains': sorted(set(domains)), 'roles': roles, 'decisions': decisions}

def route(mode, domains=(), manual=(), affected=(), counter=()):
    if mode == 'full': return ROLES[:]
    if mode == 'context': return []
    return route_result(mode, domains, manual, affected, counter)['roles']

def deduplicate(records):
    if not isinstance(records, list):
        raise ValueError('Invalid evidence list')
    evidence_errors = validate_evidence_records(records)
    if evidence_errors:
        raise ValueError('Invalid evidence')
    result, index, merges = [], {}, {}
    ids = set()
    for raw in records:
        r = copy.deepcopy(raw)
        if r['id'] in ids:
            raise ValueError('Invalid or duplicate evidence ID')
        ids.add(r['id'])
        fields = ('claim','entity','event_date','scope','status','event_id')
        # Unknown event identity must never cause recurring events to merge.
        key = tuple(r.get(f) for f in fields)
        if not all(isinstance(v,str) and v.strip() for v in key): key = None
        if key is not None and key in index:
            target = index[key]
            target['sources'] = sorted(set(target['sources'] + r['sources']))
            target['origins'] = sorted(set(target.get('origins',[]) + r.get('origins',[])))
            target.setdefault('merged_records',[]).append(copy.deepcopy(r))
            merges[r['id']] = target['id']
        else:
            result.append(r)
            if key is not None: index[key] = r
    return {'evidence':result,'merge_map':merges}


def remap_evidence_references(data, merge_map):
    surviving_ids = {e['id'] for e in data.get('evidence', []) if isinstance(e, dict) and isinstance(e.get('id'), str)}
    resolved, errors = validate_remap_mapping(merge_map, surviving_ids)
    if errors:
        raise ValueError('Invalid evidence remap')
    rewritten, remap_errors = remap_references(copy.deepcopy(data), resolved or {})
    if remap_errors:
        raise ValueError('Invalid evidence reference')
    return rewritten


def validate_state(state):
    if not isinstance(state, dict):
        raise ValueError('Invalid state')
    version = state.get('version')
    if version not in SUPPORTED_VERSIONS and version != '1.2.2':
        raise ValueError('Unknown state version')
    import jsonschema
    schema = json.loads((ROOT/'assets/analysis-state-schema.json').read_text(encoding='utf-8'))
    jsonschema.Draft202012Validator.check_schema(schema)
    cls = jsonschema.validators.validator_for(schema)
    cls.check_schema(schema)
    cls(schema).validate(state)

    if version not in SUPPORTED_VERSIONS:
        evidence_errors = validate_evidence_records(state.get('evidence', []))
        if evidence_errors:
            raise ValueError('Invalid evidence')
        _validate_strict_state(state)
        return True
    # Historical readability is deliberately less strict than strict 1.2.1/1.2.2 exports.
    if version in PERSONA_LIMITED_VERSIONS:
        disallowed = set(state.get('roles', [])) & {'BO', 'SEC'}
        if disallowed:
            raise ValueError('Invalid historical role')
    return True


def _validate_strict_state(state):
    for field in ('run_id', 'scope'):
        value = state.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError('Invalid state metadata')
    date = state.get('date')
    if not isinstance(date, str):
        raise ValueError('Invalid state date')
    try:
        from datetime import datetime
        datetime.strptime(date, '%Y-%m-%d')
    except Exception:
        raise ValueError('Invalid state date')
    evidence_errors = validate_evidence_records(state.get('evidence', []))
    if evidence_errors:
        raise ValueError('Invalid evidence')
    _validate_findings_and_coverage(
        state.get('roles', []),
        state.get('evidence', []),
        state.get('findings', []),
        state.get('no_findings_roles', [])
    )
    _validate_structural_references(state)


def _validate_findings_and_coverage(roles, evidence, findings, no_findings):
    if not isinstance(roles, list) or not isinstance(findings, list) or not isinstance(no_findings, list):
        raise ValueError('Invalid run structure')
    if any(role not in ROLES for role in roles):
        raise ValueError('Invalid role')
    if len(set(roles)) != len(roles):
        raise ValueError('Duplicate role')
    evidence_ids = {record['id'] for record in evidence if isinstance(record, dict) and isinstance(record.get('id'), str)}
    finding_ids = set()
    finding_roles = set()
    for finding in findings:
        if not isinstance(finding, dict):
            raise ValueError('Invalid finding')
        fid = finding.get('id')
        if not isinstance(fid, str) or not fid.strip() or fid in finding_ids:
            raise ValueError('Invalid finding ID')
        finding_ids.add(fid)
        role = finding.get('role')
        kind = finding.get('kind')
        statement = finding.get('statement')
        refs = finding.get('evidence_ids')
        if role not in ROLES or role not in roles:
            raise ValueError('Invalid finding role')
        if kind not in {'fact', 'reported', 'inference', 'hypothesis', 'recommendation'}:
            raise ValueError('Invalid finding kind')
        if not isinstance(statement, str) or not statement.strip():
            raise ValueError('Invalid finding statement')
        if not isinstance(refs, list) or len(set(refs)) != len(refs):
            raise ValueError('Invalid evidence references')
        if any(not isinstance(ref, str) or not ref.strip() or ref not in evidence_ids for ref in refs):
            raise ValueError('Dangling evidence reference')
        if kind in ('fact', 'reported', 'inference') and not refs:
            raise ValueError('Missing evidence')
        finding_roles.add(role)
    if len(set(no_findings)) != len(no_findings):
        raise ValueError('Duplicate no-findings role')
    if any(role not in ROLES or role not in roles for role in no_findings):
        raise ValueError('Invalid no-findings role')
    if finding_roles & set(no_findings):
        raise ValueError('Contradictory role coverage')
    if finding_roles | set(no_findings) != set(roles):
        raise ValueError('Role coverage mismatch')


def _validate_structural_references(state):
    evidence_ids = {record['id'] for record in state.get('evidence', []) if isinstance(record, dict)}
    finding_ids = {finding['id'] for finding in state.get('findings', []) if isinstance(finding, dict)}
    for collection_name in ('challenges', 'alternatives', 'open_questions'):
        collection = state.get(collection_name)
        if not isinstance(collection, list):
            raise ValueError('Invalid state collection')
        for item in collection:
            if not isinstance(item, dict):
                raise ValueError('Invalid state item')
            for key in ('evidence_ids', 'finding_ids'):
                if key in item:
                    refs = item[key]
                    if not isinstance(refs, list):
                        raise ValueError('Invalid state references')
                    if len(set(refs)) != len(refs):
                        raise ValueError('Duplicate state references')
                    known = evidence_ids if key == 'evidence_ids' else finding_ids
                    if any(ref not in known for ref in refs):
                        raise ValueError('Dangling state reference')

def validate_run(data):
    import jsonschema
    schema_errors = _schema_errors(data, 'structured-run-schema.json')
    if schema_errors:
        return {'valid':False,'errors':[e['code'] for e in schema_errors],'checks':'structural only',
                'validation_level':'strict','migration_status':'not_applicable'}
    errors=[]
    evidence=data['evidence']; findings=data['findings']; roles=data['roles']
    evidence_errors=validate_evidence_records(evidence)
    if evidence_errors:
        errors.extend([e['code'] for e in evidence_errors])
    eids={e['id'] for e in evidence}; fids={f['id'] for f in findings}
    if len(eids)!=len(evidence): errors.append('DUPLICATE_EVIDENCE_ID')
    if len(fids)!=len(findings): errors.append('DUPLICATE_FINDING_ID')
    if set(roles)!={f['role'] for f in findings}|set(data['no_findings_roles']): errors.append('ROLE_COVERAGE_MISMATCH')
    if {f['role'] for f in findings}&set(data['no_findings_roles']): errors.append('CONTRADICTORY_ROLE_COVERAGE')
    for f in findings:
        if not isinstance(f.get('evidence_ids'),list):
            errors.append('INVALID_EVIDENCE_REFERENCES')
        elif len(set(f['evidence_ids']))!=len(f['evidence_ids']):
            errors.append('DUPLICATE_EVIDENCE_REFERENCE')
        elif not set(f['evidence_ids'])<=eids:
            errors.append('DANGLING_EVIDENCE_REFERENCE')
        if f['kind'] in ('fact','reported','inference') and not f['evidence_ids']: errors.append('MISSING_EVIDENCE')
        if f['role'] not in roles: errors.append('INACTIVE_FINDING_ROLE')
    return {'valid':not errors,'errors':sorted(set(errors)),'checks':'structural only',
            'validation_level':'strict','migration_status':'not_applicable'}

def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=['route','deduplicate','validate-run','validate-state','route-detail','migrate-state','remap-references']); p.add_argument('input',type=Path); a=p.parse_args()
    try:
        d=json.loads(a.input.read_text(encoding='utf-8'))
        if a.command=='route': out={'roles':route(**d)}
        elif a.command=='route-detail':
            out=route_result(**d)
            routing_errors=_schema_errors(out,'routing-result-schema.json')
            if routing_errors:
                raise ValueError('Invalid routing result')
        elif a.command=='deduplicate': out=deduplicate(d)
        elif a.command=='remap-references':
            if not isinstance(d,dict) or 'data' not in d or 'merge_map' not in d:
                raise ValueError('Invalid remap input')
            out={'data':remap_evidence_references(d['data'],d['merge_map'])}
        elif a.command=='validate-run': out=validate_run(d)
        elif a.command=='migrate-state':
            migrated,status=migrate_state(d)
            out={'migrated':migrated,'status':status}
        else:
            if not isinstance(d,dict):
                raise ValueError('Invalid state')
            try:
                valid=validate_state(d)
            except Exception:
                out={'valid':False,'validation_level':'strict' if d.get('version') in ('1.2.1','1.2.2') else 'legacy',
                    'migration_status':migration_status(d),
                    'error_type':'LOGICAL_VALIDATION_ERROR'}
            else:
                out={'valid':valid,'validation_level':'strict' if d.get('version') in ('1.2.1','1.2.2') else 'legacy',
                    'migration_status':'ready_for_strict_review' if d.get('version')=='1.2.2' else
                    ('historical_readable' if d.get('version') in SUPPORTED_VERSIONS else 'unknown_version')}
        print(json.dumps(out,ensure_ascii=False,indent=2)); return 1 if out.get('valid') is False else 0
    except json.JSONDecodeError:
        print(json.dumps({'valid':False,'error_type':'MALFORMED_JSON'})); return 1
    except FileNotFoundError:
        print(json.dumps({'valid':False,'error_type':'INPUT_NOT_FOUND'})); return 1
    except ImportError:
        print(json.dumps({'valid':False,'error_type':'VALIDATION_DEPENDENCY_MISSING'})); return 1
    except Exception:
        print(json.dumps({'valid':False,'error_type':'VALIDATION_ERROR'})); return 1
if __name__=='__main__': raise SystemExit(main())
