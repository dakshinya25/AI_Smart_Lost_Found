"""AI Smart Lost & Found: Streamlit entry point.   Run:  streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="AI Smart Lost & Found", page_icon="🔎", layout="wide", initial_sidebar_state="expanded")

import database  # noqa: E402,F401  (creates tables on import)
import ui  # noqa: E402

ui.inject_css()
st.logo("assets/logo.svg", size="large")
nav = st.navigation([
    st.Page("pages/home.py", title="Home", icon="🏠", default=True),
    st.Page("pages/report_lost.py", title="Report lost item", icon="🔎"),
    st.Page("pages/report_found.py", title="Report found item", icon="📦"),
    st.Page("pages/search.py", title="Search items", icon="🧭"),
    st.Page("pages/matches.py", title="Smart matches", icon="✨"),
    st.Page("pages/admin.py", title="Admin", icon="🛡️"),
])
with st.sidebar:
    st.markdown("---")
    st.markdown("**Control room**  \nHand found items in here and bring photo ID to collect lost ones.")
    st.caption("🔒 Contact details are visible to authorised staff only.")
nav.run()
