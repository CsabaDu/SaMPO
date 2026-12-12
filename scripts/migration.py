"""Deterministic migration gated by historical and current state contracts."""
import copy

if __package__:
    from .validation import validate_historical_state, validate_current_state
else:
    from validation import validate_historical_state, validate_current_state


SUPPORTED_VERSIONS = ("1.0.0", "1.1.0", "1.1.2", "1.2.0", "1.2.1")


def _safe_error(exc):
    validator = getattr(exc, "validator", None)
    if validator:
        path = "/" + "/".join(str(part) for part in getattr(exc, "absolute_path", ()))
        return {"code": "SCHEMA_" + str(validator).upper().replace("-", "_"),
                "path": path or "$"}
    return {"code": "STATE_VALIDATION_ERROR", "path": "$"}


def migration_status(state):
    version = state.get("version") if isinstance(state, dict) else None
    if version not in SUPPORTED_VERSIONS and version != "1.2.2":
        return "unknown_version"
    if version == "1.2.2":
        try:
            validate_current_state(state)
        except ImportError:
            return "validation_unavailable"
        except Exception:
            return "strict_validation_failed"
        return "strict_current_valid"
    try:
        validate_historical_state(state)
    except ImportError:
        return "validation_unavailable"
    except Exception:
        return "historical_validation_failed"
    return "historical_readable"


def migrate_state(state):
    if not isinstance(state, dict):
        return None, {
            "validation_level": "invalid",
            "migration_status": "source_invalid",
            "source_validated": False,
            "target_validated": False,
            "errors": [{"code": "INVALID_STATE_TYPE", "path": "$"}],
        }

    version = state.get("version")
    if version == "1.2.2":
        try:
            validate_current_state(state)
        except ImportError:
            return None, {
                "validation_level": "unavailable",
                "migration_status": "validation_unavailable",
                "source_validated": False,
                "target_validated": False,
                "errors": [{"code": "VALIDATION_DEPENDENCY_MISSING", "path": "$"}],
            }
        except Exception as exc:
            return None, {
                "validation_level": "strict_current",
                "migration_status": "source_invalid",
                "source_validated": False,
                "target_validated": False,
                "errors": [_safe_error(exc)],
            }
        return copy.deepcopy(state), {
            "validation_level": "strict_current",
            "migration_status": "already_current",
            "source_validated": True,
            "target_validated": True,
            "changes": [],
            "gaps": [],
        }

    if version not in SUPPORTED_VERSIONS:
        return None, {
            "validation_level": "invalid",
            "migration_status": "source_invalid",
            "source_validated": False,
            "target_validated": False,
            "errors": [{"code": "UNKNOWN_VERSION", "path": "/version"}],
        }

    try:
        validate_historical_state(state)
    except ImportError:
        return None, {
            "validation_level": "unavailable",
            "migration_status": "validation_unavailable",
            "source_validated": False,
            "target_validated": False,
            "errors": [{"code": "VALIDATION_DEPENDENCY_MISSING", "path": "$"}],
        }
    except Exception as exc:
        return None, {
            "validation_level": "historical_compatibility",
            "migration_status": "source_invalid",
            "source_validated": False,
            "target_validated": False,
            "errors": [_safe_error(exc)],
        }

    original = copy.deepcopy(state)
    candidate = copy.deepcopy(original)
    candidate["version"] = "1.2.2"

    if "migration_provenance" in candidate:
        return original, {
            "validation_level": "historical_compatibility",
            "migration_status": "review_required",
            "source_validated": True,
            "target_validated": False,
            "errors": [{"code": "MIGRATION_METADATA_COLLISION",
                        "path": "/migration_provenance"}],
            "changes": [],
            "gaps": ["migration provenance field already exists"],
        }
    candidate["migration_provenance"] = {"source_version": version}

    if "no_findings_roles" not in candidate:
        role_ids = candidate.get("roles", [])
        finding_roles = {
            finding.get("role") for finding in candidate.get("findings", [])
            if isinstance(finding, dict) and isinstance(finding.get("role"), str)
        }
        if not role_ids or set(role_ids) == finding_roles:
            candidate["no_findings_roles"] = []

    try:
        validate_current_state(candidate)
    except ImportError:
        return original, {
            "validation_level": "unavailable",
            "migration_status": "validation_unavailable",
            "source_validated": True,
            "target_validated": False,
            "errors": [{"code": "VALIDATION_DEPENDENCY_MISSING", "path": "$"}],
            "changes": [],
            "gaps": ["target validation unavailable"],
        }
    except Exception as exc:
        return original, {
            "validation_level": "historical_compatibility",
            "migration_status": "review_required",
            "source_validated": True,
            "target_validated": False,
            "errors": [_safe_error(exc)],
            "changes": [],
            "gaps": ["current strict contract is not satisfied"],
        }

    return candidate, {
        "validation_level": "strict_current",
        "migration_status": "migrated_and_strict_valid",
        "source_validated": True,
        "target_validated": True,
        "changes": ["version updated after strict target validation",
                    "source version preserved in migration_provenance"],
        "gaps": [],
    }
