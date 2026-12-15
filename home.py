import streamlit as st

import database as dbm
import ui

s = dbm.stats()
matches = [r for r in dbm.match_rows(statuses=("possible", "verification_requested", "verified"))]
st.markdown(
    "<div class='hero'><div><h1>Lost Something? Let's Find It!</h1>"
    "<p>AI Smart Lost &amp; Found helps students and staff reunite with belongings. Report an item, let image recognition "
    "suggest its category, and our matching engine compares every lost and found report for you. The control room "
    "always verifies ownership before anything is handed back.</p></div>" + ui.HERO_SVG + "</div>", unsafe_allow_html=True)

b1, b2, b3, _ = st.columns([1, 1, 1, 1.4])
if b1.button("Report lost item", type="primary", width="stretch"): st.switch_page("pages/report_lost.py")
if b2.button("Report found item", width="stretch"): st.switch_page("pages/report_found.py")
if b3.button("Search items", width="stretch"): st.switch_page("pages/search.py")

st.write("")
cols = st.columns(4)
for col, (icon, n, lbl) in zip(cols, [("🔎", s["lost"], "Total lost items"), ("📦", s["found"], "Total found items"),
                                      ("✨", len(matches), "Possible matches"), ("🤝", s["returned"], "Returned items")]):
    col.markdown(ui.stat_card(icon, n, lbl), unsafe_allow_html=True)

st.markdown("<div class='section-title'>Recent reports</div><p class='section-sub'>Names are shortened and contact details are never shown publicly.</p>", unsafe_allow_html=True)
l, f = st.columns(2)
for col, kind, title in ((l, "lost", "Recently lost"), (f, "found", "Recently found")):
    with col:
        st.markdown(f"**{title}**")
        items = dbm.list_items(kind, statuses=dbm.VISIBLE, limit=3)
        if items:
            st.markdown("".join(ui.item_card(i, kind) for i in items), unsafe_allow_html=True)
        else:
            ui.empty_state(f"No {kind} reports yet", f"Be the first to report a {kind} item.")

st.markdown("<div class='section-title'>How it works</div>", unsafe_allow_html=True)
steps = [("Report", "Tell us what you lost, or hand in what you found, with a photo and a few details."),
         ("Recognise", "A trained model suggests the category from the photo. You can always correct it."),
         ("Match", "We score every lost and found pair on category, name, colour, description, place, date and photo."),
         ("Verify and return", "Control room staff check proof of ownership, then return the item.")]
st.markdown("<div class='steps'>" + "".join(f"<div class='card step'><b class='n'>{i}</b><h4 style='margin:0'>{t}</h4><p>{d}</p></div>"
            for i, (t, d) in enumerate(steps, 1)) + "</div>", unsafe_allow_html=True)
st.write("")
ui.notice("<b>Found something?</b> Please hand it to the <b>college control room</b> after submitting the report. "
          "<b>Lost something?</b> Visit the control room with your reference number and a photo ID.")
