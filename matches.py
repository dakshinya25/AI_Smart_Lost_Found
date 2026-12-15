import streamlit as st

import database as dbm
import matching
import ui

ui.page_header("Smart matches", "Lost and found reports that look alike, scored on seven signals.")
ui.notice("<b>A possible match is not proof of ownership.</b> Staff will ask you to prove the item is yours "
          "(for example an unseen detail, or its contents) before it is returned.", "warn")
st.write("")
c1, c2, c3 = st.columns([1.4, 1.4, 1])
minimum = c1.slider("Minimum match score", 40, 95, 50, step=5)
status = c2.selectbox("Status", ["All", "Not verified yet", "Waiting for control room", "Ownership verified", "Item returned"])
with c3:
    st.write("")
    if st.button("Re-run matching", width="stretch"):
        with ui.loading("Comparing all active reports…"):
            n = matching.refresh_matches()
        st.toast(f"Matching refreshed: {n} possible match(es)", icon="✨")

key = {"Not verified yet": "possible", "Waiting for control room": "verification_requested",
       "Ownership verified": "verified", "Item returned": "returned"}.get(status)
rows = dbm.match_rows(statuses=(key,) if key else None, min_score=minimum)
if not rows:
    ui.empty_state("No matches at this score", "Lower the minimum score, or wait until more items are reported.")
for r in rows:
    m = r["match"]
    st.markdown(ui.match_card(r), unsafe_allow_html=True)
    if m["status"] == "possible":
        a, b = st.columns([2, 1])
        who = a.text_input("Your name (reporter of the lost item)", key=f"who_{m['id']}", max_chars=80,
                           placeholder="Enter the name used on the report")
        b.write("")
        if b.button("Request admin verification", key=f"req_{m['id']}", type="primary", width="stretch"):
            if who.strip().lower().split()[:1] != r["lost"]["reporter_name"].lower().split()[:1]:
                st.error("That name does not match the lost report. Enter the name you used when reporting.")
            else:
                dbm.set_match_status(m["id"], "verification_requested", who.strip())
                st.toast("Verification requested. Visit the control room with photo ID.", icon="📨")
                st.rerun()
    elif m["status"] == "verification_requested":
        ui.notice("📨 Verification requested. Please visit the <b>control room</b> with a photo ID.")
    st.write("")
