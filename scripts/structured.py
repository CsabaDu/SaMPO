"""Offline structural checks; no model calls or external storage."""
import argparse
import json
from pathlib import Path
import copy
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'assets/configuration.json').read_text())
ROLES = CONFIG['roles']
ROUTES = CONFIG['routing_domains']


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
        _bundled_schema_validator,
    )
    from .migration import SUPPORTED_VERSIONS, migrate_state
else:
    from validation import (
        validate_evidence_records, remap_references, validate_finding_coverage,
        validate_historical_state, validate_current_state, validate_run_schema,
        _bundled_schema_validator,
    )
    from migration import SUPPORTED_VERSIONS, migrate_state


def _routing_plan(mode, domains, manual, affected, counter):
    if not isinstance(mode, str):
        raise ValueError('Invalid mode')
    if mode not in ('full', 'context', 'manual', 'selective'):
        raise ValueError('Unknown mode')

    def normalized(name, value):
        if not isinstance(value, (list, tuple, set, frozenset)):
            raise ValueError('Invalid ' + name)
        if any(not isinstance(item, str) for item in value):
            raise ValueError('Invalid ' + name)
        return sorted(value) if isinstance(value, (set, frozenset)) else list(value)

    active_inputs = {
        'selective': (('domains', domains), ('affected', affected), ('counter', counter)),
        'manual': (('manual', manual),),
        'full': (),
        'context': (),
    }[mode]
    normalized_inputs = {}
    for name, value in active_inputs:
        normalized_inputs[name] = normalized(name, value)

    domain_values = normalized_inputs.get('domains', [])
    domain_set = set(domain_values)
    unknown_domains = domain_set - set(ROUTES)
    if unknown_domains:
        raise ValueError('Unknown domain')
    manual_set = set(normalized_inputs.get('manual', []))
    affected_set = set(normalized_inputs.get('affected', []))
    counter_set = set(normalized_inputs.get('counter', []))
    if manual_set - set(ROLES):
        raise ValueError('Unknown role')
    if affected_set - set(ROLES):
        raise ValueError('Unknown role')
    if counter_set - set(ROLES):
        raise ValueError('Unknown role')

    domain_by_role = {}
    if mode == 'selective':
        for domain in domain_values:
            for role in ROUTES[domain]:
                domain_by_role.setdefault(role, []).append(domain)
    selected_set = {
        role for role in ROLES
        if _routing_decision(
            role, mode, domain_by_role.get(role, []),
            manual_set, affected_set, counter_set
        )[0]
    }
    if mode == 'manual' and not selected_set:
        raise ValueError('Invalid or empty role selection')
    if mode == 'selective' and not selected_set:
        raise ValueError('Invalid or empty role selection')

    return (mode, domain_set, manual_set, affected_set, counter_set,
            selected_set, domain_by_role)


def route_result(mode, domains=(), manual=(), affected=(), counter=()):
    """Return one deterministic routing decision per configured role."""
    (mode, domain_set, manual_set, affected_set, counter_set,
     _selected_set, domain_by_role) = _routing_plan(
        mode, domains, manual, affected, counter
    )
    decisions = []
    for role in ROLES:
        matching = sorted(set(domain_by_role.get(role, [])))
        selected, reasons = _routing_decision(
            role, mode, matching, manual_set, affected_set, counter_set
        )
        entry = {'role': role, 'selected': selected, 'reason_codes': reasons}
        if matching:
            entry['matching_domains'] = matching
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
    """Return selected roles without requiring optional detailed-trace validation."""
    plan = _routing_plan(mode, domains, manual, affected, counter)
    selected_set = plan[5]
    return [role for role in ROLES if role in selected_set]


def _routing_decision(role, mode, matching_domains, manual, affected, counter):
    if mode == 'full':
        return True, ['full_mode']
    if mode == 'context':
        return False, ['context_only']
    if mode == 'manual':
        selected = role in manual
        return selected, ['manual_selection' if selected else 'not_manually_selected']

    reasons = []
    if matching_domains:
        reasons.append('domain_match')
    if role in affected:
        reasons.append('affected_practitioner')
    if role in counter:
        reasons.append('counter_perspective')
    if not reasons:
        reasons.append('no_matching_rule')
    return bool(matching_domains or role in affected or role in counter), reasons


