import json
from pathlib import Path
from typing import Any


def load_schemes(path: str = "schemes.json") -> list[dict[str, Any]]:
    data = Path(path).read_text(encoding="utf-8")
    return json.loads(data)


def evaluate_eligibility(profile: dict[str, Any], schemes: list[dict[str, Any]]) -> tuple[list[dict], list[dict]]:
    eligible_now = []
    check_conditions = []

    for scheme in schemes:
        # 1. Special universal senior citizen override (Ayushman Vay Vandana 70+)
        senior_age = scheme.get("senior_universal_age")
        if senior_age is not None and profile["age"] >= senior_age:
            eligible_now.append({
                "scheme": scheme,
                "reason": f"Qualifies under the universal {senior_age}+ senior citizen rule (regardless of income or bank balance)."
            })
            continue

        hard_fail = False
        pending_checks = []

        # 2. State & Rural/Urban checks
        if "ALL" not in scheme["states"] and profile["state"] not in scheme["states"]:
            hard_fail = True
        if scheme.get("rural_only") and not profile["is_rural"]:
            hard_fail = True

        # 3. Age check
        if profile["age"] < scheme.get("min_age", 0):
            hard_fail = True
        if scheme.get("max_age") is not None and profile["age"] > scheme["max_age"]:
            hard_fail = True

        # 4. Occupation check
        allowed_occ = scheme.get("occupations", ["ALL"])
        if "ALL" not in allowed_occ and profile["occupation"] not in allowed_occ:
            hard_fail = True

        # 5. Income ceilings (Annual & Monthly)
        if scheme.get("max_income") is not None and profile["annual_income"] > scheme["max_income"]:
            hard_fail = True
        if scheme.get("max_monthly_income") is not None and (profile["annual_income"] / 12) > scheme["max_monthly_income"]:
            hard_fail = True

        # 6. Wealth / Asset & Exclusion rules
        if scheme.get("exclude_tax_payer") and profile["is_tax_payer"]:
            hard_fail = True
        if scheme.get("exclude_govt_employee") and profile["is_govt_employee"]:
            hard_fail = True
        if scheme.get("exclude_professional") and profile["is_professional"]:
            hard_fail = True
        if scheme.get("exclude_high_pension") and profile["has_high_pension"]:
            hard_fail = True

        # Practical wealth guard: if user enters high annual income/savings, exclude from BPL/SECC welfare
        if scheme.get("requires_bpl_or_secc"):
            if (
                profile["annual_income"] > 250000
                or profile["has_high_savings"]
                or profile["owns_vehicle_or_tractor"]
                or profile["owns_5plus_acres"]
                or profile["has_kcc_50k_plus"]
            ):
                hard_fail = True

        if hard_fail:
            continue

        # 7. Soft / field-verification checks
        if scheme.get("requires_land") and not profile["owns_land"]:
            pending_checks.append("Requires cultivable land ownership in your name in state land records.")
        if scheme.get("requires_bpl_or_secc") and not profile["has_bpl_or_secc"]:
            pending_checks.append("Requires inclusion in the BPL / SECC deprivation list or approved survey.")
        if scheme.get("requires_unorganised") and profile.get("is_govt_employee"):
            continue
        if scheme.get("requires_no_pucca_house") and profile["owns_pucca_house"]:
            continue

        if pending_checks:
            check_conditions.append({"scheme": scheme, "pending": pending_checks})
        else:
            eligible_now.append({"scheme": scheme, "reason": "Matches all core criteria."})

    return eligible_now, check_conditions
