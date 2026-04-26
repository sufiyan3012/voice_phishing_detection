import json
import math
from pathlib import Path

import numpy as np
from joblib import dump, load
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from utils.paths import models_dir

AUDIO_MODEL_FILE = "audio_model.joblib"
AUDIO_SCALER_FILE = "audio_scaler.joblib"

TEXT_MODEL_FILE = "text_model.joblib"
TEXT_SCALER_FILE = "text_scaler.joblib"

# Feature order for the audio model:
AUDIO_FEATURE_KEYS = [
    "duration_sec",
    "sample_rate",
    "rms",
    "zcr",
    "spectral_centroid",
    "clipping_ratio",
    "silence_ratio"
]

_models_loaded = False
_audio_model = None
_audio_scaler = None
_text_model = None
_text_scaler = None


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def ensure_models_loaded():
    global _models_loaded, _audio_model, _audio_scaler, _text_model, _text_scaler
    if _models_loaded:
        return

    mdir = models_dir()
    mdir.mkdir(parents=True, exist_ok=True)

    audio_model_path = mdir / AUDIO_MODEL_FILE
    audio_scaler_path = mdir / AUDIO_SCALER_FILE

    text_model_path = mdir / TEXT_MODEL_FILE
    text_scaler_path = mdir / TEXT_SCALER_FILE

    if not audio_model_path.exists() or not audio_scaler_path.exists():
        _train_demo_audio_model(audio_model_path, audio_scaler_path)
    if not text_model_path.exists() or not text_scaler_path.exists():
        _train_demo_text_model(text_model_path, text_scaler_path)

    _audio_model = load(audio_model_path)
    _audio_scaler = load(audio_scaler_path)
    _text_model = load(text_model_path)
    _text_scaler = load(text_scaler_path)

    _models_loaded = True


def _train_demo_audio_model(model_path: Path, scaler_path: Path):
    """
    Trains a demo LogisticRegression model on simulated data (no paid APIs, no GPU).
    Replace this with real labeled feature data for production.
    """
    rng = np.random.default_rng(1337)

    n = 1200
    # benign distribution
    benign = np.column_stack([
        rng.uniform(20, 240, n),           # duration
        rng.choice([8000, 16000, 44100], n),
        rng.uniform(0.01, 0.08, n),        # rms
        rng.uniform(0.02, 0.10, n),        # zcr
        rng.uniform(600, 2400, n),         # centroid
        rng.uniform(0.000, 0.010, n),      # clipping
        rng.uniform(0.05, 0.40, n),        # silence
    ])

    # phishing distribution (more clipped, more silence, sometimes shorter, "sharper" centroid)
    phish = np.column_stack([
        rng.uniform(5, 90, n),
        rng.choice([8000, 16000, 44100], n),
        rng.uniform(0.02, 0.12, n),
        rng.uniform(0.06, 0.22, n),
        rng.uniform(1400, 5200, n),
        rng.uniform(0.010, 0.080, n),
        rng.uniform(0.25, 0.85, n),
    ])

    X = np.vstack([benign, phish]).astype(np.float64)
    y = np.array([0] * n + [1] * n)

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)

    clf = LogisticRegression(max_iter=1200, n_jobs=1)
    clf.fit(Xs, y)

    dump(clf, model_path)
    dump(scaler, scaler_path)


def _train_demo_text_model(model_path: Path, scaler_path: Path):
    """
    Tiny numeric model for transcripts (simulated training).
    Text features are computed as heuristic signals; ML maps them to probability.
    """
    rng = np.random.default_rng(2024)

    n = 1500
    # Features:
    # [urgency, finance, credentials, authority, threat, link_mention, callback_push]
    benign = rng.uniform(0, 0.35, size=(n, 7))
    phish = rng.uniform(0.25, 1.0, size=(n, 7))

    # Make phishing more "spiky" on certain dimensions
    phish[:, 0] = rng.uniform(0.6, 1.0, n)  # urgency
    phish[:, 2] = rng.uniform(0.4, 1.0, n)  # credentials
    phish[:, 5] = rng.uniform(0.2, 1.0, n)  # link mention

    X = np.vstack([benign, phish]).astype(np.float64)
    y = np.array([0] * n + [1] * n)

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)

    clf = LogisticRegression(max_iter=1200, n_jobs=1)
    clf.fit(Xs, y)

    dump(clf, model_path)
    dump(scaler, scaler_path)


def predict_audio_features(features: dict) -> tuple[float, str]:
    ensure_models_loaded()

    x = np.array([[float(features.get(k, 0.0)) for k in AUDIO_FEATURE_KEYS]], dtype=np.float64)
    xs = _audio_scaler.transform(x)
    proba = float(_audio_model.predict_proba(xs)[0, 1])
    pred = "Phishing" if proba >= 0.5 else "Benign"
    return proba, pred


def _text_signals(text: str) -> dict:
    t = (text or "").lower()

    def score_any(keywords):
        hits = sum(1 for k in keywords if k in t)
        return min(1.0, hits / max(1, len(keywords) * 0.6))

    urgency = score_any(["urgent", "immediately", "right now", "asap", "within", "today", "now"])
    finance = score_any(["bank", "account", "upi", "card", "otp", "payment", "refund", "loan", "transaction"])
    credentials = score_any(["otp", "password", "pin", "cvv", "code", "verify", "login"])
    authority = score_any(["police", "customs", "government", "support", "security team", "it team", "manager"])
    threat = score_any(["blocked", "suspended", "arrest", "legal", "fine", "fraud", "complaint"])
    link_mention = score_any(["http", "www.", "link", "apk", "download", "install"])
    callback_push = score_any(["do not disconnect", "stay on call", "keep the line", "don't tell anyone", "secret"])

    return {
        "urgency": float(urgency),
        "finance": float(finance),
        "credentials": float(credentials),
        "authority": float(authority),
        "threat": float(threat),
        "link_mention": float(link_mention),
        "callback_push": float(callback_push),
    }


def predict_text(text: str) -> tuple[float, str, dict]:
    ensure_models_loaded()

    sig = _text_signals(text)
    x = np.array([[sig[k] for k in ["urgency","finance","credentials","authority","threat","link_mention","callback_push"]]], dtype=np.float64)
    xs = _text_scaler.transform(x)
    proba = float(_text_model.predict_proba(xs)[0, 1])
    pred = "Phishing" if proba >= 0.5 else "Benign"
    return proba, pred, sig