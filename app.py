from pathlib import Path
from typing import Any

import streamlit as st

from db import DEFAULT_DB_PATH, get_schemes_for_engine, init_db
from migrate_json import migrate_json_to_sqlite
from rule_engine import evaluate_all_schemes

st.set_page_config(page_title="Gram Yojana Finder", page_icon="🌾", layout="centered")


def ensure_database_ready(db_path: str = DEFAULT_DB_PATH, seed_json: str = "schemes.json") -> None:
    init_db(db_path)
    if not get_schemes_for_engine(db_path) and Path(seed_json).exists():
        migrate_json_to_sqlite(json_path=seed_json, db_path=db_path, overwrite=False)


def parse_tri_state(choice: str) -> bool | None:
    if choice.startswith("Yes"):
        return True
    if choice.startswith("No "):
        return False
    return None


def matches_filters(scheme: dict[str, Any], selected_category: str, search_query: str) -> bool:
    if selected_category != "All Categories" and scheme.get("category") != selected_category:
        return False
    if search_query:
        q = search_query.strip().lower()
        haystack = " ".join([
            scheme.get("name_en", ""),
            scheme.get("name_hi", ""),
            scheme.get("category", ""),
            scheme.get("benefit", ""),
            scheme.get("notes", ""),
        ]).lower()
        return q in haystack
    return True


def render_scheme_card(item: dict[str, Any], expanded: bool = False) -> None:
    s = item["scheme"]
    title = f"{s['name_en']} | {s['name_hi']}  —  `{s.get('category', 'General')}`"

    with st.expander(title, expanded=expanded):
        st.write(f"**Benefit / लाभ:** {s['benefit']}")
        if item.get("override_used"):
            st.success("Qualifies via universal priority rule (e.g., 70+ senior citizen coverage).")

        if item["passed"]:
            st.markdown("**✅ Conditions Passed:**")
            for reason in item["passed"]:
                st.write(f"- {reason}")

        if item["needs_verification"]:
            st.markdown("**🔎 Needs Verification:**")
            for reason in item["needs_verification"]:
                st.warning(reason)

        if item["failed"]:
            st.markdown("**❌ Conditions Not Met:**")
            for reason in item["failed"]:
                st.error(reason)

        if s.get("documents"):
            st.markdown("**📄 Documents to carry / आवश्यक दस्तावेज़:**")
            for doc in s["documents"]:
                st.write(f"- {doc}")

        if s.get("notes"):
            st.caption(f"Note: {s['notes']}")

        if s.get("source_url"):
            verified_str = f" *(Verified: {s['last_verified']})*" if s.get("last_verified") else ""
            st.write(f"**Official portal:** [{s['source_url']}]({s['source_url']}){verified_str}")


ensure_database_ready()
all_schemes = get_schemes_for_engine()

st.title("🌾 Gram Yojana Eligibility Finder")
st.caption("ग्राम योजना पात्रता खोजक — Check Indian government schemes you may qualify for. No login or ID numbers required.")

if not all_schemes:
    st.error("No schemes found in the database. Run `python migrate_json.py` or add schemes via the Admin panel.")
    st.stop()

with st.form("profile_form"):
    st.markdown("### 1. Basic Details / बुनियादी जानकारी")
    col1, col2 = st.columns(2)
    with col1:
        state = st.selectbox("State / राज्य", ["Bihar", "Uttar Pradesh", "Jharkhand", "Madhya Pradesh", "Other"])
        age = st.number_input("Age / उम्र", min_value=0, max_value=110, value=35)
        occupation = st.selectbox(
            "Occupation / पेशा",
            [
                "farmer",
                "labourer",
                "artisan",
                "student",
                "shopkeeper",
                "professional (Doctor/Engineer/CA/Lawyer/Architect)",
                "other",
            ],
        )
    with col2:
        is_rural = st.radio("Area / क्षेत्र", ["Rural (ग्रामीण)", "Urban (शहरी)"]) == "Rural (ग्रामीण)"
        annual_income = st.number_input("Annual Family Income (₹) / वार्षिक पारिवारिक आय", min_value=0, step=10000, value=80000)

    st.markdown("### 2. Household & Eligibility Checks / परिवार और पात्रता जांच")
    st.caption("Choose **Not Sure** if you are uncertain — the app will mark it for verification instead of rejecting you.")

    tri_options = ["Not Sure (पता नहीं)", "Yes (हाँ)", "No (नहीं)"]
    c1, c2, c3 = st.columns(3)
    owns_land_choice = c1.selectbox("Own cultivable land? / कृषि भूमि?", tri_options)
    bpl_choice = c2.selectbox("BPL / SECC list? / बीपीएल सूची?", tri_options)
    pucca_house_choice = c3.selectbox("Own pucca house? / पक्का मकान?", tri_options)

    c4, c5, c6 = st.columns(3)
    unorganised_choice = c4.selectbox("Unorganised worker? / असंगठित कामगार?", tri_options)
    tax_choice = c5.selectbox("Family pays income tax? / आयकर दाता?", ["No (नहीं)", "Yes (हाँ)", "Not Sure (पता नहीं)"])
    govt_choice = c6.selectbox("Govt. employee in family? / सरकारी कर्मचारी?", ["No (नहीं)", "Yes (हाँ)", "Not Sure (पता नहीं)"])

    pension_choice = st.selectbox(
        "Retired pension ≥ ₹10,000/month? / ₹10,000+ पेंशन?",
        ["No (नहीं)", "Yes (हाँ)", "Not Sure (पता नहीं)"],
    )

    submitted = st.form_submit_button("Check Eligibility / पात्रता देखें", type="primary")

