import streamlit as st

import database as dbm
import ui

ui.page_header("Search items", "Look through lost and found reports. Contact details stay private.")
c1, c2, c3, c4 = st.columns([2, 1.2, 1.4, 1.1])
q = c1.text_input("Search by item name", placeholder="e.g. bottle, AirPods…")
cat = c2.selectbox("Category", ["All"] + dbm.CATEGORIES)
loc = c3.selectbox("Location", ["All"] + dbm.locations())
typ = c4.selectbox("Status", ["All", "Lost", "Found"])

rows = []
for kind in ("lost", "found"):
    if typ.lower() in ("all", kind):
        rows += [(kind, i) for i in dbm.list_items(kind, statuses=dbm.VISIBLE, q=q, category="" if cat == "All" else cat,
                                                  location="" if loc == "All" else loc, limit=60)]
rows.sort(key=lambda r: (r[1]["created_at"], r[1]["id"]), reverse=True)

if not rows:
    ui.empty_state("No items found", "Try a different word, or clear the filters. You can also report the item.")
    st.stop()

best = {}
for r in dbm.match_rows():
    m = r["match"]
    for k in ("lost", "found"):
        key = (k, m[f"{k}_id"])
        best[key] = max(best.get(key, 0), m["score"])
cards = []
for kind, it in rows:
    sc = best.get((kind, it["id"]))
    chip = (f"<p class='meta' style='margin-top:.4rem'>✨ Best possible match: <b>{round(sc)}%</b></p>" if sc else "")
    cards.append(ui.item_card(it, kind, chip))
st.caption(f"{len(rows)} result(s)")
ui.card_grid(cards)

st.markdown("<div class='section-title'>Matching results</div><p class='section-sub'>Pick a report to see which reports it may match. A match is a lead, not proof of ownership.</p>", unsafe_allow_html=True)
labels = {f"{ui.ref(k, i['id'])} · {i['item_name']}": (k, i['id']) for k, i in rows}
choice = st.selectbox("Report", list(labels))
kind, iid = labels[choice]
found = [r for r in dbm.match_rows() if r["match"][f"{kind}_id"] == iid]
if found:
    st.markdown("".join(ui.match_card(r) for r in found), unsafe_allow_html=True)
    if st.button("Open Smart Matches to request verification"):
        st.switch_page("pages/matches.py")
else:
    ui.empty_state("No matches yet", "New reports are compared automatically. Check back after more items are handed in.")
