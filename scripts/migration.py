"""Deterministic, additive legacy-state migration."""
import copy


SUPPORTED_VERSIONS = ("1.0.0", "1.1.0", "1.1.2", "1.2.0", "1.2.1")
PERSONA_LIMITED_VERSIONS = {"1.0.0", "1.1.0", "1.1.2", "1.2.0"}


def migration_status(state):
    version = state.get("version") if isinstance(state, dict) else None
    if version not in SUPPORTED_VERSIONS:
        return "unknown_version"
    if version == "1.2.1":
        return "ready_for_strict_review"
    return "historical_review_required"


def migrate_state(state):
    if not isinstance(state, dict):
        return None, {"validation_level": "invalid", "migration_status": "unknown_version",
                      "changes": [], "gaps": ["state object"]}
    original = copy.deepcopy(state)
    version = state.get("version")
    if version not in SUPPORTED_VERSIONS:
        return original, {"validation_level": "invalid", "migration_status": "unknown_version",
                          "changes": [], "gaps": ["unknown version"]}

    migrated = copy.deepcopy(original)
    migrated["version"] = "1.2.2"
    changes = []
    gaps = []

    if "no_findings_roles" not in migrated:
        migrated["no_findings_roles"] = []
        changes.append("no_findings_roles initialized as review-required")
        gaps.append("no_findings_roles")
    if "evidence" not in migrated:
        migrated["evidence"] = []
        gaps.append("evidence")
    if "findings" not in migrated:
        migrated["findings"] = []
        gaps.append("findings")
    for key in ("challenges", "alternatives", "open_questions", "limitations"):
        if key not in migrated:
            migrated[key] = []
            gaps.append(key)

    if version in PERSONA_LIMITED_VERSIONS:
        migrated.setdefault("migration_review", {})
        migrated["migration_review"]["historical_persona_contract"] = "pre_1_2_1"
        changes.append("preserved historical persona composition")

    migrated["migration_status"] = "review_required" if gaps else "ready_for_strict_review"
    return migrated, {"validation_level": "migration", "migration_status": migrated["migration_status"],
                      "changes": changes, "gaps": gaps}