def validate_routing_result(result, manual=(), affected=(), counter=()):
    """Verify decision uniqueness, order, role list and explanations against active inputs."""
    _routing_validator().validate(result)
    if result['mode'] not in ('selective', 'full', 'manual', 'context'):
        raise ValueError('Invalid routing mode')
    if any(domain not in ROUTES for domain in result['domains']):
        raise ValueError('Invalid routing domain')
    if result['mode'] != 'selective' and result['domains']:
        raise ValueError('Nonselective routing cannot claim matched domains')
    for values in (manual, affected, counter):
        if not isinstance(values, (set, frozenset, list, tuple)) or any(not isinstance(value, str) for value in values):
            raise ValueError('Invalid routing inputs')
        if set(values) - set(ROLES):
            raise ValueError('Invalid routing role')
    manual = set(manual) if result['mode'] == 'manual' else set()
    affected = set(affected) if result['mode'] == 'selective' else set()
    counter = set(counter) if result['mode'] == 'selective' else set()
    if result['mode'] == 'manual' and not manual:
        raise ValueError('Manual routing selection is empty')
    if result['mode'] == 'selective' and not (
        result['domains'] or affected or counter
    ):
        raise ValueError('Selective routing selection is empty')
    if [decision['role'] for decision in result['decisions']] != ROLES:
        raise ValueError('Invalid routing decision order')
    if result['roles'] != [decision['role'] for decision in result['decisions'] if decision['selected']]:
        raise ValueError('Routing role list mismatch')

    mode, domains = result['mode'], set(result['domains'])
    manual, affected, counter = set(manual), set(affected), set(counter)
    for decision in result['decisions']:
        role = decision['role']
        matching = (sorted(domain for domain in domains if role in ROUTES[domain])
                    if mode == 'selective' else [])
        expected_domains = matching if matching else None
        if decision.get('matching_domains') != expected_domains:
            raise ValueError('Routing domain trace mismatch')
        selected, reasons = _routing_decision(
            role, mode, matching, manual, affected, counter
        )
        if decision['reason_codes'] != reasons or decision['selected'] != selected:
            raise ValueError('Routing reason mismatch')
    return True


@lru_cache(maxsize=1)
def _routing_validator():
    return _bundled_schema_validator('routing-result-schema.json')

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


def _validation_diagnostic_code(exc):
    import jsonschema
    if isinstance(exc, jsonschema.ValidationError):
        return 'SCHEMA_VALIDATION_FAILED'
    return 'LOGICAL_VALIDATION_FAILED'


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
        elif a.command=='validate-run':
            try:
                out=validate_run(d)
            except ImportError:
                out={'valid':False,'validation_level':'unavailable',
                     'migration_status':'validation_unavailable',
                     'error_type':'VALIDATION_DEPENDENCY_MISSING',
                     'error_code':'VALIDATION_DEPENDENCY_MISSING'}
            except Exception as exc:
                try:
                    import jsonschema
                    schema_error=isinstance(exc,jsonschema.ValidationError)
                except ImportError:
                    schema_error=False
                if schema_error:
                    out={'valid':False,'validation_level':'strict_current',
                         'migration_status':'not_applicable',
                         'error_type':'SCHEMA_VALIDATION_FAILED',
                         'error_code':'SCHEMA_VALIDATION_FAILED'}
                else:
                    out={'valid':False,'validation_level':'strict_current',
                         'migration_status':'not_applicable',
                         'error_type':'LOGICAL_VALIDATION_FAILED',
                         'error_code':'LOGICAL_VALIDATION_FAILED'}
            if isinstance(out,dict) and out.get('valid') is False:
                out.setdefault('validation_level','strict_current')
                out.setdefault('migration_status','not_applicable')
                out.setdefault('error_type','LOGICAL_VALIDATION_FAILED')
                out.setdefault('error_code','LOGICAL_VALIDATION_FAILED')
        elif a.command=='migrate-state':
            migrated,status=migrate_state(d)
            out={'valid':status.get('target_validated') is True,
                 'migrated':migrated,'status':status}
        else:
            if not isinstance(d,dict):
                raise ValueError('Invalid state')
            version=d.get('version')
            if version != '1.2.2' and version not in SUPPORTED_VERSIONS:
                out={'valid':False,'validation_level':'unknown_version',
                    'migration_status':'unknown_version',
                    'error_type':'UNKNOWN_VERSION','error_code':'UNKNOWN_VERSION'}
            else:
                validation_level = 'strict_current' if version == '1.2.2' else 'historical_compatibility'
                try:
                    valid=validate_state(d)
                except ImportError:
                    out={'valid':False,'validation_level':'unavailable',
                        'migration_status':'validation_unavailable',
                        'error_type':'VALIDATION_DEPENDENCY_MISSING',
                        'error_code':'VALIDATION_DEPENDENCY_MISSING'}
                except Exception as exc:
                    diagnostic=_validation_diagnostic_code(exc)
                    out={'valid':False,'validation_level':validation_level,
                        'migration_status':('strict_validation_failed' if version == '1.2.2'
                                            else 'historical_validation_failed'),
                        'error_type':diagnostic,'error_code':diagnostic}
                else:
                    out={'valid':valid,'validation_level':validation_level,
                        'migration_status':'strict_current_valid' if version == '1.2.2'
                        else 'historical_readable'}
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
