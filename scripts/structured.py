"""Offline structural checks; no model calls or external storage."""
import argparse
import json
from pathlib import Path
import copy
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'assets/configuration.json').read_text())
ROLES = CONFIG['roles']
ROUTES = {'business':['PM','PO','BO'], 'strategic_business':['PM','BO'], 'cybersecurity':['SA','SD','SEC'], 'flow':['RTE','SM'], 'architecture':['SA','SD'], 'implementation':['SD','JD','PO'], 'capacity':['SM','SD'], 'operations':['OP','SD'], 'quality':['QA','SD'], 'knowledge':['JD','SM'], 'documentation':['OP','QA','JD'], 'infrastructure':['IS','SA']}


class DuplicateJSONKeyError(ValueError):
    pass


def _unique_json_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise DuplicateJSONKeyError()
        value[key] = item
    return value


if __package__:
    from .validation import (
        validate_evidence_records, remap_references, validate_finding_coverage,
        validate_historical_state, validate_current_state, validate_run_schema,
    )
    from .migration import SUPPORTED_VERSIONS, migrate_state
else:
    from validation import (
        validate_evidence_records, remap_references, validate_finding_coverage,
        validate_historical_state, validate_current_state, validate_run_schema,
    )
    from migration import SUPPORTED_VERSIONS, migrate_state


def route_result(mode, domains=(), manual=(), affected=(), counter=()):
    """Return one deterministic routing decision per configured role."""
    if not isinstance(mode, str):
        raise ValueError('Invalid mode')
    if mode not in ('full', 'context', 'manual', 'selective'):
        raise ValueError('Unknown mode')
    active_inputs = {
        'selective': (('domains', domains), ('affected', affected), ('counter', counter)),
        'manual': (('manual', manual),),
        'full': (),
        'context': (),
    }[mode]
    for name, value in active_inputs:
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
        entry = {'role': role, 'selected': role in selected_set, 'reason_codes': reasons}
        if role in domain_by_role:
            entry['matching_domains'] = sorted(set(domain_by_role[role]))
        decisions.append(entry)

    roles = [entry['role'] for entry in decisions if entry['selected']]
    result = {
        'mode': mode,
        'domains': sorted(domain_set),
        'roles': roles,
        'decisions': decisions,
    }
    validate_routing_result(result, manual_set, affected_set, counter_set)
    return result

def route(mode, domains=(), manual=(), affected=(), counter=()):
    return route_result(mode, domains, manual, affected, counter)['roles']


def validate_routing_result(result, manual=(), affected=(), counter=()):
    """Verify decision uniqueness, order, role list and explanations against active inputs."""
    _routing_validator().validate(result)
    if result['mode'] not in ('selective', 'full', 'manual', 'context'):
        raise ValueError('Invalid routing mode')
    if any(domain not in ROUTES for domain in result['domains']):
        raise ValueError('Invalid routing domain')
    for values in (manual, affected, counter):
        if not isinstance(values, (set, list, tuple)) or any(not isinstance(value, str) for value in values):
            raise ValueError('Invalid routing inputs')
        if set(values) - set(ROLES):
            raise ValueError('Invalid routing role')
    manual = set(manual) if result['mode'] == 'manual' else set()
    affected = set(affected) if result['mode'] == 'selective' else set()
    counter = set(counter) if result['mode'] == 'selective' else set()
    if [decision['role'] for decision in result['decisions']] != ROLES:
        raise ValueError('Invalid routing decision order')
    if result['roles'] != [decision['role'] for decision in result['decisions'] if decision['selected']]:
        raise ValueError('Routing role list mismatch')

    mode, domains = result['mode'], set(result['domains'])
    manual, affected, counter = set(manual), set(affected), set(counter)
    for decision in result['decisions']:
        role = decision['role']
        matching = sorted(domain for domain in domains if role in ROUTES[domain])
        expected_domains = matching if matching else None
        if decision.get('matching_domains') != expected_domains:
            raise ValueError('Routing domain trace mismatch')
        if mode == 'full':
            reasons, selected = ['full_mode'], True
        elif mode == 'context':
            reasons, selected = ['context_only'], False
        elif mode == 'manual':
            selected = role in manual
            reasons = ['manual_selection'] if selected else ['not_manually_selected']
        else:
            reasons = []
            if matching:
                reasons.append('domain_match')
            if role in affected:
                reasons.append('affected_practitioner')
            if role in counter:
                reasons.append('counter_perspective')
            if not reasons:
                reasons.append('no_matching_rule')
            selected = bool(matching or role in affected or role in counter)
        if decision['reason_codes'] != reasons or decision['selected'] != selected:
            raise ValueError('Routing reason mismatch')
    return True


