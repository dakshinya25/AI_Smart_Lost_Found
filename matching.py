"""Smart matching engine: explainable, weighted similarity between lost and found reports.

A high score only means "worth checking". It is never proof of ownership; the control room verifies.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from difflib import SequenceMatcher

import ai_model
import database as dbm

MIN_SCORE = 40.0
WEIGHTS = {"category": .30, "name": .25, "colour": .15, "description": .12, "location": .10, "date": .08}
IMAGE_WEIGHT = .12  # only used when both reports have photos

STOP = set("a an the of and or with in on at to is it its my this that was very has have for from near".split())
SYN = {"earbuds": "earphones", "airpods": "earphones", "airpod": "earphones", "headphones": "earphones",
       "earphone": "earphones", "headset": "earphones", "flask": "bottle", "tumbler": "bottle",
       "backpack": "bag", "rucksack": "bag", "handbag": "bag", "pouch": "bag", "adapter": "charger",
       "charging": "charger", "cable": "charger", "ballpen": "pen", "pens": "pen", "bottles": "bottle",
       "bags": "bag", "phone": "mobile", "smartphone": "mobile", "cellphone": "mobile"}
COLOUR = {"gray": "grey", "silver": "grey", "navy": "blue", "violet": "purple", "maroon": "red", "beige": "brown",
          "tan": "brown", "cream": "white", "golden": "yellow", "gold": "yellow", "teal": "green"}


def tokens(text: str) -> set[str]:
    out = set()
    for t in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if t in STOP or len(t) < 2:
            continue
        out.add(SYN.get(t, t))
    return out


def _overlap(a: set, b: set) -> tuple[float, float]:
    if not a or not b:
        return 0.0, 0.0
    inter = len(a & b)
    return inter / len(a | b), inter / min(len(a), len(b))


def name_score(a: str, b: str) -> float:
    jac, contain = _overlap(tokens(a), tokens(b))
    seq = SequenceMatcher(None, (a or "").lower().strip(), (b or "").lower().strip()).ratio()
    return max(jac, 0.85 * contain, seq)


def description_score(a: str, b: str) -> float:
    jac, contain = _overlap(tokens(a), tokens(b))
    return max(jac, 0.7 * contain)


def colour_score(a: str, b: str) -> float:
    ca = {COLOUR.get(t, t) for t in tokens(a) - {"dark", "light"}}
    cb = {COLOUR.get(t, t) for t in tokens(b) - {"dark", "light"}}
    if not ca or not cb:
        return 0.5  # unknown: neutral
    return 1.0 if ca == cb else 0.8 if ca & cb else 0.0


def location_score(a: str, b: str) -> float:
    if (a or "").strip().lower() == (b or "").strip().lower():
        return 1.0
    jac, contain = _overlap(tokens(a), tokens(b))
    return max(0.8 * contain, jac, SequenceMatcher(None, a.lower(), b.lower()).ratio() * 0.8)


def date_score(lost_date: str, found_date: str) -> float:
    try:
        d = (datetime.fromisoformat(found_date).date() - datetime.fromisoformat(lost_date).date()).days
    except ValueError:
        return 0.5
    if d < -1:
        return 0.0  # found before it was lost: very unlikely
    if d < 0:
        return 0.5
    return 1.0 if d <= 1 else max(0.0, 1 - (d - 1) / 29)


def score_pair(lost: dict, found: dict, use_image: bool = True) -> dict:
    parts = {
        "category": 1.0 if lost["category"] == found["category"] else 0.0,
        "name": name_score(lost["item_name"], found["item_name"]),
        "colour": colour_score(lost["colour"], found["colour"]),
        "description": description_score(lost["description"], found["description"]),
        "location": location_score(lost["location"], found["location"]),
        "date": date_score(lost["event_date"], found["event_date"]),
    }
    img, method = (ai_model.image_similarity(lost.get("image_path"), found.get("image_path"))
                   if use_image else (None, None))
    w = dict(WEIGHTS)
    if img is not None:
        w = {k: v * (1 - IMAGE_WEIGHT) for k, v in w.items()}
        parts["image"], w["image"] = img, IMAGE_WEIGHT
    score = 100 * sum(parts[k] * w[k] for k in parts)
    if parts["category"] == 0 and "Other" not in (lost["category"], found["category"]):
        score = min(score, 35.0)  # different categories rarely describe the same object
    breakdown = {k: round(v, 3) for k, v in parts.items()}
    breakdown["image_method"] = method
    return {"score": round(score, 1), "breakdown": breakdown}


def label(score: float) -> str:
    return "Strong possible match" if score >= 75 else "Possible match" if score >= 55 else "Weak possible match"


def refresh_matches(kind: str | None = None, item_id: int | None = None) -> int:
    """Re-score active reports (optionally only pairs involving one item). Returns number of matches kept."""
    lost = dbm.list_items("lost", statuses=dbm.ACTIVE)
    found = dbm.list_items("found", statuses=dbm.ACTIVE)
    kept = 0
    for l in lost:
        for f in found:
            if (kind == "lost" and l["id"] != item_id) or (kind == "found" and f["id"] != item_id):
                continue
            r = score_pair(l, f)
            if r["score"] >= MIN_SCORE:
                dbm.upsert_match(l["id"], f["id"], r["score"], r["breakdown"])
                kept += 1
            else:
                dbm.drop_weak_match(l["id"], f["id"])
    return kept
