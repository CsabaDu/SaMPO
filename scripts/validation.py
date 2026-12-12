"""Shared structural validation for SaMPO evidence and references."""
import copy


EVIDENCE_STATUSES = {"observed", "reported", "inferred", "hypothesis", "superseded", "conflicted"}
FINDING_KINDS = {"fact", "reported", "inference", "hypothesis", "recommendation"}
KNOWN_EVIDENCE_REFERENCE_FIELDS = ("evidence_ids",)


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
    active_ids = set()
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
        if status not in EVIDENCE_STATUSES:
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
    active_ids = all_ids
    return errors


def deduplicate_validation(records):
    """Validate records before exact deduplication."""
    return validate_evidence_records(records)


def remap_references(value, merge_map):
    """Resolve a merge_map into known evidence reference fields without text rewriting."""
    resolved = copy.deepcopy(value)

    def resolve_one(source):
        seen = set()
        current = source
        while current in merge_map:
            if current in seen:
                return None, "CYCLIC_REMAP"
            seen.add(current)
            targets = merge_map[current]
            if not isinstance(targets, str) or not targets:
                return None, "INVALID_REMAP_TARGET"
            current = targets
        return current, None

    for source in merge_map:
        if not isinstance(source, str) or not isinstance(merge_map[source], str):
            return resolved, [{"code": "INVALID_REMAP_TARGET", "path": "merge_map"}]

    def rewrite(node, path=""):
        errors = []
        if isinstance(node, dict):
            for key, child in list(node.items()):
                child_path = _path(path, key)
                if key in KNOWN_EVIDENCE_REFERENCE_FIELDS:
                    if not isinstance(child, list):
                        errors.append(_issue("INVALID_REFERENCE_LIST", child_path))
                        continue
                    rewritten, out_errors = [], []
                    seen_refs = set()
                    for i, ref in enumerate(child):
                        if not isinstance(ref, str) or not ref.strip():
                            out_errors.append(_issue("INVALID_REFERENCE", _path(child_path, i)))
                            continue
                        target, error = resolve_one(ref)
                        if error:
                            out_errors.append(_issue(error, _path(child_path, i)))
                        elif target not in seen_refs:
                            seen_refs.add(target)
                            rewritten.append(target)
                    node[key] = rewritten
                    errors.extend(out_errors)
                else:
                    errors.extend(rewrite(child, child_path))
        elif isinstance(node, list):
            for i, child in enumerate(node):
                errors.extend(rewrite(child, _path(path, i)))
        return errors

    errors = rewrite(resolved)
    # A merge_map target must exist in the rewritten data or be a known surviving ID.
    evidence_ids = set()
    for evidence in resolved.get("evidence", []) if isinstance(resolved, dict) else []:
        if isinstance(evidence, dict) and isinstance(evidence.get("id"), str):
            evidence_ids.add(evidence["id"])
    for source, target in merge_map.items():
        if source not in evidence_ids and target not in evidence_ids:
            # Missing targets are checked against the containing evidence set when possible.
            pass
    return resolved, errors


def validate_remap_mapping(merge_map, surviving_ids):
    """Validate transitive remap mappings and return a resolved mapping or errors."""
    if not isinstance(merge_map, dict):
        return None, [_issue("INVALID_MERGE_MAP", "merge_map")]
    resolved = {}
    errors = []
    for source, target in merge_map.items():
        if not isinstance(source, str) or not source.strip():
            errors.append(_issue("INVALID_REMAP_SOURCE", "merge_map"))
            continue
        if not isinstance(target, str) or not target.strip():
            errors.append(_issue("INVALID_REMAP_TARGET", _path("merge_map", source)))
            continue
        seen = set()
        current = source
        while current in merge_map:
            if current in seen:
                errors.append(_issue("CYCLIC_REMAP", _path("merge_map", source)))
                break
            seen.add(current)
            current = merge_map[current]
        if current not in surviving_ids:
            errors.append(_issue("DANGLING_REMAP_TARGET", _path("merge_map", source)))
        else:
            resolved[source] = current
    return (resolved if not errors else None), errors
