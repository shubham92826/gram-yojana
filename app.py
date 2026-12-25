import streamlit as st
from eligibility import load_schemes, evaluate_eligibility

st.set_page_config(page_title="Gram Yojana Finder", page_icon="🌾", layout="centered")

st.title("🌾 Gram Yojana Eligibility Finder")
st.caption("Quickly check Indian government schemes you may qualify for. No login or ID numbers required.")

schemes = load_schemes("schemes.json")

with st.form("profile_form"):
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
        annual_income = st.number_input("Annual Family Income (₹)", min_value=0, step=10000, value=80000)

    st.markdown("**1. Household & Asset Checks:**")
    c1, c2, c3 = st.columns(3)
    owns_land = c1.checkbox("Own cultivable land")
    owns_5plus_acres = c2.checkbox("Own 5+ acres farm land")
    has_bpl_or_secc = c3.checkbox("BPL / Ration / SECC list")

    c4, c5, c6 = st.columns(3)
    owns_pucca_house = c4.checkbox("Already own pucca house")
    owns_vehicle_or_tractor = c5.checkbox("Own 2/3/4-wheeler or tractor")
    has_kcc_50k_plus = c6.checkbox("KCC limit ₹50,000+")

    st.markdown("**2. Income, Savings & Exclusions:**")
    e1, e2, e3 = st.columns(3)
    is_tax_payer = e1.checkbox("Family pays income tax")
    is_govt_employee = e2.checkbox("Govt. employee (non-Group D)")
    has_high_savings = e3.checkbox("High bank balance / FD (>₹5L)")

    has_high_pension = st.checkbox("Retired pension ≥ ₹10,000/month")

    submitted = st.form_submit_button("Check Eligibility / पात्रता देखें", type="primary")

if submitted:
    is_professional = occupation.startswith("professional")
    profile = {
        "state": state,
        "age": age,
        "occupation": "professional" if is_professional else occupation,
        "is_rural": is_rural,
        "annual_income": annual_income,
        "owns_land": owns_land,
        "owns_5plus_acres": owns_5plus_acres,
        "has_bpl_or_secc": has_bpl_or_secc,
        "owns_pucca_house": owns_pucca_house,
        "owns_vehicle_or_tractor": owns_vehicle_or_tractor,
        "has_kcc_50k_plus": has_kcc_50k_plus,
        "is_tax_payer": is_tax_payer,
        "is_govt_employee": is_govt_employee,
        "has_high_savings": has_high_savings,
        "is_professional": is_professional,
        "has_high_pension": has_high_pension,
    }

    eligible, maybe = evaluate_eligibility(profile, schemes)

    st.divider()
    st.subheader(f"✅ Eligible Now ({len(eligible)})")
    checklist_lines = ["Gram Yojana Eligibility Checklist", "=" * 35, ""]

    if not eligible:
        st.info("No direct matches found based on your income/exclusion filters.")
    for item in eligible:
        s = item["scheme"]
        with st.expander(f"{s['name_en']} | {s['name_hi']}", expanded=True):
            st.write(f"**Benefit:** {s['benefit']}")
            st.write("**Documents to carry:**")
            for doc in s["documents"]:
                st.write(f"- {doc}")
            st.write(f"**Official portal:** [{s['source_url']}]({s['source_url']}) *(Verified: {s['last_verified']})*")
            checklist_lines.extend([
                f"[ELIGIBLE] {s['name_en']} ({s['name_hi']})",
                f"Benefit: {s['benefit']}",
                "Docs: " + ", ".join(s["documents"]),
                f"Link: {s['source_url']}",
                ""
            ])

    if maybe:
        st.subheader(f"🔎 Check These Conditions ({len(maybe)})")
        for item in maybe:
            s = item["scheme"]
            with st.expander(f"{s['name_en']} | {s['name_hi']}"):
                st.write(f"**Benefit:** {s['benefit']}")
                for p in item["pending"]:
                    st.warning(p)
                st.write("**Documents to carry:** " + ", ".join(s["documents"]))
                st.write(f"**Official portal:** [{s['source_url']}]({s['source_url']})")

    st.download_button(
        label="📄 Download Checklist (.txt)",
        data="\n".join(checklist_lines),
        file_name="scheme_checklist.txt",
        mime="text/plain"
    )
    st.caption("Disclaimer: Eligibility rules change periodically. Always confirm on the official .gov.in portal or at your nearest CSC/Block office before applying.")
