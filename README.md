# AI Smart Lost & Found System

A Streamlit web app for campus lost-and-found: report lost/found items, AI category recognition from photos,
an explainable smart-matching engine, search/filters and a secured admin dashboard. Data lives in SQLite.

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```
Optional: open **Admin → Settings → Load demo data** to add illustrative sample reports (drawn placeholder images).

## Admin access
- Username `admin`, default password `Admin@123`. **You are forced to change it at first sign-in.**
- Or set `ADMIN_PASSWORD` in the environment before the first run to start with your own password.
- Sign-in locks for 60 s after 5 failures; sessions expire after 30 min idle; passwords are PBKDF2-hashed.
- Student contact details are visible only on the Admin pages. Public pages show first name + last initial.

## AI model status: NOT TRAINED YET
No trained model ships with this project and no photos are bundled, so **the app shows no AI prediction** and asks the
user to pick the category (it never fakes predictions). To train a real one:
1. Collect photos (150+ per class is a good start) into `dataset/Bottle`, `dataset/Pen`, `dataset/Bag`, `dataset/Electronics`.
2. `python train_model.py` (MobileNetV2 transfer learning; first run downloads ImageNet weights, needs internet).
3. This writes `models/lost_found_classifier.keras` and `models/labels.json`. Restart the app: predictions, confidence
   and manual correction appear automatically on both report forms, and match photo-similarity upgrades from a plain
   colour comparison to CNN-embedding similarity.

The training pipeline was smoke-tested end to end on throwaway synthetic images (the resulting model was deleted).
Real accuracy depends on your dataset: check the validation accuracy printed after training.

## Smart matching
Score (0-100) = category 30% + item name 25% + colour 15% + description 12% + location 10% + date 8%; when both
reports have photos, photo similarity takes 12% and the rest scale down. Different categories are capped below the
display threshold (40). A match is **a lead, never proof of ownership**: staff verify photo ID and an unseen detail.

## Structure
`app.py` navigation + theme · `database.py` SQLite · `ai_model.py` inference/similarity · `train_model.py` ·
`matching.py` · `ui.py` styling/cards · `report_form.py` shared form · `pages/` (home, report_lost, report_found,
search, matches, admin) · `seed_demo.py` · `uploads/` · `models/` · `assets/`

## Privacy notes
Uploaded photos are re-encoded (EXIF/GPS stripped). All user text is HTML-escaped. Ask students not to put ID numbers
in descriptions. The SQLite file `lost_found.db` and `uploads/` contain personal data: do not commit them.
