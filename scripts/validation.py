"""Shared structural validation for SaMPO evidence and references."""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "assets/configuration.json").read_text(encoding="utf-8"))
CONFIGURED_ROLES = tuple(CONFIG["roles"])

EVIDENCE_STATUSES = {"observed", "reported", "inferred", "hypothesis", "superseded", "conflicted"}
FINDING_KINDS = {"fact", "reported", "inference", "hypothesis", "recommendation"}


def _issue(code, path):
    return {"code": code, "path": path}


def _path(parent, *parts):
    out = parent
    for part in parts:
        out = f"{out}/{part}" if out else str(part)
    return out


def validate_evidence_records(records, base="evidence"):
    errors = []
    if not isinstance(records, list):
        return [_issue("INVALID_TYPE", base)]
    all_ids = set()

    seen_objects = set()

    def walk(record, index_path):
        nonlocal all_ids
        if not isinstance(record, dict):
            errors.append(_issue("INVALID_TYPE", index_path))
            return
        object_id = id(record)
        if object_id in seen_objects:
            errors.append(_issue("CYCLIC_MERGED_RECORD", index_path))
            return
        seen_objects.add(object_id)
        rid = record.get("id")
        if not isinstance(rid, str) or not rid.strip():
            errors.append(_issue("INVALID_EVIDENCE_ID", _path(index_path, "id")))
        elif rid in all_ids:
            errors.append(_issue("DUPLICATE_EVIDENCE_ID", _path(index_path, "id")))
        else:
            all_ids.add(rid)

        claim = record.get("claim")
        if not isinstance(claim, str) or not claim.strip():
            errors.append(_issue("INVALID_CLAIM", _path(index_path, "claim")))
        sources = record.get("sources")
        if not isinstance(sources, list) or not sources:
            errors.append(_issue("INVALID_SOURCES", _path(index_path, "sources")))
        else:
            for i, source in enumerate(sources):
                if not isinstance(source, str) or not source.strip():
                    errors.append(_issue("INVALID_SOURCE", _path(index_path, "sources", i)))
        status = record.get("status")
        if not isinstance(status, str) or status not in EVIDENCE_STATUSES:
            errors.append(_issue("INVALID_STATUS", _path(index_path, "status")))

        if "origins" in record:
            origins = record["origins"]
            if not isinstance(origins, list):
                errors.append(_issue("INVALID_ORIGINS", _path(index_path, "origins")))
            else:
                for i, origin in enumerate(origins):
                    if not isinstance(origin, str) or not origin.strip():
                        errors.append(_issue("INVALID_ORIGIN", _path(index_path, "origins", i)))

        for field in ("claim", "entity", "event_date", "scope", "status", "event_id"):
            if field in record and not isinstance(record[field], str):
                errors.append(_issue("INVALID_IDENTITY_FIELD_TYPE", _path(index_path, field)))

        if "merged_records" in record:
            merged = record["merged_records"]
            if not isinstance(merged, list):
                errors.append(_issue("INVALID_MERGED_RECORDS", _path(index_path, "merged_records")))
            else:
                for i, nested in enumerate(merged):
                    walk(nested, _path(index_path, "merged_records", i))

    for i, record in enumerate(records):
        walk(record, _path(base, i))
    return errors


