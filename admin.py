import hmac
import json
import streamlit as st

from db import (
    DEFAULT_DB_PATH,
    create_scheme,
    delete_scheme,
    get_scheme_by_id,
    init_db,
    list_schemes,
    update_scheme,
)
from rule_engine import SUPPORTED_OPERATORS

st.set_page_config(page_title="Admin – Gram Yojana", page_icon="🛠️", layout="wide")


def check_admin_access() -> bool:
    """
    Fail-closed admin gate:
    - Refuses access if ADMIN_KEY is missing or empty in st.secrets.
    - Uses constant-time comparison (hmac.compare_digest) to prevent timing attacks.
    """
    expected_key = None
    try:
        expected_key = st.secrets.get("ADMIN_KEY")
    except Exception:
        expected_key = None

    if not expected_key:
        st.error(
            "🔒 Admin access is disabled because `ADMIN_KEY` is not configured in `st.secrets`. "
            "Set `ADMIN_KEY` in your Streamlit Cloud App Settings → Secrets (or `.streamlit/secrets.toml` locally)."
        )
        return False

    url_key = st.query_params.get("key")
    if isinstance(url_key, str) and hmac.compare_digest(url_key, expected_key):
        st.session_state["admin_unlocked"] = True

    if st.session_state.get("admin_unlocked"):
        return True

    st.warning("🔒 Admin access is protected.")
    entered = st.text_input("Enter Admin Key (or open via your bookmarked `?key=...` URL)", type="password")
    if entered:
        if hmac.compare_digest(entered, expected_key):
            st.session_state["admin_unlocked"] = True
            st.rerun()
        else:
            st.error("Invalid key.")
    return False


def parse_rules_json(raw_text: str) -> tuple[list[dict] | None, str | None]:
    try:
        rules = json.loads(raw_text)
        if not isinstance(rules, list):
            return None, "Rules JSON must be a list `[...]`."
        for idx, r in enumerate(rules, start=1):
            if not isinstance(r, dict):
                return None, f"Rule #{idx} must be an object `{{...}}`."
            if not r.get("field"):
                return None, f"Rule #{idx} is missing `field`."
            if r.get("operator") not in SUPPORTED_OPERATORS:
                return None, f"Rule #{idx} has unsupported operator `{r.get('operator')}`. Allowed: {sorted(SUPPORTED_OPERATORS)}"
            if "value" not in r:
                return None, f"Rule #{idx} is missing `value`."
        return rules, None
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON syntax: {exc}"


init_db(DEFAULT_DB_PATH)

st.title("🛠️ Gram Yojana – Admin Dashboard")
st.caption("Add, edit, or delete government schemes, dynamic eligibility rules, documents, and official verification links.")

if not check_admin_access():
    st.stop()

CATEGORIES = [
    "Agriculture & Farming",
    "Health",
    "Rural Employment",
    "Housing",
    "Livelihood & Skills",
    "Social Security & Labour",
    "Pension & Senior Citizens",
    "General Welfare",
]

SAMPLE_RULE_TEMPLATE = json.dumps(
    [
        {
            "field": "age",
            "operator": ">=",
            "value": 18,
            "severity": "hard",
            "label": "Minimum age 18 years",
            "is_override": False,
        },
        {
            "field": "annual_income",
            "operator": "<=",
            "value": 200000,
            "severity": "hard",
            "label": "Annual family income ≤ ₹2,00,000",
            "is_override": False,
        },
    ],
    indent=2,
    ensure_ascii=False,
)

tab_view, tab_add, tab_edit = st.tabs(["📋 All Schemes", "➕ Add New Scheme", "✏️ Edit / Delete Scheme"])

with tab_view:
    schemes = list_schemes(include_inactive=True, db_path=DEFAULT_DB_PATH)
    st.metric("Total Schemes in SQLite", len(schemes))
    for s in schemes:
        status_badge = "🟢 Active" if s["is_active"] else "⚪ Inactive"
        with st.expander(f"{s['name_en']} | {s['name_hi']}  —  {status_badge}"):
            st.write(f"**ID:** `{s['id']}` | **Category:** {s['category']} | **Rules:** {len(s['rules'])}")
            st.write(f"**Benefit:** {s['benefit']}")
            st.write(f"**Official Link:** [{s['source_url']}]({s['source_url']}) *(Verified: {s['last_verified'] or 'N/A'})*")
            if s.get("valid_until"):
                st.write(f"**Valid Until:** {s['valid_until']}")
            st.write("**Documents:** " + (", ".join(s["documents"]) if s["documents"] else "None"))

