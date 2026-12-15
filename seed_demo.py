"""Demo records with drawn placeholder images (clearly illustrative, not real photographs)."""
from datetime import date, timedelta

from PIL import Image, ImageDraw

import database as dbm
import matching

DEMO_CONTACT = "demo-data"
COL = {"blue": (37, 99, 235), "red": (220, 38, 38), "black": (30, 30, 40), "white": (240, 240, 245), "green": (22, 163, 74)}


def _img(kind, colour):
    im = Image.new("RGB", (480, 400), (238, 240, 255)); d = ImageDraw.Draw(im); c = COL[colour]
    if kind == "Bottle":
        d.rounded_rectangle((190, 120, 290, 360), 28, fill=c); d.rectangle((222, 70, 258, 125), fill=c); d.rectangle((214, 52, 266, 72), fill=(60, 60, 80))
    elif kind == "Pen":
        d.polygon([(110, 300), (350, 100), (375, 125), (135, 325)], fill=c); d.polygon([(95, 340), (110, 300), (135, 325)], fill=(40, 40, 50))
    elif kind == "Bag":
        d.rounded_rectangle((120, 120, 360, 350), 40, fill=c); d.arc((170, 60, 310, 180), 180, 360, fill=(60, 60, 80), width=14); d.rounded_rectangle((170, 240, 310, 310), 16, outline=(255, 255, 255), width=5)
    else:
        d.ellipse((140, 150, 230, 240), fill=c); d.ellipse((250, 150, 340, 240), fill=c); d.rounded_rectangle((170, 230, 200, 330), 12, fill=c); d.rounded_rectangle((280, 230, 310, 330), 12, fill=c)
    return im


def clear():
    with dbm.db() as c:
        ids = [r[0] for r in c.execute("SELECT id FROM users WHERE contact=?", (DEMO_CONTACT,))]
        for t in ("lost_items", "found_items"):
            for r in c.execute(f"SELECT image_path FROM {t} WHERE user_id IN ({','.join('?' * len(ids)) or 'NULL'})", ids):
                if r[0]: (dbm.BASE_DIR / r[0]).unlink(missing_ok=True)
            c.execute(f"DELETE FROM {t} WHERE user_id IN ({','.join('?' * len(ids)) or 'NULL'})", ids)
        c.execute("DELETE FROM users WHERE contact=?", (DEMO_CONTACT,))


def seed() -> int:
    clear()
    t = date.today()
    d = lambda n: (t - timedelta(days=n)).isoformat()
    lost = [("Ananya Rao", "Blue steel water bottle", "Bottle", "blue", "Library, 2nd floor", 3, "Navy blue insulated steel bottle with a small dent near the base and a sticker."),
            ("Karthik S", "Black ballpoint pen", "Pen", "black", "Block C classroom 204", 4, "Black Parker style metal pen with silver clip, engraved initials."),
            ("Meera Iyer", "Red laptop backpack", "Bag", "red", "Canteen", 2, "Red backpack with laptop sleeve, keychain on zip, contains notebooks."),
            ("Rohit Menon", "White wireless earbuds", "Electronics", "white", "Seminar hall", 5, "White earbuds in a white charging case with scratches."),
            ("Divya P", "Green water bottle", "Bottle", "green", "Sports ground", 6, "Green plastic bottle with a sports club logo.")]
    found = [("Security Desk", "Blue flask", "Bottle", "blue", "Library", 2, "Blue steel flask with a sticker, small dent at the bottom."),
             ("Arjun K", "Black metal pen", "Pen", "black", "Block C 204", 3, "Black metal pen with silver clip and engraving."),
             ("Lakshmi N", "Red backpack", "Bag", "red", "Canteen area", 1, "Red backpack with keychain, has books and a laptop sleeve."),
             ("Faisal A", "White earphones case", "Electronics", "white", "Seminar hall", 4, "White earbuds with charging case."),
             ("Sneha R", "Black laptop bag", "Bag", "black", "Parking lot", 2, "Black laptop bag with a broken zip.")]
    n = 0
    for kind, rows in (("lost", lost), ("found", found)):
        for who, name, cat, col, loc, ago, desc in rows:
            uid = dbm.create_user(who, DEMO_CONTACT)
            iid = dbm.add_item(kind, uid, dict(item_name=name, category=cat, location=loc, event_date=d(ago), colour=col, description=desc,
                                               image_path=dbm.save_image(_img(cat, col)), status="approved"))
            n += 1
    matching.refresh_matches()
    return n