if submitted:
    is_professional = occupation.startswith("professional")
    profile = {
        "state": state,
        "age": age,
        "occupation": "professional" if is_professional else occupation,
        "is_rural": is_rural,
        "annual_income": annual_income,
        "monthly_income": round(annual_income / 12, 2),
        "owns_land": parse_tri_state(owns_land_choice),
        "has_bpl_or_secc": parse_tri_state(bpl_choice),
        "owns_pucca_house": parse_tri_state(pucca_house_choice),
        "is_unorganised_worker": parse_tri_state(unorganised_choice),
        "is_tax_payer": parse_tri_state(tax_choice),
        "is_govt_employee": parse_tri_state(govt_choice),
        "is_professional": is_professional,
        "has_high_pension": parse_tri_state(pension_choice),
    }
    st.session_state["last_profile"] = profile
    st.session_state["last_results"] = evaluate_all_schemes(profile, all_schemes)

if "last_results" in st.session_state:
    results = st.session_state["last_results"]

    st.divider()
    st.markdown("### Assessment Results / पात्रता परिणाम")

    categories = ["All Categories"] + sorted({s.get("category", "General") for s in all_schemes})
    f1, f2 = st.columns([1, 2])
    selected_category = f1.selectbox("Filter by Category / श्रेणी", categories)
    search_query = f2.text_input("Search scheme / योजना खोजें", placeholder="e.g., pension, PM-KISAN, किसान...")

    eligible_list = [r for r in results["eligible"] if matches_filters(r["scheme"], selected_category, search_query)]
    verify_list = [r for r in results["needs_verification"] if matches_filters(r["scheme"], selected_category, search_query)]
    not_eligible_list = [r for r in results["not_eligible"] if matches_filters(r["scheme"], selected_category, search_query)]

    tab_eligible, tab_verify, tab_not_eligible = st.tabs([
        f"✅ Eligible ({len(eligible_list)})",
        f"🔎 Needs Verification ({len(verify_list)})",
        f"❌ Not Eligible ({len(not_eligible_list)})",
    ])

    with tab_eligible:
        if not eligible_list:
            st.info("No directly eligible schemes match the current filters.")
        for item in eligible_list:
            render_scheme_card(item, expanded=True)

    with tab_verify:
        if not verify_list:
            st.info("No schemes currently require extra verification.")
        for item in verify_list:
            render_scheme_card(item, expanded=False)

    with tab_not_eligible:
        if not not_eligible_list:
            st.info("No schemes were excluded under the current filters.")
        for item in not_eligible_list:
            render_scheme_card(item, expanded=False)

    checklist_lines = ["Gram Yojana Eligibility Checklist", "=" * 35, ""]
    for item in eligible_list:
        s = item["scheme"]
        checklist_lines.extend([
            f"[ELIGIBLE] {s['name_en']} ({s['name_hi']})",
            f"Benefit: {s['benefit']}",
            "Docs: " + ", ".join(s.get("documents", [])),
            f"Portal: {s.get('source_url', '')}",
            "",
        ])
    for item in verify_list:
        s = item["scheme"]
        checklist_lines.extend([
            f"[NEEDS VERIFICATION] {s['name_en']} ({s['name_hi']})",
            "Check: " + "; ".join(item["needs_verification"]),
            "Docs: " + ", ".join(s.get("documents", [])),
            f"Portal: {s.get('source_url', '')}",
            "",
        ])

    st.download_button(
        label="📄 Download Checklist (.txt)",
        data=chr(10).join(checklist_lines),
        file_name="gram_yojana_checklist.txt",
        mime="text/plain",
    )
    st.caption(
        "Disclaimer: Eligibility rules change periodically. Always confirm on the official .gov.in portal "
        "or at your nearest CSC/Block office before applying."
    )