with tab_add:
    with st.form("add_scheme_form"):
        c1, c2 = st.columns(2)
        new_id = c1.text_input("Scheme ID (unique slug)", placeholder="e.g., pm-ujjwala")
        new_category = c2.selectbox("Category", CATEGORIES)

        n1, n2 = st.columns(2)
        new_name_en = n1.text_input("Name (English)", placeholder="PM Ujjwala Yojana")
        new_name_hi = n2.text_input("Name (Hindi)", placeholder="पीएम उज्ज्वला योजना")

        new_benefit = st.text_area("Benefit Summary")
        new_notes = st.text_area("Notes / Exceptions (optional)")

        s1, s2, s3 = st.columns(3)
        new_url = s1.text_input("Official Portal URL", placeholder="https://...")
        new_authority = s2.text_input("Authority / Ministry", value="Government of India")
        new_verified = s3.text_input("Last Verified (YYYY-MM)", value="2026-12")

        new_valid_until = st.text_input("Valid Until (optional, e.g. 2027-03-31)", value="")
        new_docs_text = st.text_area("Required Documents (one per line)", placeholder="Aadhaar card\nRation card\nBank passbook")
        new_rules_text = st.text_area("Dynamic Eligibility Rules (JSON list)", value=SAMPLE_RULE_TEMPLATE, height=220)
        new_active = st.checkbox("Active (visible to users)", value=True)

        create_btn = st.form_submit_button("Create Scheme", type="primary")

    if create_btn:
        parsed_rules, rule_err = parse_rules_json(new_rules_text)
        if not new_id.strip() or not new_name_en.strip() or not new_name_hi.strip() or not new_benefit.strip():
            st.error("Scheme ID, English Name, Hindi Name, and Benefit are required.")
        elif rule_err:
            st.error(rule_err)
        elif get_scheme_by_id(new_id.strip(), db_path=DEFAULT_DB_PATH):
            st.error(f"A scheme with ID `{new_id.strip()}` already exists.")
        else:
            docs_list = [line.strip() for line in new_docs_text.splitlines() if line.strip()]
            create_scheme(
                {
                    "id": new_id.strip(),
                    "name_en": new_name_en.strip(),
                    "name_hi": new_name_hi.strip(),
                    "category": new_category,
                    "benefit": new_benefit.strip(),
                    "notes": new_notes.strip(),
                    "is_active": new_active,
                    "source_url": new_url.strip(),
                    "authority": new_authority.strip(),
                    "last_verified": new_verified.strip(),
                    "valid_until": new_valid_until.strip() or None,
                    "documents": docs_list,
                    "rules": parsed_rules,
                },
                db_path=DEFAULT_DB_PATH,
            )
            st.success(f"Scheme `{new_id.strip()}` added successfully!")
            st.rerun()

with tab_edit:
    all_items = list_schemes(include_inactive=True, db_path=DEFAULT_DB_PATH)
    if not all_items:
        st.info("No schemes available to edit.")
    else:
        id_map = {f"{s['name_en']} ({s['id']})": s["id"] for s in all_items}
        selected_label = st.selectbox("Select Scheme to Edit", list(id_map.keys()))
        selected_id = id_map[selected_label]
        scheme = get_scheme_by_id(selected_id, db_path=DEFAULT_DB_PATH)

        if scheme:
            with st.form(f"edit_form_{selected_id}"):
                e1, e2 = st.columns(2)
                edit_name_en = e1.text_input("Name (English)", value=scheme["name_en"])
                edit_name_hi = e2.text_input("Name (Hindi)", value=scheme["name_hi"])

                cat_idx = CATEGORIES.index(scheme["category"]) if scheme["category"] in CATEGORIES else 0
                edit_category = st.selectbox("Category", CATEGORIES, index=cat_idx)
                edit_benefit = st.text_area("Benefit Summary", value=scheme["benefit"])
                edit_notes = st.text_area("Notes", value=scheme["notes"])

                u1, u2, u3 = st.columns(3)
                edit_url = u1.text_input("Official Portal URL", value=scheme["source_url"])
                edit_authority = u2.text_input("Authority", value=scheme["authority"])
                edit_verified = u3.text_input("Last Verified (YYYY-MM)", value=scheme["last_verified"])

                edit_valid_until = st.text_input("Valid Until (optional)", value=scheme["valid_until"] or "")
                edit_docs_text = st.text_area("Required Documents (one per line)", value="\n".join(scheme["documents"]))
                edit_rules_json = json.dumps(
                    [
                        {
                            "field": r["field"],
                            "operator": r["operator"],
                            "value": r["value"],
                            "severity": r["severity"],
                            "label": r["label"],
                            "is_override": r["is_override"],
                        }
                        for r in scheme["rules"]
                    ],
                    indent=2,
                    ensure_ascii=False,
                )
                edit_rules_text = st.text_area("Dynamic Rules (JSON list)", value=edit_rules_json, height=260)
                edit_active = st.checkbox("Active (visible to users)", value=scheme["is_active"])

                save_btn = st.form_submit_button("Save Changes", type="primary")

            if save_btn:
                parsed_rules, rule_err = parse_rules_json(edit_rules_text)
                if rule_err:
                    st.error(rule_err)
                else:
                    docs_list = [line.strip() for line in edit_docs_text.splitlines() if line.strip()]
                    update_scheme(
                        selected_id,
                        {
                            "name_en": edit_name_en,
                            "name_hi": edit_name_hi,
                            "category": edit_category,
                            "benefit": edit_benefit,
                            "notes": edit_notes,
                            "is_active": edit_active,
                            "source_url": edit_url,
                            "authority": edit_authority,
                            "last_verified": edit_verified,
                            "valid_until": edit_valid_until.strip() or None,
                            "documents": docs_list,
                            "rules": parsed_rules,
                        },
                        db_path=DEFAULT_DB_PATH,
                    )
                    st.success(f"Updated `{selected_id}`!")
                    st.rerun()

            st.divider()
            st.markdown("#### Danger Zone")
            if st.checkbox(f"Confirm I want to permanently delete `{selected_id}`"):
                if st.button("🗑️ Delete Scheme", type="secondary"):
                    delete_scheme(selected_id, db_path=DEFAULT_DB_PATH)
                    st.success(f"Deleted `{selected_id}`.")
                    st.rerun()