@lru_cache(maxsize=1)
def _routing_validator():
    import jsonschema
    schema = json.loads((ROOT/'assets/routing-result-schema.json').read_text(encoding='utf-8'))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema)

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
    if not isinstance(data, dict):
        raise ValueError('Invalid evidence data')
    rewritten, remap_errors = remap_references(data, merge_map)
    if remap_errors:
        raise ValueError('Invalid evidence reference')
    return rewritten


def validate_state(state):
    if not isinstance(state, dict):
        raise ValueError('Invalid state')
    version = state.get('version')
    if version in SUPPORTED_VERSIONS:
        return validate_historical_state(state)
    if version != '1.2.2':
        raise ValueError('Unknown state version')
    return validate_current_state(state)

def validate_run(data):
    validate_run_schema(data)
    evidence=data['evidence']
    errors=[issue['code'] for issue in validate_evidence_records(evidence)]
    errors.extend(validate_finding_coverage(
        data['roles'], evidence, data['findings'], data['no_findings_roles']
    ))
    return {'valid':not errors,'errors':sorted(set(errors)),'checks':'structural only',
            'validation_level':'strict','migration_status':'not_applicable'}

def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=['route','deduplicate','validate-run','validate-state','route-detail','migrate-state','remap-references']); p.add_argument('input',type=Path); a=p.parse_args()
    try:
        d=json.loads(a.input.read_text(encoding='utf-8'),
                     object_pairs_hook=_unique_json_object)
        if a.command=='route': out={'roles':route(**d)}
        elif a.command=='route-detail': out=route_result(**d)
        elif a.command=='deduplicate': out=deduplicate(d)
        elif a.command=='remap-references':
            if not isinstance(d,dict) or 'data' not in d or 'merge_map' not in d:
                raise ValueError('Invalid remap input')
            out={'data':remap_evidence_references(d['data'],d['merge_map'])}
        elif a.command=='validate-run': out=validate_run(d)
        elif a.command=='migrate-state':
            migrated,status=migrate_state(d)
            out={'valid':status.get('target_validated') is True,
                 'migrated':migrated,'status':status}
        else:
            if not isinstance(d,dict):
                raise ValueError('Invalid state')
            validation_level = 'strict_current' if d.get('version') == '1.2.2' else 'historical_compatibility'
            try:
                valid=validate_state(d)
            except ImportError:
                out={'valid':False,'validation_level':'unavailable',
                    'migration_status':'validation_unavailable',
                    'error_type':'VALIDATION_DEPENDENCY_MISSING'}
            except Exception:
                out={'valid':False,'validation_level':validation_level,
                    'migration_status':('strict_validation_failed' if d.get('version') == '1.2.2'
                                        else 'historical_validation_failed' if d.get('version') in SUPPORTED_VERSIONS
                                        else 'unknown_version'),
                    'error_type':'LOGICAL_VALIDATION_ERROR'}
            else:
                out={'valid':valid,'validation_level':validation_level,
                    'migration_status':'strict_current_valid' if d.get('version') == '1.2.2'
                    else 'historical_readable' if d.get('version') in SUPPORTED_VERSIONS else 'unknown_version'}
        print(json.dumps(out,ensure_ascii=False,indent=2)); return 1 if out.get('valid') is False else 0
    except DuplicateJSONKeyError:
        print(json.dumps({'valid':False,'error_type':'DUPLICATE_JSON_KEY'})); return 1
    except json.JSONDecodeError:
        print(json.dumps({'valid':False,'error_type':'MALFORMED_JSON'})); return 1
    except FileNotFoundError:
        print(json.dumps({'valid':False,'error_type':'INPUT_NOT_FOUND'})); return 1
    except ImportError:
        print(json.dumps({'valid':False,'error_type':'VALIDATION_DEPENDENCY_MISSING'})); return 1
    except Exception:
        print(json.dumps({'valid':False,'error_type':'VALIDATION_ERROR'})); return 1
if __name__=='__main__': raise SystemExit(main())
