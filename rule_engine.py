from typing import Any

SUPPORTED_OPERATORS = {"==", "!=", ">=", "<=", "between", "in", "not_in"}


def evaluate_condition(rule: dict[str, Any], profile: dict[str, Any]) -> tuple[str, str]:
    """
    Evaluate a single rule against a user profile.
    Returns (status, explanation) where status is one of:
    'passed', 'failed', 'needs_verification'.
    """
    field = rule.get("field")
    operator = rule.get("operator")
    expected = rule.get("value")
    severity = rule.get("severity", "hard")
    label = rule.get("label") or f"{field} {operator} {expected}"

    if not field or operator not in SUPPORTED_OPERATORS:
        return "needs_verification", f"Invalid rule config for '{label}' (unsupported operator: {operator})."

    actual = profile.get(field)

    if actual is None or actual == "":
        return "needs_verification", f"{label} — not provided yet."

    try:
        if operator == "==":
            matched = actual == expected
        elif operator == "!=":
            matched = actual != expected
        elif operator == ">=":
            matched = float(actual) >= float(expected)
        elif operator == "<=":
            matched = float(actual) <= float(expected)
        elif operator == "between":
            if not isinstance(expected, (list, tuple)) or len(expected) != 2:
                return "needs_verification", f"{label} — invalid 'between' range."
            low, high = float(expected[0]), float(expected[1])
            matched = low <= float(actual) <= high
        elif operator == "in":
            if not isinstance(expected, (list, tuple, set)):
                return "needs_verification", f"{label} — invalid 'in' list."
            matched = actual in expected or "ALL" in expected
        elif operator == "not_in":
            if not isinstance(expected, (list, tuple, set)):
                return "needs_verification", f"{label} — invalid 'not_in' list."
            matched = actual not in expected
        else:
            return "needs_verification", f"{label} — unsupported operator."
    except (TypeError, ValueError):
        return "needs_verification", f"{label} — could not compare value '{actual}'."

    if matched:
        return "passed", f"{label} (your value: {actual})"

    if severity == "soft":
        return "needs_verification", f"{label} — requires field/document check (your value: {actual})"
    return "failed", f"{label} — not met (your value: {actual})"


def evaluate_scheme(scheme: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """
    Independently evaluate a single scheme against the user profile.
    Supports optional 'override_rules' (OR-logic shortcut, e.g., Ayushman 70+ universal rule).
    """
    override_rules = scheme.get("override_rules", [])
    for rule in override_rules:
        status, reason = evaluate_condition(rule, profile)
        if status == "passed":
            return {
                "scheme": scheme,
                "status": "eligible",
                "override_used": True,
                "passed": [reason],
                "failed": [],
                "needs_verification": [],
            }

    passed, failed, needs_verification = [], [], []

    for rule in scheme.get("rules", []):
        status, reason = evaluate_condition(rule, profile)
        if status == "passed":
            passed.append(reason)
        elif status == "failed":
            failed.append(reason)
        else:
            needs_verification.append(reason)

    if failed:
        overall = "not_eligible"
    elif needs_verification:
        overall = "needs_verification"
    else:
        overall = "eligible"

    return {
        "scheme": scheme,
        "status": overall,
        "override_used": False,
        "passed": passed,
        "failed": failed,
        "needs_verification": needs_verification,
    }


def evaluate_all_schemes(
    profile: dict[str, Any],
    schemes: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """
    Group evaluated schemes into three buckets:
    eligible, needs_verification, not_eligible.
    """
    results: dict[str, list[dict[str, Any]]] = {
        "eligible": [],
        "needs_verification": [],
        "not_eligible": [],
    }
    for scheme in schemes:
        evaluated = evaluate_scheme(scheme, profile)
        results[evaluated["status"]].append(evaluated)
    return results
