from rule_engine import evaluate_condition, evaluate_scheme, evaluate_all_schemes


def test_operators_boundary_values():
    assert evaluate_condition({"field": "age", "operator": ">=", "value": 18}, {"age": 18})[0] == "passed"
    assert evaluate_condition({"field": "age", "operator": ">=", "value": 18}, {"age": 17})[0] == "failed"
    assert evaluate_condition({"field": "age", "operator": "<=", "value": 40}, {"age": 40})[0] == "passed"
    assert evaluate_condition({"field": "age", "operator": "<=", "value": 40}, {"age": 41})[0] == "failed"
    assert evaluate_condition({"field": "age", "operator": "between", "value": [18, 40]}, {"age": 30})[0] == "passed"
    assert evaluate_condition({"field": "age", "operator": "between", "value": [18, 40]}, {"age": 41})[0] == "failed"
    assert evaluate_condition({"field": "state", "operator": "in", "value": ["Bihar", "UP"]}, {"state": "Bihar"})[0] == "passed"
    assert evaluate_condition({"field": "state", "operator": "in", "value": ["ALL"]}, {"state": "Jharkhand"})[0] == "passed"
    assert evaluate_condition({"field": "occupation", "operator": "not_in", "value": ["professional"]}, {"occupation": "farmer"})[0] == "passed"
    assert evaluate_condition({"field": "occupation", "operator": "not_in", "value": ["professional"]}, {"occupation": "professional"})[0] == "failed"


def test_missing_and_invalid_inputs():
    status, _ = evaluate_condition({"field": "owns_land", "operator": "==", "value": True}, {})
    assert status == "needs_verification"

    status, msg = evaluate_condition({"field": "age", "operator": "~=", "value": 25}, {"age": 25})
    assert status == "needs_verification"
    assert "unsupported operator" in msg.lower()

    status, _ = evaluate_condition({"field": "age", "operator": ">=", "value": 18}, {"age": "abc"})
    assert status == "needs_verification"


def test_override_rule_and_buckets():
    ayushman = {
        "id": "ayushman-pmjay",
        "name_en": "Ayushman Bharat (PM-JAY)",
        "override_rules": [{"field": "age", "operator": ">=", "value": 70, "label": "Age 70+ universal cover"}],
        "rules": [
            {"field": "has_bpl_or_secc", "operator": "==", "value": True, "severity": "soft", "label": "In BPL/SECC list"},
            {"field": "is_tax_payer", "operator": "==", "value": False, "severity": "hard", "label": "Not an income tax payer"},
        ],
    }

    res_senior = evaluate_scheme(ayushman, {"age": 72, "has_bpl_or_secc": False, "is_tax_payer": True})
    assert res_senior["status"] == "eligible"
    assert res_senior["override_used"] is True

    res_taxpayer = evaluate_scheme(ayushman, {"age": 35, "has_bpl_or_secc": False, "is_tax_payer": True})
    assert res_taxpayer["status"] == "not_eligible"
    assert len(res_taxpayer["failed"]) == 1

    res_check = evaluate_scheme(ayushman, {"age": 35, "has_bpl_or_secc": None, "is_tax_payer": False})
    assert res_check["status"] == "needs_verification"

    grouped = evaluate_all_schemes({"age": 35, "has_bpl_or_secc": None, "is_tax_payer": False}, [ayushman])
    assert len(grouped["needs_verification"]) == 1
