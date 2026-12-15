"""Train the 4-class (Bottle / Pen / Bag / Electronics) image classifier.

Dataset layout (any number of .jpg/.png files per folder, 150+ per class recommended):
    dataset/Bottle/*.jpg   dataset/Pen/*.jpg   dataset/Bag/*.jpg   dataset/Electronics/*.jpg

Usage:
    python train_model.py                      # MobileNetV2 transfer learning (downloads ImageNet weights once)
    python train_model.py --epochs 12 --data my_photos
    python train_model.py --no-pretrained      # offline, random init (only for pipeline tests: poor accuracy)
"""
import argparse
import json
from pathlib import Path

import tensorflow as tf

from ai_model import CLASSES, IMG_SIZE, LABELS_PATH, MODEL_PATH

ap = argparse.ArgumentParser()
ap.add_argument("--data", default="dataset")
ap.add_argument("--epochs", type=int, default=10)
ap.add_argument("--batch", type=int, default=32)
ap.add_argument("--no-pretrained", action="store_true")
args = ap.parse_args()

data = Path(args.data)
missing = [c for c in CLASSES if not (data / c).is_dir() or not any((data / c).iterdir())]
if missing:
    raise SystemExit(f"Dataset incomplete. Add images to: {', '.join(str(data / m) for m in missing)}")

common = dict(directory=str(data), class_names=CLASSES, image_size=(IMG_SIZE, IMG_SIZE),
              batch_size=args.batch, validation_split=0.2, seed=42, label_mode="categorical")
train = tf.keras.utils.image_dataset_from_directory(subset="training", **common)
val = tf.keras.utils.image_dataset_from_directory(subset="validation", **common)
train, val = train.prefetch(tf.data.AUTOTUNE), val.prefetch(tf.data.AUTOTUNE)

base = tf.keras.applications.MobileNetV2(input_shape=(IMG_SIZE, IMG_SIZE, 3), include_top=False,
                                         weights=None if args.no_pretrained else "imagenet")
base.trainable = False
augment = tf.keras.Sequential([tf.keras.layers.RandomFlip("horizontal"), tf.keras.layers.RandomRotation(0.1),
                               tf.keras.layers.RandomZoom(0.15), tf.keras.layers.RandomContrast(0.15)])
inp = tf.keras.Input((IMG_SIZE, IMG_SIZE, 3))
x = augment(inp)
x = tf.keras.applications.mobilenet_v2.preprocess_input(x)  # preprocessing lives inside the model
x = base(x, training=False)
x = tf.keras.layers.GlobalAveragePooling2D(name="embedding")(x)
x = tf.keras.layers.Dropout(0.25)(x)
out = tf.keras.layers.Dense(len(CLASSES), activation="softmax")(x)
model = tf.keras.Model(inp, out)

cb = [tf.keras.callbacks.EarlyStopping(patience=3, restore_best_weights=True, monitor="val_accuracy")]
model.compile("adam", "categorical_crossentropy", metrics=["accuracy"])
model.fit(train, validation_data=val, epochs=args.epochs, callbacks=cb)

if not args.no_pretrained:  # light fine-tuning of the top of the backbone
    base.trainable = True
    for layer in base.layers[:-30]:
        layer.trainable = False
    model.compile(tf.keras.optimizers.Adam(1e-5), "categorical_crossentropy", metrics=["accuracy"])
    model.fit(train, validation_data=val, epochs=max(3, args.epochs // 2), callbacks=cb)

loss, acc = model.evaluate(val, verbose=0)
MODEL_PATH.parent.mkdir(exist_ok=True)
model.save(MODEL_PATH)
LABELS_PATH.write_text(json.dumps(CLASSES))
print(f"Saved {MODEL_PATH} | validation accuracy: {acc:.1%}")