def _isolate_mutable_graph(value):
    """Clone dictionaries and lists without preserving internal aliases."""
    if isinstance(value, dict):
        return {key: _isolate_mutable_graph(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_isolate_mutable_graph(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_isolate_mutable_graph(item) for item in value)
    if isinstance(value, set):
        return {_isolate_mutable_graph(item) for item in value}
    return copy.deepcopy(value)


def remap_references(value, merge_map):
    """Remap references in supported finding and review-item collections."""
    original = _isolate_mutable_graph(value)
    resolved = _isolate_mutable_graph(value)
    evidence = resolved.get("evidence", []) if isinstance(resolved, dict) else []
    evidence_errors = validate_evidence_records(evidence)
    if evidence_errors:
        return original, evidence_errors
    owners, active_ids, ownership_errors = _evidence_ownership(evidence)
    if ownership_errors:
        return original, ownership_errors
    evidence_ids = active_ids
    flattened, errors = validate_remap_mapping(merge_map, owners, active_ids)
    if errors:
        return original, errors

    reference_collections = ("findings", "challenges", "alternatives", "open_questions")
    for collection_name in reference_collections:
        collection = resolved.get(collection_name, []) if isinstance(resolved, dict) else []
        if not isinstance(collection, list):
            errors.append(_issue("INVALID_REFERENCE_COLLECTION", collection_name))
            continue
        for item_index, item in enumerate(collection):
            if not isinstance(item, dict):
                continue
            if "evidence_ids" not in item:
                continue
            refs = item["evidence_ids"]
            path = _path(collection_name, item_index, "evidence_ids")
            if not isinstance(refs, list):
                errors.append(_issue("INVALID_REFERENCE_LIST", path))
                continue
            rewritten, seen = [], set()
            for ref_index, ref in enumerate(refs):
                ref_path = _path(path, ref_index)
                if not isinstance(ref, str) or not ref.strip():
                    errors.append(_issue("INVALID_REFERENCE", ref_path))
                    continue
                target = flattened.get(ref, ref)
                if target not in evidence_ids:
                    errors.append(_issue("DANGLING_REFERENCE", ref_path))
                    continue
                if target not in seen:
                    seen.add(target)
                    rewritten.append(target)
            item["evidence_ids"] = rewritten
    if errors:
        return original, errors
    return resolved, []


def _evidence_ownership(records):
    """Map each evidence identifier to its surviving top-level record."""
    owners = {}
    active_ids = set()
    errors = []

    def claim(record, owner, path):
        evidence_id = record["id"]
        if evidence_id in owners:
            previous = owners[evidence_id]
            code = ("AMBIGUOUS_EVIDENCE_OWNERSHIP"
                    if previous != owner else "DUPLICATE_PROVENANCE_ID")
            errors.append(_issue(code, _path(path, "id")))
            return
        owners[evidence_id] = owner
        nested = record.get("merged_records", [])
        for index, merged in enumerate(nested):
            claim(merged, owner, _path(path, "merged_records", index))

    for index, record in enumerate(records):
        owner = record["id"]
        active_ids.add(owner)
        claim(record, owner, _path("evidence", index))
    return owners, active_ids, errors


def validate_remap_mapping(merge_map, provenance_owners, active_ids):
    """Validate mappings against preserved merge ownership, then resolve transitively."""
    if not isinstance(merge_map, dict):
        return None, [_issue("INVALID_MERGE_MAP", "merge_map")]
    resolved = {}
    errors = []
    for index, (source, target) in enumerate(merge_map.items()):
        path = _path("merge_map", index)
        if not isinstance(source, str) or not source.strip():
            errors.append(_issue("INVALID_REMAP_SOURCE", path))
            continue
        if not isinstance(target, str) or not target.strip():
            errors.append(_issue("INVALID_REMAP_TARGET", path))
            continue
        if source in active_ids:
            errors.append(_issue("ACTIVE_REMAP_SOURCE", path))
            continue
        if source not in provenance_owners:
            errors.append(_issue("UNOWNED_REMAP_SOURCE", path))
            continue
        if target not in provenance_owners:
            errors.append(_issue("UNOWNED_REMAP_TARGET", path))
            continue
        if provenance_owners[source] != provenance_owners[target]:
            errors.append(_issue("REMAP_PROVENANCE_MISMATCH", path))
    if errors:
        return None, errors
    for index, source in enumerate(merge_map):
        seen = set()
        current = source
        while current in merge_map:
            if current in seen:
                errors.append(_issue("CYCLIC_REMAP", _path("merge_map", index)))
                break
            seen.add(current)
            current = merge_map[current]
        if current not in active_ids:
            errors.append(_issue("DANGLING_REMAP_TARGET", _path("merge_map", index)))
        else:
            resolved[source] = current
    return (resolved if not errors else None), errors


def validate_finding_coverage(roles, evidence, findings, no_findings):
    """Shared finding integrity, evidence linkage and activated-role coverage checks."""
    errors = []
    if not isinstance(roles, list) or not isinstance(evidence, list):
        return ["INVALID_RUN_STRUCTURE"]
    if not isinstance(findings, list) or not isinstance(no_findings, list):
        return ["INVALID_RUN_STRUCTURE"]
    if len(set(roles)) != len(roles) or any(role not in _configured_roles() for role in roles):
        errors.append("INVALID_ROLES")
    evidence_ids = {
        record["id"] for record in evidence
        if isinstance(record, dict) and isinstance(record.get("id"), str)
    }
    finding_ids, finding_roles = set(), set()
    for finding in findings:
        if not isinstance(finding, dict):
            errors.append("INVALID_FINDING")
            continue
        fid, role = finding.get("id"), finding.get("role")
        refs, kind = finding.get("evidence_ids"), finding.get("kind")
        if not isinstance(fid, str) or not fid.strip() or fid in finding_ids:
            errors.append("INVALID_FINDING_ID")
        else:
            finding_ids.add(fid)
        if role not in roles:
            errors.append("INACTIVE_FINDING_ROLE")
        if role in _configured_roles():
            finding_roles.add(role)
        if kind not in FINDING_KINDS:
            errors.append("INVALID_FINDING_KIND")
        statement = finding.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            errors.append("INVALID_FINDING_STATEMENT")
        if not isinstance(refs, list):
            errors.append("INVALID_EVIDENCE_REFERENCES")
            continue
        if any(not isinstance(ref, str) or not ref.strip() for ref in refs):
            errors.append("INVALID_EVIDENCE_REFERENCE")
        if len(set(ref for ref in refs if isinstance(ref, str))) != len(refs):
            errors.append("DUPLICATE_EVIDENCE_REFERENCE")
        elif any(isinstance(ref, str) and ref not in evidence_ids for ref in refs):
            errors.append("DANGLING_EVIDENCE_REFERENCE")
        if kind in {"fact", "reported", "inference"} and not refs:
            errors.append("MISSING_EVIDENCE")
    if len(set(no_findings)) != len(no_findings) or any(role not in roles for role in no_findings):
        errors.append("INVALID_NO_FINDINGS_ROLES")
    if finding_roles & set(no_findings):
        errors.append("CONTRADICTORY_ROLE_COVERAGE")
    if finding_roles | set(no_findings) != set(roles):
        errors.append("ROLE_COVERAGE_MISMATCH")
    return sorted(set(errors))


def _configured_roles():
    return CONFIGURED_ROLES


def _bundled_schema_validator(filename):
    import jsonschema
    assets = ROOT / "assets"
    schema = json.loads((assets / filename).read_text(encoding="utf-8"))
    definitions = json.loads((assets / "structural-definitions.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(definitions)
    validator = jsonschema.validators.validator_for(schema)
    validator.check_schema(schema)

    def reject_remote(uri):
        raise ValueError("Remote JSON Schema resolution is disabled")

    resolver = jsonschema.RefResolver.from_schema(
        schema,
        store={"https://sampo.local/structural-definitions.json": definitions},
        handlers={"http": reject_remote, "https": reject_remote},
    )
    return validator(
        schema,
        resolver=resolver,
        format_checker=jsonschema.FormatChecker(),
    )


def _validate_schema(state, filename):
    _bundled_schema_validator(filename).validate(state)


def validate_historical_state(state):
    """Validate only the preserved historical state contract."""
    _validate_schema(state, "historical-state-schema.json")
    return True


def validate_run_schema(data):
    """Validate the run's public JSON Schema contract, raising its original error type."""
    _validate_schema(data, "structured-run-schema.json")


def validate_current_state(state):
    """Validate the complete 1.2.2 schema and structural invariants."""
    _validate_schema(state, "analysis-state-schema.json")
    for field in ("run_id", "scope"):
        value = state.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Invalid state metadata")
    date = state.get("date")
    if not isinstance(date, str):
        raise ValueError("Invalid state date")
    if len(date) != 10 or date[4] != "-" or date[7] != "-" or not (
        date[:4].isascii() and date[:4].isdigit()
        and date[5:7].isascii() and date[5:7].isdigit()
        and date[8:].isascii() and date[8:].isdigit()
    ):
        raise ValueError("Invalid state date")
    try:
        from datetime import date as calendar_date
        calendar_date.fromisoformat(date)
    except ValueError as exc:
        raise ValueError("Invalid state date") from exc

    evidence_errors = validate_evidence_records(state.get("evidence", []))
    if evidence_errors:
        raise ValueError("Invalid evidence")
    coverage_errors = validate_finding_coverage(
        state.get("roles"), state.get("evidence"), state.get("findings"),
        state.get("no_findings_roles")
    )
    if coverage_errors:
        raise ValueError(coverage_errors[0])

    evidence_ids = {record["id"] for record in state["evidence"]}
    finding_ids = {finding["id"] for finding in state["findings"]}
    for collection_name in ("challenges", "alternatives", "open_questions"):
        for item in state[collection_name]:
            if not isinstance(item, dict):
                raise ValueError("Invalid state item")
            for key, known in (("evidence_ids", evidence_ids), ("finding_ids", finding_ids)):
                if key in item:
                    refs = item[key]
                    if (not isinstance(refs, list) or len(set(refs)) != len(refs)
                            or any(ref not in known for ref in refs)):
                        raise ValueError("Invalid state references")
    return True
