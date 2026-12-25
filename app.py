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
            ["farmer", "labourer", "artisan", "student", "shopkeeper", "other"]
        )
    with col2:
        is_rural = st.radio("Area / क्षेत्र", ["Rural (ग्रामीण)", "Urban (शहरी)"]) == "Rural (ग्रामीण)"
        annual_income = st.number_input("Annual Family Income (₹)", min_value=0, step=10000, value=80000)

    st.markdown("**Quick yes/no checks:**")
    c1, c2, c3 = st.columns(3)
    owns_land = c1.checkbox("Own cultivable land")
    has_bpl_or_secc = c2.checkbox("BPL / Ration / SECC list")
    owns_pucca_house = c3.checkbox("Already own pucca house")

    c4, c5 = st.columns(2)
    is_tax_payer = c4.checkbox("Anyone in family pays income tax")
    is_govt_employee = c5.checkbox("Govt. employee in family")

    submitted = st.form_submit_button("Check Eligibility / पात्रता देखें", type="primary")

if submitted:
    profile = {
        "state": state,
        "age": age,
        "occupation": occupation,
        "is_rural": is_rural,
        "annual_income": annual_income,
        "owns_land": owns_land,
        "has_bpl_or_secc": has_bpl_or_secc,
        "owns_pucca_house": owns_pucca_house,
        "is_tax_payer": is_tax_payer,
        "is_govt_employee": is_govt_employee,
    }

    eligible, maybe = evaluate_eligibility(profile, schemes)

    st.divider()
    st.subheader(f"✅ Eligible Now ({len(eligible)})")
    checklist_lines = ["Gram Yojana Eligibility Checklist", "=" * 35, ""]

    if not eligible:
        st.info("No direct matches found from this starter set. Check the section below or verify on myScheme.")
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