"""Shared report form for lost and found items (AI category prediction + validation + save)."""
from __future__ import annotations

import hashlib
from datetime import date

import streamlit as st

import ai_model
import database as dbm
import matching
import ui

COPY = {
    "lost": dict(title="Report a lost item", sub="Describe what you lost. We'll compare it with everything the control room has received.",
                 who="Your name", where="Where did you lose it?", when="When did you lose it?", btn="Submit lost report",
                 contact="Email or phone (only the control room can see this)"),
    "found": dict(title="Report a found item", sub="Tell us what you found, then hand it in to the control room so staff can keep it safe.",
                  who="Finder's name", where="Where did you find it?", when="When did you find it?", btn="Submit found report",
                  contact="Email or phone (only the control room can see this)"),
}


def _predict(kind: str, img, key: str):
    cache = st.session_state.setdefault("pred_cache", {})
    if key not in cache:
        with ui.loading("Analysing your photo…"):
            cache[key] = ai_model.predict(img)
    return cache[key]


def render(kind: str) -> None:
    c = COPY[kind]
    ui.page_header(c["title"], c["sub"])
    ss = st.session_state

    if done := ss.pop(f"{kind}_done", None):
        ui.notice(f"<b>✅ Report {done['ref']} saved.</b> It now appears on the dashboard as <i>Awaiting review</i>. "
                  f"Matching found <b>{done['matches']}</b> possible match(es)."
                  + ("<br>Please hand the item to the <b>college control room</b> and quote this reference number."
                     if kind == "found" else
                     "<br>Check the <b>Smart Matches</b> page, or visit the control room and quote this reference number."), "good")
        st.toast("Report submitted", icon="✅")
        st.write("")

    st.markdown("##### Item photograph")
    up = st.file_uploader("Upload a clear photo (JPG, PNG or WebP, up to 5 MB)", type=["jpg", "jpeg", "png", "webp"],
                          key=f"{kind}_photo_{ss.get(f'{kind}_reset', 0)}")
    img, pred, fid = None, None, "none"
    if up is not None:
        try:
            img = ui.load_upload(up)
            fid = hashlib.md5(up.getvalue()).hexdigest()[:12]
        except ValueError as exc:
            st.error(str(exc))
    default_cat, ai_label, ai_conf = 0, None, None
    if img is not None:
        left, right = st.columns([1, 1.3])
        left.markdown(f"<div class='card' style='padding:8px'><img src='{ui.pil_uri(img, 560)}' alt='Preview' "
                      "style='width:100%;border-radius:16px;display:block'></div>", unsafe_allow_html=True)
        with right:
            if not ai_model.model_available():
                ui.notice("🧠 <b>AI recognition is not trained yet.</b> No prediction is shown rather than a made-up one. "
                          "Choose the category below. (Admins: see README → Train the model.)", "warn")
            else:
                try:
                    pred = _predict(kind, img, fid)
                except RuntimeError as exc:
                    st.error(str(exc))
                if pred:
                    ai_label, ai_conf = pred[0]
                    default_cat = dbm.CATEGORIES.index(ai_label) if ai_label in dbm.CATEGORIES else 0
                    low = ai_conf < ai_model.LOW_CONFIDENCE
                    st.markdown(f"**AI prediction: {ui.EMOJI.get(ai_label, '')} {ai_label}**")
                    st.progress(min(1.0, ai_conf), text=f"Confidence {ai_conf:.0%}")
                    ui.notice("Low confidence. Please check the category." if low else
                              "Wrong? Change the category in the form below.", "warn" if low else "")

    with st.form(f"{kind}_form", clear_on_submit=False):
        a, b = st.columns(2)
        name = a.text_input(c["who"], max_chars=80)
        contact = b.text_input(c["contact"], max_chars=80)
        a, b = st.columns(2)
        item = a.text_input("Item name", placeholder="e.g. Blue steel water bottle", max_chars=80)
        cat = b.selectbox("Item category", dbm.CATEGORIES, index=default_cat, key=f"{kind}_cat_{fid}")
        a, b, c3 = st.columns(3)
        loc = a.text_input(c["where"], placeholder="e.g. Library, 2nd floor", max_chars=80)
        when = b.date_input(c["when"], value=date.today(), max_value=date.today())
        colour = c3.text_input("Item colour", placeholder="e.g. Navy blue", max_chars=40)
        desc = st.text_area("Description", placeholder="Brand, stickers, scratches, contents… (don't include private details such as ID numbers)",
                            max_chars=500, height=110)
        ok = st.checkbox("I understand my contact details are visible only to control room staff, and that a possible match "
                         "does not prove ownership.")
        go = st.form_submit_button(c["btn"], type="primary")

    if not go:
        return
    errs = []
    if len(name.strip()) < 2: errs.append("Enter your name.")
    if len(item.strip()) < 2: errs.append("Enter the item name.")
    if len(loc.strip()) < 2: errs.append("Enter the location.")
    if len(colour.strip()) < 2: errs.append("Enter the item colour.")
    if len(desc.strip()) < 10: errs.append("Write a description of at least 10 characters.")
    if when > date.today(): errs.append("The date cannot be in the future.")
    if not ok: errs.append("Please accept the privacy note.")
    if errs:
        st.error("Please fix the following:\n\n" + "\n".join(f"- {e}" for e in errs))
        return
    try:
        with ui.loading("Saving your report and checking for matches…"):
            path = dbm.save_image(img) if img is not None else None
            uid = dbm.create_user(name, contact)
            iid = dbm.add_item(kind, uid, dict(item_name=item, category=cat, ai_category=ai_label, ai_confidence=ai_conf,
                                               location=loc, event_date=when, colour=colour, description=desc, image_path=path))
            matching.refresh_matches(kind, iid)
            n = sum(1 for r in dbm.match_rows() if r["match"][f"{kind}_id"] == iid)
    except Exception as exc:
        st.error(f"Could not save the report: {exc}")
        return
    ss[f"{kind}_done"] = {"ref": ui.ref(kind, iid), "matches": n}
    ss[f"{kind}_reset"] = ss.get(f"{kind}_reset", 0) + 1
    st.rerun()
