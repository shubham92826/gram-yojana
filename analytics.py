import pandas as pd
import plotly.express as px
import streamlit as st

from db import DEFAULT_DB_PATH, get_connection, init_db, list_schemes

st.set_page_config(page_title="Analytics – Gram Yojana", page_icon="📊", layout="wide")

init_db(DEFAULT_DB_PATH)

st.title("📊 Gram Yojana – Analytics & Insights")
st.caption("Overview of schemes, eligibility rule structure, and assessment activity from SQLite.")

schemes = list_schemes(include_inactive=True, db_path=DEFAULT_DB_PATH)

if not schemes:
    st.warning("No schemes found in SQLite yet. Run `migrate_json.py` or add schemes in Admin.")
    st.stop()

df_schemes = pd.DataFrame([
    {
        "id": s["id"],
        "name_en": s["name_en"],
        "name_hi": s["name_hi"],
        "category": s.get("category", "General Welfare"),
        "is_active": "Active" if s.get("is_active") else "Inactive",
        "total_rules": len(s.get("rules", [])),
        "hard_rules": sum(1 for r in s.get("rules", []) if r.get("severity") != "soft" and not r.get("is_override")),
        "soft_checks": sum(1 for r in s.get("rules", []) if r.get("severity") == "soft"),
        "override_rules": sum(1 for r in s.get("rules", []) if r.get("is_override")),
        "doc_count": len(s.get("documents", [])),
        "has_portal_link": bool(s.get("source_url")),
    }
    for s in schemes
])

# Top KPI metrics
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Schemes", len(df_schemes))
k2.metric("Active Schemes", int((df_schemes["is_active"] == "Active").sum()))
k3.metric("Total Rules", int(df_schemes["total_rules"].sum()))
k4.metric("Avg. Docs / Scheme", round(float(df_schemes["doc_count"].mean()), 1))

st.divider()

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Schemes by Category")
    cat_counts = (
        df_schemes.groupby(["category", "is_active"], as_index=False)
        .size()
        .rename(columns={"size": "count"})
    )
    fig_cat = px.bar(
        cat_counts,
        x="count",
        y="category",
        color="is_active",
        orientation="h",
        barmode="stack",
        labels={"count": "Number of Schemes", "category": "Category", "is_active": "Status"},
    )
    fig_cat.update_layout(yaxis={"categoryorder": "total ascending"}, margin=dict(l=10, r=10, t=20, b=20))
    st.plotly_chart(fig_cat, use_container_width=True)

with col_right:
    st.subheader("Hard vs. Soft Verification Rules per Scheme")
    melted = df_schemes.melt(
        id_vars=["name_en"],
        value_vars=["hard_rules", "soft_checks"],
        var_name="rule_type",
        value_name="count",
    )
    melted["rule_type"] = melted["rule_type"].map({
        "hard_rules": "Hard Rules",
        "soft_checks": "Soft / Verification Checks",
    })
    fig_rules = px.bar(
        melted,
        x="name_en",
        y="count",
        color="rule_type",
        barmode="group",
        labels={"name_en": "Scheme", "count": "Rule Count", "rule_type": "Rule Type"},
    )
    fig_rules.update_layout(xaxis_tickangle=-25, margin=dict(l=10, r=10, t=20, b=20))
    st.plotly_chart(fig_rules, use_container_width=True)

st.divider()

# Assessment logs section (if rows exist)
with get_connection(DEFAULT_DB_PATH) as conn:
    logs_df = pd.read_sql_query("SELECT * FROM assessment_logs ORDER BY id DESC;", conn)

st.subheader("Eligibility Check Activity Logs")
if logs_df.empty:
    st.info(
        "No assessment logs recorded yet (`assessment_logs` table is currently empty). "
        "You can wire `INSERT INTO assessment_logs` in `app.py` later when you want to track anonymized usage counts."
    )
else:
    c_a, c_b = st.columns(2)
    with c_a:
        if "state" in logs_df.columns and logs_df["state"].notna().any():
            state_df = logs_df.groupby("state", as_index=False).size().rename(columns={"size": "checks"})
            fig_state = px.pie(state_df, names="state", values="checks", title="Checks by State")
            st.plotly_chart(fig_state, use_container_width=True)
    with c_b:
        avg_df = pd.DataFrame({
            "Bucket": ["Eligible", "Needs Verification", "Not Eligible"],
            "Avg Schemes": [
                round(float(logs_df["eligible_count"].mean()), 2),
                round(float(logs_df["needs_verification_count"].mean()), 2),
                round(float(logs_df["not_eligible_count"].mean()), 2),
            ],
        })
        fig_avg = px.bar(avg_df, x="Bucket", y="Avg Schemes", title="Average Scheme Buckets per Check")
        st.plotly_chart(fig_avg, use_container_width=True)

st.subheader("Scheme Catalogue Table")
st.dataframe(
    df_schemes[["id", "name_en", "name_hi", "category", "is_active", "total_rules", "soft_checks", "doc_count"]],
    use_container_width=True,
    hide_index=True,
)
