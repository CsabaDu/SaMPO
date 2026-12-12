"""Offline structural checks; no model calls or external storage."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'assets/configuration.json').read_text())
ROLES = CONFIG['roles']
ROUTES = {'business':['PM','PO','BO'], 'strategic_business':['PM','BO'], 'cybersecurity':['SA','SD','SEC'], 'flow':['RTE','SM'], 'architecture':['SA','SD'], 'implementation':['SD','JD','PO'], 'capacity':['SM','SD'], 'operations':['OP','SD'], 'quality':['QA','SD'], 'knowledge':['JD','SM'], 'documentation':['OP','QA','JD'], 'infrastructure':['IS','SA']}

def route(mode, domains=(), manual=(), affected=(), counter=()):
    if mode == 'full': return ROLES[:]
    if mode == 'context': return []
    if mode == 'manual': selected = set(manual)
    elif mode == 'selective':
        if set(domains)-ROUTES.keys(): raise ValueError('Unknown domain')
        selected = {r for d in domains for r in ROUTES[d]} | set(affected) | set(counter)
    else: raise ValueError('Unknown mode')
    if selected-set(ROLES) or not selected: raise ValueError('Invalid or empty role selection')
    return [r for r in ROLES if r in selected]

def deduplicate(records):
    result, index, merges = [], {}, {}
    ids = set()
    for raw in records:
        r = dict(raw)
        if not isinstance(r.get('id'),str) or not r['id'] or r['id'] in ids: raise ValueError('Invalid or duplicate evidence ID')
        ids.add(r['id'])
        if not isinstance(r.get('sources'),list) or not r['sources'] or any(not isinstance(s,str) or not s for s in r['sources']): raise ValueError('Missing source pointers')
        fields = ('claim','entity','event_date','scope','status','event_id')
        # Unknown event identity must never cause recurring events to merge.
        key = tuple(r.get(f) for f in fields)
        if not all(isinstance(v,str) and v.strip() for v in key): key = None
        if key is not None and key in index:
            target = index[key]
            target['sources'] = sorted(set(target['sources'] + r['sources']))
            target['origins'] = sorted(set(target.get('origins',[]) + r.get('origins',[])))
            target.setdefault('merged_records',[]).append(r)
            merges[r['id']] = target['id']
        else:
            result.append(r)
            if key is not None: index[key] = r
    return {'evidence':result,'merge_map':merges}

def validate_state(state):
    import jsonschema
    schema = json.loads((ROOT/'assets/analysis-state-schema.json').read_text())
    jsonschema.validate(state,schema)
    return True

def validate_run(data):
    import jsonschema
    schema = json.loads((ROOT/'assets/structured-run-schema.json').read_text())
    jsonschema.validate(data,schema)
    errors=[]
    evidence=data['evidence']; findings=data['findings']; roles=data['roles']
    eids={e['id'] for e in evidence}; fids={f['id'] for f in findings}
    if len(eids)!=len(evidence): errors.append('Duplicate evidence IDs')
    if len(fids)!=len(findings): errors.append('Duplicate finding IDs')
    if set(roles)!={f['role'] for f in findings}|set(data['no_findings_roles']): errors.append('Role coverage mismatch')
    if {f['role'] for f in findings}&set(data['no_findings_roles']): errors.append('Contradictory role coverage')
    for f in findings:
        if not set(f['evidence_ids'])<=eids: errors.append('Unknown evidence: '+f['id'])
        if f['kind'] in ('fact','reported','inference') and not f['evidence_ids']: errors.append('Missing evidence: '+f['id'])
    return {'valid':not errors,'errors':errors,'checks':'structural only'}

def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=['route','deduplicate','validate-run','validate-state']); p.add_argument('input',type=Path); a=p.parse_args()
    try:
        d=json.loads(a.input.read_text(encoding='utf-8'))
        if a.command=='route': out={'roles':route(**d)}
        elif a.command=='deduplicate': out=deduplicate(d)
        elif a.command=='validate-run': out=validate_run(d)
        else: out={'valid':validate_state(d)}
        print(json.dumps(out,ensure_ascii=False,indent=2)); return 1 if out.get('valid') is False else 0
    except Exception as e:
        # Avoid echoing potentially sensitive input in validation exceptions.
        print(json.dumps({'valid':False,'error_type':type(e).__name__})); return 1
if __name__=='__main__': raise SystemExit(main())
