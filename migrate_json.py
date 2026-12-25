import argparse
import json
from pathlib import Path
from typing import Any

from db import create_scheme, get_scheme_by_id, init_db, update_scheme

CATEGORY_BY_ID = {
    "pm-kisan": "Agriculture & Farming",
    "kcc": "Agriculture & Farming",
    "pmfby": "Agriculture & Farming",
    "ayushman-pmjay": "Health",
    "mgnrega": "Rural Employment",
    "pmay-g": "Housing",
    "pm-vishwakarma": "Livelihood & Skills",
    "e-shram": "Social Security & Labour",
    "ignoaps": "Pension & Senior Citizens",
    "pm-sym": "Pension & Senior Citizens",
}


def convert_legacy_scheme(item: dict[str, Any]) -> dict[str, Any]:
    rules: list[dict[str, Any]] = []
    order = 0

    senior_age = item.get("senior_universal_age")
    if senior_age is not None:
        rules.append({
            "field": "age",
            "operator": ">=",
            "value": senior_age,
            "severity": "hard",
            "label": f"Age {senior_age}+ universal senior citizen coverage",
            "is_override": True,
            "sort_order": 0,
        })

    states = item.get("states", ["ALL"])
    if "ALL" not in states:
        rules.append({
            "field": "state",
            "operator": "in",
            "value": states,
            "severity": "hard",
            "label": f"State must be one of: {', '.join(states)}",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("rural_only"):
        rules.append({
            "field": "is_rural",
            "operator": "==",
            "value": True,
            "severity": "hard",
            "label": "Must reside in a rural area (ग्रामीण)",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    min_age = item.get("min_age")
    max_age = item.get("max_age")
    if min_age is not None and max_age is not None:
        rules.append({
            "field": "age",
            "operator": "between",
            "value": [min_age, max_age],
            "severity": "hard",
            "label": f"Age between {min_age} and {max_age} years",
            "is_override": False,
            "sort_order": order,
        })
        order += 1
    else:
        if min_age is not None and min_age > 0:
            rules.append({
                "field": "age",
                "operator": ">=",
                "value": min_age,
                "severity": "hard",
                "label": f"Minimum age {min_age} years",
                "is_override": False,
                "sort_order": order,
            })
            order += 1
        if max_age is not None:
            rules.append({
                "field": "age",
                "operator": "<=",
                "value": max_age,
                "severity": "hard",
                "label": f"Maximum age {max_age} years",
                "is_override": False,
                "sort_order": order,
            })
            order += 1

    occupations = item.get("occupations", ["ALL"])
    if "ALL" not in occupations:
        rules.append({
            "field": "occupation",
            "operator": "in",
            "value": occupations,
            "severity": "hard",
            "label": f"Occupation matches: {', '.join(occupations)}",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("max_income") is not None:
        rules.append({
            "field": "annual_income",
            "operator": "<=",
            "value": item["max_income"],
            "severity": "hard",
            "label": f"Annual family income ≤ ₹{item['max_income']:,}",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("max_monthly_income") is not None:
        rules.append({
            "field": "monthly_income",
            "operator": "<=",
            "value": item["max_monthly_income"],
            "severity": "hard",
            "label": f"Monthly income ≤ ₹{item['max_monthly_income']:,}",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("exclude_tax_payer"):
        rules.append({
            "field": "is_tax_payer",
            "operator": "==",
            "value": False,
            "severity": "hard",
            "label": "No family member is an income tax payer",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("exclude_govt_employee"):
        rules.append({
            "field": "is_govt_employee",
            "operator": "==",
            "value": False,
            "severity": "hard",
            "label": "No family member in regular government service",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("exclude_professional"):
        rules.append({
            "field": "is_professional",
            "operator": "==",
            "value": False,
            "severity": "hard",
            "label": "Not a registered Doctor/Engineer/Lawyer/CA/Architect",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("exclude_high_pension"):
        rules.append({
            "field": "has_high_pension",
            "operator": "==",
            "value": False,
            "severity": "hard",
            "label": "Not receiving pension ≥ ₹10,000/month",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("requires_land"):
        rules.append({
            "field": "owns_land",
            "operator": "==",
            "value": True,
            "severity": "soft",
            "label": "Cultivable land holding recorded in land records",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("requires_bpl_or_secc"):
        rules.append({
            "field": "has_bpl_or_secc",
            "operator": "==",
            "value": True,
            "severity": "soft",
            "label": "Listed in BPL / Ration / SECC beneficiary records",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("requires_no_pucca_house"):
        rules.append({
            "field": "owns_pucca_house",
            "operator": "==",
            "value": False,
            "severity": "soft",
            "label": "Does not already own a pucca house",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    if item.get("requires_unorganised"):
        rules.append({
            "field": "is_unorganised_worker",
            "operator": "==",
            "value": True,
            "severity": "soft",
            "label": "Works in the unorganised sector (not covered by EPFO/ESIC)",
            "is_override": False,
            "sort_order": order,
        })
        order += 1

    scheme_id = item["id"]
    return {
        "id": scheme_id,
        "name_en": item["name_en"],
        "name_hi": item["name_hi"],
        "category": item.get("category") or CATEGORY_BY_ID.get(scheme_id, "General Welfare"),
        "benefit": item["benefit"],
        "notes": item.get("notes", ""),
        "is_active": True,
        "source_url": item.get("source_url", ""),
        "authority": item.get("authority", "Government of India"),
        "last_verified": item.get("last_verified", ""),
        "valid_until": item.get("valid_until"),
        "rules": rules,
        "documents": item.get("documents", []),
    }


def migrate_json_to_sqlite(
    json_path: str = "schemes.json",
    db_path: str = "gram_yojana.db",
    overwrite: bool = True,
) -> dict[str, int]:
    init_db(db_path)
    raw_data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    if not isinstance(raw_data, list):
        raise ValueError("schemes.json must contain a top-level JSON list of schemes.")

    inserted = 0
    updated = 0
    skipped = 0

    for item in raw_data:
        payload = convert_legacy_scheme(item)
        existing = get_scheme_by_id(payload["id"], db_path=db_path)
        if existing is None:
            create_scheme(payload, db_path=db_path)
            inserted += 1
        elif overwrite:
            update_scheme(payload["id"], payload, db_path=db_path)
            updated += 1
        else:
            skipped += 1

    return {"inserted": inserted, "updated": updated, "skipped": skipped, "total": len(raw_data)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate schemes.json into SQLite database.")
    parser.add_argument("--json", default="schemes.json", help="Path to source schemes.json")
    parser.add_argument("--db", default="gram_yojana.db", help="Path to target SQLite DB")
    parser.add_argument("--no-overwrite", action="store_true", help="Skip schemes that already exist in DB")
    args = parser.parse_args()

    summary = migrate_json_to_sqlite(
        json_path=args.json,
        db_path=args.db,
        overwrite=not args.no_overwrite,
    )
    print(f"Migration complete: {summary}")
