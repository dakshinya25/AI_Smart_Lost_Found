"""SQLite persistence layer for AI Smart Lost & Found."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import json
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("LOSTFOUND_DB", BASE_DIR / "lost_found.db"))
UPLOAD_DIR = BASE_DIR / "uploads"

CATEGORIES = ["Bottle", "Pen", "Bag", "Electronics", "Other"]
TABLES = {"lost": "lost_items", "found": "found_items"}  # whitelist for SQL identifiers
ACTIVE = ("pending", "approved")                          # eligible for matching
VISIBLE = ("pending", "approved", "matched", "returned")  # shown publicly (never "rejected")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, contact TEXT DEFAULT '',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS admins(
  id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL, salt TEXT NOT NULL, must_change INTEGER DEFAULT 1,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lost_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
  item_name TEXT NOT NULL, category TEXT NOT NULL, ai_category TEXT, ai_confidence REAL,
  location TEXT NOT NULL, event_date TEXT NOT NULL, colour TEXT NOT NULL, description TEXT NOT NULL,
  image_path TEXT, status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS found_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
  item_name TEXT NOT NULL, category TEXT NOT NULL, ai_category TEXT, ai_confidence REAL,
  location TEXT NOT NULL, event_date TEXT NOT NULL, colour TEXT NOT NULL, description TEXT NOT NULL,
  image_path TEXT, status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS matches(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lost_id INTEGER NOT NULL REFERENCES lost_items(id) ON DELETE CASCADE,
  found_id INTEGER NOT NULL REFERENCES found_items(id) ON DELETE CASCADE,
  score REAL NOT NULL, breakdown TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'possible',
  requested_by TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  UNIQUE(lost_id, found_id));
CREATE TABLE IF NOT EXISTS admin_verification(
  id INTEGER PRIMARY KEY AUTOINCREMENT, match_id INTEGER, item_type TEXT, item_id INTEGER,
  admin_username TEXT NOT NULL, action TEXT NOT NULL, notes TEXT DEFAULT '', created_at TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ----------------------------------------------------------------- passwords
def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()


def init_db() -> None:
    UPLOAD_DIR.mkdir(exist_ok=True)
    with db() as c:
        c.executescript(SCHEMA)
        if not c.execute("SELECT 1 FROM admins").fetchone():
            # Set ADMIN_PASSWORD before the first run to skip the forced password change.
            env_pw = os.environ.get("ADMIN_PASSWORD")
            pw = env_pw or "Admin@123"
            salt = secrets.token_hex(16)
            c.execute("INSERT INTO admins(username,password_hash,salt,must_change,created_at) VALUES(?,?,?,?,?)",
                      ("admin", _hash(pw, salt), salt, 0 if env_pw else 1, now()))


def verify_admin(username: str, password: str):
    with db() as c:
        row = c.execute("SELECT * FROM admins WHERE username=?", (username.strip(),)).fetchone()
    if not row:
        _hash(password, "00" * 16)  # keep timing similar
        return None
    return row if hmac.compare_digest(_hash(password, row["salt"]), row["password_hash"]) else None


def change_password(username: str, new_password: str) -> None:
    salt = secrets.token_hex(16)
    with db() as c:
        c.execute("UPDATE admins SET password_hash=?, salt=?, must_change=0 WHERE username=?",
                  (_hash(new_password, salt), salt, username))


# --------------------------------------------------------------------- items
def save_image(pil_image) -> str:
    """Store a re-encoded (EXIF-free) JPEG and return its project-relative path."""
    UPLOAD_DIR.mkdir(exist_ok=True)
    name = f"{uuid.uuid4().hex}.jpg"
    pil_image.convert("RGB").save(UPLOAD_DIR / name, "JPEG", quality=88)
    return f"uploads/{name}"


def create_user(name: str, contact: str = "") -> int:
    with db() as c:
        return c.execute("INSERT INTO users(name,contact,created_at) VALUES(?,?,?)",
                         (name.strip(), contact.strip(), now())).lastrowid


def add_item(kind: str, user_id: int, d: dict) -> int:
    t = TABLES[kind]
    with db() as c:
        return c.execute(
            f"INSERT INTO {t}(user_id,item_name,category,ai_category,ai_confidence,location,event_date,"
            "colour,description,image_path,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (user_id, d["item_name"].strip(), d["category"], d.get("ai_category"), d.get("ai_confidence"),
             d["location"].strip(), str(d["event_date"]), d["colour"].strip(), d["description"].strip(),
             d.get("image_path"), d.get("status", "pending"), now())).lastrowid


def list_items(kind: str, statuses=None, q: str = "", category: str = "", location: str = "", limit=None):
    t = TABLES[kind]
    sql = (f"SELECT i.*, u.name AS reporter_name, u.contact AS reporter_contact FROM {t} i "
           "JOIN users u ON u.id=i.user_id WHERE 1=1")
    args: list = []
    if statuses:
        sql += f" AND i.status IN ({','.join('?' * len(statuses))})"
        args += list(statuses)
    if q.strip():
        sql += " AND (i.item_name LIKE ? OR i.description LIKE ?)"
        args += [f"%{q.strip()}%"] * 2
    if category:
        sql += " AND i.category=?"
        args.append(category)
    if location:
        sql += " AND i.location=?"
        args.append(location)
    sql += " ORDER BY i.created_at DESC, i.id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    with db() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def get_item(kind: str, item_id: int):
    rows = [r for r in list_items(kind) if r["id"] == item_id]
    return rows[0] if rows else None


def set_item_status(kind: str, item_id: int, status: str) -> None:
    with db() as c:
        c.execute(f"UPDATE {TABLES[kind]} SET status=? WHERE id=?", (status, item_id))


def locations() -> list[str]:
    with db() as c:
        rows = c.execute("SELECT location FROM lost_items UNION SELECT location FROM found_items "
                         "ORDER BY 1 COLLATE NOCASE").fetchall()
    return [r[0] for r in rows]


# ------------------------------------------------------------------- matches
def upsert_match(lost_id: int, found_id: int, score: float, breakdown: dict) -> None:
    with db() as c:
        c.execute(
            "INSERT INTO matches(lost_id,found_id,score,breakdown,created_at,updated_at) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(lost_id,found_id) DO UPDATE SET score=excluded.score, breakdown=excluded.breakdown, "
            "updated_at=excluded.updated_at", (lost_id, found_id, score, json.dumps(breakdown), now(), now()))


def drop_weak_match(lost_id: int, found_id: int) -> None:
    with db() as c:
        c.execute("DELETE FROM matches WHERE lost_id=? AND found_id=? AND status='possible'", (lost_id, found_id))


def set_match_status(match_id: int, status: str, requested_by: str | None = None) -> None:
    with db() as c:
        c.execute("UPDATE matches SET status=?, requested_by=COALESCE(?,requested_by), updated_at=? WHERE id=?",
                  (status, requested_by, now(), match_id))


def match_rows(statuses=None, min_score: float = 0, include_hidden: bool = False):
    """Matches joined with both items. Hides matches whose reports were rejected or already returned."""
    with db() as c:
        ms = [dict(r) for r in c.execute("SELECT * FROM matches WHERE score>=? ORDER BY score DESC", (min_score,))]
    lost = {i["id"]: i for i in list_items("lost")}
    found = {i["id"]: i for i in list_items("found")}
    out = []
    for m in ms:
        l, f = lost.get(m["lost_id"]), found.get(m["found_id"])
        if not l or not f or (statuses and m["status"] not in statuses):
            continue
        if not include_hidden:
            if "rejected" in (l["status"], f["status"]) or m["status"] == "rejected":
                continue
            if "returned" in (l["status"], f["status"]) and m["status"] != "returned":
                continue
        m["breakdown"] = json.loads(m["breakdown"])
        out.append({"match": m, "lost": l, "found": f})
    return out


def log_action(admin: str, action: str, notes: str = "", match_id=None, item_type=None, item_id=None) -> None:
    with db() as c:
        c.execute("INSERT INTO admin_verification(match_id,item_type,item_id,admin_username,action,notes,created_at) "
                  "VALUES(?,?,?,?,?,?,?)", (match_id, item_type, item_id, admin, action, notes, now()))


def audit_log():
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM admin_verification ORDER BY id DESC LIMIT 300")]


def stats() -> dict:
    with db() as c:
        one = lambda q: c.execute(q).fetchone()[0]
        return {
            "lost": one("SELECT COUNT(*) FROM lost_items WHERE status!='rejected'"),
            "found": one("SELECT COUNT(*) FROM found_items WHERE status!='rejected'"),
            "returned": one("SELECT COUNT(*) FROM lost_items WHERE status='returned'"),
            "pending": one("SELECT (SELECT COUNT(*) FROM lost_items WHERE status='pending')"
                           "+(SELECT COUNT(*) FROM found_items WHERE status='pending')"),
        }


init_db()
