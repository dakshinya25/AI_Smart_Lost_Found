import time

import pandas as pd
import streamlit as st

import database as dbm
import matching
import ui

SESSION_SECONDS = 30 * 60
ss = st.session_state
ui.page_header("Admin dashboard", "Control room staff only. Student contact details are shown here and nowhere else.")


def logout(msg=None):
    for k in ("admin_user", "admin_seen", "admin_must_change"):
        ss.pop(k, None)
    if msg:
        st.warning(msg)


if ss.get("admin_user") and time.time() - ss.get("admin_seen", 0) > SESSION_SECONDS:
    logout("Your session expired after 30 minutes. Please sign in again.")
ss["admin_seen"] = time.time() if ss.get("admin_user") else 0

if not ss.get("admin_user"):
    left, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        locked = ss.get("lock_until", 0) - time.time()
        with st.form("login"):
            st.markdown("#### 🔐 Staff sign in")
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            go = st.form_submit_button("Sign in", type="primary", disabled=locked > 0)
        if locked > 0:
            st.error(f"Too many failed attempts. Try again in {int(locked)} seconds.")
        if go:
            row = dbm.verify_admin(u, p)
            if row:
                ss.update(admin_user=row["username"], admin_seen=time.time(), admin_must_change=bool(row["must_change"]), fails=0)
                st.rerun()
            ss["fails"] = ss.get("fails", 0) + 1
            if ss["fails"] >= 5:
                ss.update(lock_until=time.time() + 60, fails=0)
            st.error("Incorrect username or password.")
    st.stop()

admin = ss["admin_user"]
top, out = st.columns([5, 1])
top.markdown(f"Signed in as **{admin}**")
if out.button("Sign out"):
    logout()
    st.rerun()

if ss.get("admin_must_change"):
    ui.notice("🔑 <b>You are using the default password.</b> Set a new one now to continue.", "warn")
    with st.form("chpw"):
        n1 = st.text_input("New password (min 10 characters)", type="password")
        n2 = st.text_input("Confirm new password", type="password")
        if st.form_submit_button("Update password", type="primary"):
            if len(n1) < 10 or n1 != n2 or n1 == "Admin@123":
                st.error("Password must be at least 10 characters, different from the default, and match the confirmation.")
            else:
                dbm.change_password(admin, n1)
                dbm.log_action(admin, "password_changed")
                ss["admin_must_change"] = False
                st.rerun()
    st.stop()

s = dbm.stats()
mrows = dbm.match_rows(statuses=("possible", "verification_requested", "verified"))
cols = st.columns(4)
for col, (i, n, l) in zip(cols, [("🔎", s["lost"], "Lost reports"), ("📦", s["found"], "Found reports"),
                                 ("⏳", s["pending"], "Awaiting approval"), ("✨", len(mrows), "Possible matches")]):
    col.markdown(ui.stat_card(i, n, l), unsafe_allow_html=True)

t_lost, t_found, t_match, t_log, t_set = st.tabs(["Lost reports", "Found reports", "Matches & verification", "Audit log", "Settings"])


def item_admin(kind, tab):
    with tab:
        flt = st.selectbox("Show", ["All", *ui.STATUS_LABEL.values()], key=f"flt_{kind}")
        inv = {v: k for k, v in ui.STATUS_LABEL.items()}
        items = dbm.list_items(kind, statuses=(inv[flt],) if flt != "All" else None)
        if not items:
            ui.empty_state("No reports", "Nothing to review here.")
        for it in items:
            with st.expander(f"{ui.ref(kind, it['id'])} · {it['item_name']} · {ui.STATUS_LABEL[it['status']]}"):
                a, b = st.columns([1, 2])
                a.markdown(f"<div class='card thumb' style='height:170px;overflow:hidden'>{ui.thumb_html(it)}</div>", unsafe_allow_html=True)
                b.markdown(f"**Reporter:** {it['reporter_name']}  \n**Contact:** {it['reporter_contact'] or '—'}  \n"
                           f"**Category:** {it['category']} (AI: {it['ai_category'] or 'not used'}"
                           f"{f' {it['ai_confidence']:.0%}' if it['ai_confidence'] else ''})  \n**Colour:** {it['colour']}  \n"
                           f"**Place / date:** {it['location']} · {it['event_date']}  \n**Description:** {it['description']}")
                c1, c2, c3, c4 = st.columns(4)
                if c1.button("Approve", key=f"ap{kind}{it['id']}", disabled=it["status"] == "approved"):
                    dbm.set_item_status(kind, it["id"], "approved"); dbm.log_action(admin, "approve_report", item_type=kind, item_id=it["id"])
                    matching.refresh_matches(kind, it["id"]); st.rerun()
                if c2.button("Reject", key=f"rj{kind}{it['id']}", disabled=it["status"] == "rejected"):
                    dbm.set_item_status(kind, it["id"], "rejected"); dbm.log_action(admin, "reject_report", item_type=kind, item_id=it["id"]); st.rerun()
                new = c3.selectbox("Status", list(ui.STATUS_LABEL), index=list(ui.STATUS_LABEL).index(it["status"]),
                                   format_func=ui.STATUS_LABEL.get, key=f"st{kind}{it['id']}", label_visibility="collapsed")
                if c4.button("Update status", key=f"up{kind}{it['id']}", disabled=new == it["status"]):
                    dbm.set_item_status(kind, it["id"], new); dbm.log_action(admin, f"status_{new}", item_type=kind, item_id=it["id"]); st.rerun()
                if it["status"] != "returned" and st.button("Mark as returned", key=f"rt{kind}{it['id']}"):
                    dbm.set_item_status(kind, it["id"], "returned"); dbm.log_action(admin, "mark_returned", item_type=kind, item_id=it["id"]); st.rerun()


