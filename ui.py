"""Shared UI helpers: theme CSS, cards, badges, image handling."""
from __future__ import annotations

import base64
import html
import io
from contextlib import contextmanager
from pathlib import Path

import streamlit as st
from PIL import Image, ImageOps

import database as dbm

MAX_UPLOAD_MB = 5
EMOJI = {"Bottle": "🍶", "Pen": "🖊️", "Bag": "🎒", "Electronics": "🎧", "Other": "📦"}
STATUS_LABEL = {"pending": "Awaiting review", "approved": "Active", "matched": "Match verified",
                "returned": "Returned", "rejected": "Rejected"}
STATUS_CLASS = {"pending": "warn", "approved": "ok", "matched": "info", "returned": "done", "rejected": "bad"}

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root{--ink:#1b1a4a;--muted:#5d5f8a;--blue:#2563eb;--indigo:#4f46e5;--violet:#7c3aed;--line:rgba(99,102,241,.18)}
html,body,.stApp,button,input,textarea,select{font-family:'Plus Jakarta Sans',system-ui,sans-serif!important}
.stApp{color:var(--ink);background:radial-gradient(900px 520px at 6% -8%,rgba(124,58,237,.22),transparent 60%),
radial-gradient(820px 520px at 100% 2%,rgba(37,99,235,.22),transparent 60%),linear-gradient(180deg,#f7f6ff,#e9f0ff) fixed}
header[data-testid="stHeader"]{background:transparent}#MainMenu,footer{visibility:hidden}
.block-container{max-width:1180px;padding-top:2.2rem}
h1,h2,h3,h4{color:var(--ink);letter-spacing:-.02em}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#1e1b5e 0%,#2d1f78 55%,#1d3a8a 100%)}
[data-testid="stSidebar"] *{color:#e0e7ff}
[data-testid="stSidebarNav"] a,[data-testid="stSidebarNavLink"]{border-radius:12px;margin:2px 0;transition:background .2s,transform .2s}
[data-testid="stSidebarNav"] a:hover,[data-testid="stSidebarNavLink"]:hover{background:rgba(255,255,255,.12);transform:translateX(3px)}
[data-testid="stSidebarNavLink"][aria-current="page"]{background:linear-gradient(90deg,rgba(96,165,250,.35),rgba(167,139,250,.35));font-weight:700}
.glass,.card{background:rgba(255,255,255,.66);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
border:1px solid rgba(255,255,255,.8);border-radius:22px;box-shadow:0 10px 34px rgba(79,70,229,.10)}
.hero{display:grid;grid-template-columns:1.25fr .75fr;gap:1rem;align-items:center;padding:2.4rem 2.4rem;margin-bottom:1rem;
background:linear-gradient(135deg,rgba(79,70,229,.92),rgba(37,99,235,.88) 55%,rgba(124,58,237,.9));border-radius:28px;color:#fff;
box-shadow:0 24px 60px rgba(79,70,229,.35);overflow:hidden;position:relative}
.hero h1{color:#fff;font-size:clamp(2rem,4.2vw,3.2rem);line-height:1.08;margin:.2rem 0 .8rem;font-weight:800}
.hero p{color:#e0e7ff;font-size:1.05rem;max-width:34rem;line-height:1.55;margin:0}
.hero svg{width:100%;max-width:300px;justify-self:center;animation:float 6s ease-in-out infinite}
@keyframes float{50%{transform:translateY(-10px)}}
.stat{padding:1.1rem 1.2rem}.stat .num{font-size:2.1rem;font-weight:800;line-height:1.1}
.stat .lbl{color:var(--muted);font-weight:600;font-size:.9rem}.stat .ico{font-size:1.4rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:1rem;margin:.5rem 0 1.2rem}
.item{overflow:hidden;transition:transform .25s,box-shadow .25s}.item:hover{transform:translateY(-4px);box-shadow:0 18px 40px rgba(79,70,229,.18)}
.thumb{position:relative;height:160px;background:linear-gradient(135deg,#e0e7ff,#ede9fe);display:flex;align-items:center;justify-content:center;font-size:3.4rem}
.thumb img{width:100%;height:100%;object-fit:cover}
.pill{position:absolute;top:10px;left:10px;color:#fff;font-weight:700;font-size:.75rem;padding:.25rem .7rem;border-radius:99px}
.pill.lost{background:#e11d48}.pill.found{background:#059669}
.item .body{padding:.9rem 1rem 1rem}.item h4{margin:0;font-size:1.02rem}
.item .row{display:flex;justify-content:space-between;gap:.5rem;align-items:flex-start}
.meta{margin:.25rem 0 0;color:var(--muted);font-size:.85rem}.desc{margin:.5rem 0;font-size:.88rem;line-height:1.45}
.by{margin:0;color:#8587ad;font-size:.78rem}
.badge{font-size:.72rem;font-weight:700;padding:.2rem .6rem;border-radius:99px;white-space:nowrap}
.badge.ok{background:#dcfce7;color:#166534}.badge.warn{background:#fef3c7;color:#92400e}
.badge.info{background:#dbeafe;color:#1e40af}.badge.done{background:#ede9fe;color:#5b21b6}.badge.bad{background:#fee2e2;color:#991b1b}
.section-title{margin:1.6rem 0 .2rem;font-size:1.35rem;font-weight:800}.section-sub{color:var(--muted);margin:0 0 .8rem}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:1rem}
.step{padding:1.2rem}.step b.n{display:inline-flex;width:34px;height:34px;border-radius:50%;align-items:center;justify-content:center;
background:linear-gradient(135deg,#2563eb,#7c3aed);color:#fff;margin-bottom:.5rem}.step p{color:var(--muted);margin:.2rem 0 0;font-size:.9rem}
.notice{padding:1rem 1.2rem;border-radius:16px;border:1px solid var(--line);background:rgba(238,242,255,.8);font-size:.92rem;line-height:1.5}
.notice.warn{background:rgba(254,243,199,.85);border-color:#fcd34d}.notice.good{background:rgba(220,252,231,.85);border-color:#86efac}
.empty{text-align:center;padding:2.2rem 1rem;color:var(--muted)}.empty svg{width:140px;opacity:.95}
.empty h4{margin:.6rem 0 .2rem}
.loader{display:flex;align-items:center;gap:.8rem;padding:.9rem 1.2rem;border-radius:16px;background:rgba(255,255,255,.75);
border:1px solid var(--line);font-weight:600;color:var(--indigo);overflow:hidden;position:relative}
.loader:after{content:"";position:absolute;left:0;bottom:0;height:3px;width:40%;background:linear-gradient(90deg,#2563eb,#7c3aed);animation:slide 1.2s infinite}
@keyframes slide{from{transform:translateX(-100%)}to{transform:translateX(260%)}}
.dots i{display:inline-block;width:8px;height:8px;margin-right:4px;border-radius:50%;background:var(--indigo);animation:pulse 1s infinite}
.dots i:nth-child(2){animation-delay:.15s}.dots i:nth-child(3){animation-delay:.3s}@keyframes pulse{50%{transform:scale(1.6);opacity:.4}}
.mcard{padding:1.1rem;margin-bottom:1rem}.mhead{display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;margin-bottom:.8rem}
.mpair{display:grid;grid-template-columns:1fr auto 1fr;gap:.8rem;align-items:stretch}
.mside{border-radius:16px;background:rgba(255,255,255,.7);border:1px solid var(--line);overflow:hidden}
.mside .thumb{height:140px}.mside .info{padding:.7rem .9rem;font-size:.86rem}.mside .info b{font-size:.95rem}
.link{display:flex;align-items:center;font-size:1.5rem;color:var(--indigo)}
.ring{--p:0;width:68px;height:68px;border-radius:50%;display:grid;place-items:center;font-weight:800;
background:conic-gradient(var(--indigo) calc(var(--p)*1%),#e0e7ff 0)}
.ring span{background:#fff;width:54px;height:54px;border-radius:50%;display:grid;place-items:center;font-size:.95rem}
.bars{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.4rem .9rem;margin-top:.8rem;font-size:.78rem;color:var(--muted)}
.bar{height:6px;border-radius:9px;background:#e0e7ff;margin-top:3px}.bar i{display:block;height:100%;border-radius:9px;background:linear-gradient(90deg,#2563eb,#7c3aed)}
.stButton>button,.stFormSubmitButton>button{border-radius:14px;font-weight:700;border:1px solid var(--line);padding:.55rem 1.2rem;transition:transform .15s,box-shadow .2s}
.stButton>button:hover,.stFormSubmitButton>button:hover{transform:translateY(-2px);box-shadow:0 8px 20px rgba(79,70,229,.25)}
.stButton>button[kind="primary"],.stFormSubmitButton>button[kind="primary"]{background:linear-gradient(135deg,#2563eb,#7c3aed);border:none;color:#fff}
[data-testid="stForm"]{background:rgba(255,255,255,.62);backdrop-filter:blur(12px);border-radius:22px;border:1px solid rgba(255,255,255,.85);padding:1.4rem}
.stTextInput input,.stTextArea textarea,.stDateInput input,[data-baseweb="select"]>div{border-radius:12px!important}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid #818cf8!important;outline-offset:2px}
@media(max-width:760px){.hero{grid-template-columns:1fr;padding:1.6rem}.hero svg{display:none}.mpair{grid-template-columns:1fr}.link{justify-content:center;transform:rotate(90deg)}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>"""

HERO_SVG = ("<svg viewBox='0 0 300 260' xmlns='http://www.w3.org/2000/svg' aria-hidden='true'>"
            "<circle cx='150' cy='130' r='112' fill='rgba(255,255,255,.12)'/>"
            "<rect x='88' y='96' width='96' height='104' rx='22' fill='#fff' opacity='.95'/>"
            "<path d='M112 96v-14a24 24 0 0 1 48 0v14' fill='none' stroke='#c7d2fe' stroke-width='9' stroke-linecap='round'/>"
            "<rect x='106' y='140' width='60' height='36' rx='10' fill='#a5b4fc'/>"
            "<circle cx='200' cy='120' r='38' fill='rgba(255,255,255,.22)' stroke='#fff' stroke-width='9'/>"
            "<path d='M228 148l32 34' stroke='#fff' stroke-width='11' stroke-linecap='round'/>"
            "<circle cx='60' cy='60' r='6' fill='#fff' opacity='.7'/><circle cx='248' cy='52' r='9' fill='#c4b5fd'/></svg>")

EMPTY_SVG = ("<svg viewBox='0 0 160 120' xmlns='http://www.w3.org/2000/svg' aria-hidden='true'>"
             "<ellipse cx='80' cy='104' rx='56' ry='8' fill='#c7d2fe' opacity='.5'/>"
             "<path d='M34 52l46-24 46 24v40l-46 20-46-20z' fill='#e0e7ff' stroke='#818cf8' stroke-width='3' stroke-linejoin='round'/>"
             "<path d='M34 52l46 22 46-22M80 74v38' fill='none' stroke='#818cf8' stroke-width='3'/>"
             "<circle cx='118' cy='34' r='12' fill='none' stroke='#7c3aed' stroke-width='4'/><path d='M127 43l10 10' stroke='#7c3aed' stroke-width='4' stroke-linecap='round'/></svg>")


def esc(value) -> str:
    """Escape user text for embedding in HTML passed to st.markdown (also neutralises $ and newlines)."""
    return html.escape(str(value if value is not None else "")).replace("$", "&#36;").replace("\n", " ").replace("\r", " ")


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def mask_name(name: str) -> str:
    parts = (name or "Student").split()
    return parts[0] + (f" {parts[-1][0]}." if len(parts) > 1 else "")


def ref(kind: str, item_id: int) -> str:
    return f"{'LST' if kind == 'lost' else 'FND'}-{item_id:04d}"


def page_header(title: str, subtitle: str) -> None:
    st.markdown(f"<h2 style='margin-bottom:.1rem;font-weight:800'>{esc(title)}</h2>"
                f"<p class='section-sub'>{esc(subtitle)}</p>", unsafe_allow_html=True)


def notice(text: str, kind: str = "") -> None:
    st.markdown(f"<div class='notice {kind}'>{text}</div>", unsafe_allow_html=True)


def empty_state(title: str, text: str) -> None:
    st.markdown(f"<div class='card empty'>{EMPTY_SVG}<h4>{esc(title)}</h4><p>{esc(text)}</p></div>", unsafe_allow_html=True)


@contextmanager
def loading(text: str):
    ph = st.empty()
    ph.markdown(f"<div class='loader'><span class='dots'><i></i><i></i><i></i></span>{esc(text)}</div>", unsafe_allow_html=True)
    try:
        yield
    finally:
        ph.empty()


# ------------------------------------------------------------------- images
def load_upload(file) -> Image.Image:
    if file.size > MAX_UPLOAD_MB * 1024 * 1024:
        raise ValueError(f"Photo is larger than {MAX_UPLOAD_MB} MB. Choose a smaller image.")
    try:
        img = Image.open(io.BytesIO(file.getvalue()))
        img.load()
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as exc:
        raise ValueError("This file could not be read as an image. Upload a JPG, PNG or WebP photo.") from exc
    img.thumbnail((1280, 1280))
    return img


def pil_uri(img: Image.Image, size: int = 640) -> str:
    img = img.copy()
    img.thumbnail((size, size))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


@st.cache_data(show_spinner=False)
def _thumb(path: str, mtime: float) -> str:
    return pil_uri(Image.open(path), 520)


def thumb_html(item: dict) -> str:
    p = dbm.BASE_DIR / item["image_path"] if item.get("image_path") else None
    if p and p.exists():
        return f"<img src='{_thumb(str(p), p.stat().st_mtime)}' alt='Photo of {esc(item['item_name'])}'>"
    return f"<span aria-hidden='true'>{EMOJI.get(item['category'], '📦')}</span>"


# -------------------------------------------------------------------- cards
def badge(status: str) -> str:
    return f"<span class='badge {STATUS_CLASS.get(status, 'info')}'>{STATUS_LABEL.get(status, status)}</span>"


def item_card(item: dict, kind: str, extra: str = "") -> str:
    verb = "Lost" if kind == "lost" else "Found"
    desc = item["description"][:110] + ("…" if len(item["description"]) > 110 else "")
    return ("<div class='card item'>"
            f"<div class='thumb'>{thumb_html(item)}<span class='pill {kind}'>{verb}</span></div><div class='body'>"
            f"<div class='row'><h4>{esc(item['item_name'])}</h4>{badge(item['status'])}</div>"
            f"<p class='meta'>{esc(item['category'])} · {esc(item['colour'])}</p>"
            f"<p class='meta'>📍 {esc(item['location'])} · {esc(item['event_date'])}</p>"
            f"<p class='desc'>{esc(desc)}</p>"
            f"<p class='by'>{ref(kind, item['id'])} · by {esc(mask_name(item['reporter_name']))}</p>{extra}</div></div>")


def card_grid(cards: list[str]) -> None:
    st.markdown("<div class='grid'>" + "".join(cards) + "</div>", unsafe_allow_html=True)


def stat_card(icon: str, number, label: str) -> str:
    return f"<div class='card stat'><div class='ico'>{icon}</div><div class='num'>{number}</div><div class='lbl'>{esc(label)}</div></div>"


def match_card(row: dict) -> str:
    m, l, f = row["match"], row["lost"], row["found"]
    import matching
    names = {"category": "Category", "name": "Item name", "colour": "Colour", "description": "Description",
             "location": "Location", "date": "Date", "image": "Photo similarity"}
    bars = "".join(f"<div>{names[k]} · {round(v * 100)}%<div class='bar'><i style='width:{round(v * 100)}%'></i></div></div>"
                   for k, v in m["breakdown"].items() if k in names)
    meth = m["breakdown"].get("image_method")
    note = {"embedding": "Photo similarity uses the trained model.", "colour-histogram":
            "Photo similarity is a simple colour comparison (no trained model installed)."}.get(meth, "")

    def side(it, kind):
        return (f"<div class='mside'><div class='thumb'>{thumb_html(it)}<span class='pill {kind}'>{kind.title()}</span></div>"
                f"<div class='info'><b>{esc(it['item_name'])}</b><br>{esc(it['category'])} · {esc(it['colour'])}<br>"
                f"📍 {esc(it['location'])}<br>🗓 {esc(it['event_date'])}<br><span style='color:#8587ad'>{ref(kind, it['id'])}</span></div></div>")

    return ("<div class='card mcard'><div class='mhead'><div style='display:flex;gap:.9rem;align-items:center'>"
            f"<div class='ring' style='--p:{m['score']}'><span>{round(m['score'])}%</span></div>"
            f"<div><b>{matching.label(m['score'])}</b><br><span class='badge {STATUS_CLASS.get(MATCH_STATUS_BADGE.get(m['status'], 'pending'))}'>{MATCH_STATUS_TEXT.get(m['status'], '')}</span></div></div></div>"
            f"<div class='mpair'>{side(l, 'lost')}<div class='link'>⇄</div>{side(f, 'found')}</div>"
            f"<div class='bars'>{bars}</div><p class='by' style='margin-top:.6rem'>{note}</p></div>")


MATCH_STATUS_BADGE = {"possible": "pending", "verification_requested": "approved", "verified": "matched", "returned": "returned", "rejected": "rejected"}
MATCH_STATUS_TEXT = {"possible": "Not verified yet", "verification_requested": "Waiting for control room", "verified": "Ownership verified",
                     "returned": "Item returned", "rejected": "Rejected by staff"}
