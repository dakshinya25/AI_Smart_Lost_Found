"""Image recognition integration.

The app NEVER invents predictions. If no trained model exists in models/, `predict()` returns None
and the UI asks the user to choose the category manually. Train a model with `python train_model.py`.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "lost_found_classifier.keras"
LABELS_PATH = BASE_DIR / "models" / "labels.json"
CLASSES = ["Bottle", "Pen", "Bag", "Electronics"]
IMG_SIZE = 224
LOW_CONFIDENCE = 0.55


def model_available() -> bool:
    return MODEL_PATH.exists() and LABELS_PATH.exists()


def status_message() -> str:
    if model_available():
        return "Trained model loaded."
    return ("No trained model found. Add photos to dataset/<class>/ and run `python train_model.py` "
            "(see README). Until then, choose the category manually.")


@lru_cache(maxsize=1)
def _load():
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    import tensorflow as tf  # imported lazily: the rest of the app works without TensorFlow

    model = tf.keras.models.load_model(MODEL_PATH, compile=False)
    labels = json.loads(LABELS_PATH.read_text())
    embedder = None
    try:
        embedder = tf.keras.Model(model.input, model.get_layer("embedding").output)
    except ValueError:
        pass
    return model, labels, embedder


def _prep(img: Image.Image) -> np.ndarray:
    # The training script embeds MobileNetV2 preprocessing in the model, so feed raw 0-255 pixels.
    arr = np.asarray(img.convert("RGB").resize((IMG_SIZE, IMG_SIZE)), dtype="float32")
    return arr[None, ...]


def predict(img: Image.Image):
    """Return [(label, probability), ...] sorted high to low, or None if no trained model is installed."""
    if not model_available():
        return None
    try:
        model, labels, _ = _load()
        probs = model.predict(_prep(img), verbose=0)[0]
    except Exception as exc:  # corrupt/incompatible model file
        raise RuntimeError(f"Could not run the model: {exc}") from exc
    return sorted(zip(labels, map(float, probs)), key=lambda p: -p[1])


# ------------------------------------------------------------ image similarity
def _histogram(img: Image.Image) -> np.ndarray:
    small = np.asarray(img.convert("RGB").resize((96, 96)), dtype="int32") // 32  # 8 bins per channel
    idx = small[..., 0] * 64 + small[..., 1] * 8 + small[..., 2]
    h = np.bincount(idx.ravel(), minlength=512).astype("float32")
    return h / (np.linalg.norm(h) or 1.0)


@lru_cache(maxsize=512)
def _features(path: str, mtime: float):
    img = Image.open(path).convert("RGB")
    if model_available():
        try:
            _, _, emb = _load()
            if emb is not None:
                v = emb.predict(_prep(img), verbose=0)[0].astype("float32")
                return "embedding", v / (np.linalg.norm(v) or 1.0)
        except Exception:
            pass
    return "colour-histogram", _histogram(img)


def image_similarity(rel_a: str | None, rel_b: str | None):
    """Return (similarity 0..1, method) or (None, None) when either image is missing.

    method is 'embedding' (trained CNN features) or 'colour-histogram' (plain colour statistics, not AI).
    """
    if not rel_a or not rel_b:
        return None, None
    pa, pb = BASE_DIR / rel_a, BASE_DIR / rel_b
    if not pa.exists() or not pb.exists():
        return None, None
    ma, a = _features(str(pa), pa.stat().st_mtime)
    mb, b = _features(str(pb), pb.stat().st_mtime)
    if ma != mb:  # never compare features of different kinds
        a, b, ma = _histogram(Image.open(pa)), _histogram(Image.open(pb)), "colour-histogram"
    return float(max(0.0, min(1.0, np.dot(a, b)))), ma