item_admin("lost", t_lost)
item_admin("found", t_found)

with t_match:
    if st.button("Re-run matching"):
        with ui.loading("Comparing reports…"):
            matching.refresh_matches()
        st.rerun()
    order = {"verification_requested": 0, "possible": 1, "verified": 2, "returned": 3, "rejected": 4}
    rows = sorted(dbm.match_rows(include_hidden=False), key=lambda r: (order[r["match"]["status"]], -r["match"]["score"]))
    if not rows:
        ui.empty_state("No matches", "Matches appear when lost and found reports look alike.")
    for r in rows:
        m, l, f = r["match"], r["lost"], r["found"]
        st.markdown(ui.match_card(r), unsafe_allow_html=True)
        st.caption(f"Lost by **{l['reporter_name']}** ({l['reporter_contact'] or 'no contact'}) · "
                   f"found by **{f['reporter_name']}** ({f['reporter_contact'] or 'no contact'})"
                   + (f" · verification requested by {m['requested_by']}" if m["requested_by"] else ""))
        if m["status"] in ("possible", "verification_requested"):
            with st.expander("Verify ownership", expanded=m["status"] == "verification_requested"):
                c1 = st.checkbox("Claimant showed valid photo ID that matches the lost report", key=f"id{m['id']}")
                c2 = st.checkbox("Claimant described a detail not visible in the photo (contents, marks, serial…)", key=f"dt{m['id']}")
                notes = st.text_area("Verification notes", key=f"nt{m['id']}", max_chars=400)
                a, b = st.columns(2)
                if a.button("Verify ownership", key=f"vf{m['id']}", type="primary", disabled=not (c1 and c2)):
                    dbm.set_match_status(m["id"], "verified")
                    dbm.set_item_status("lost", l["id"], "matched"); dbm.set_item_status("found", f["id"], "matched")
                    dbm.log_action(admin, "verify_ownership", notes, match_id=m["id"]); st.rerun()
                if b.button("Reject this match", key=f"rm{m['id']}"):
                    dbm.set_match_status(m["id"], "rejected"); dbm.log_action(admin, "reject_match", notes, match_id=m["id"]); st.rerun()
        elif m["status"] == "verified":
            if st.button("Mark item as returned", key=f"rd{m['id']}", type="primary"):
                dbm.set_match_status(m["id"], "returned")
                dbm.set_item_status("lost", l["id"], "returned"); dbm.set_item_status("found", f["id"], "returned")
                dbm.log_action(admin, "mark_returned", match_id=m["id"]); st.rerun()
        st.write("")

with t_log:
    log = dbm.audit_log()
    if log:
        st.dataframe(pd.DataFrame(log).drop(columns=["id"]), width="stretch", hide_index=True)
    else:
        ui.empty_state("No actions yet", "Every approval, verification and return is recorded here.")

with t_set:
    st.markdown("##### Change password")
    with st.form("pw2"):
        n1 = st.text_input("New password (min 10 characters)", type="password")
        n2 = st.text_input("Confirm", type="password")
        if st.form_submit_button("Update password"):
            if len(n1) < 10 or n1 != n2:
                st.error("Use at least 10 characters and make both entries match.")
            else:
                dbm.change_password(admin, n1); dbm.log_action(admin, "password_changed"); st.success("Password updated.")
    st.markdown("##### Demo data")
    st.caption("Adds illustrative sample reports (drawn placeholders, not real photos) so you can try matching.")
    d1, d2 = st.columns(2)
    if d1.button("Load demo data"):
        import seed_demo
        st.success(f"Loaded {seed_demo.seed()} demo reports."); st.rerun()
    if d2.button("Remove demo data"):
        import seed_demo
        seed_demo.clear(); st.success("Demo data removed."); st.rerun()
