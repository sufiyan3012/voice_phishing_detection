import wave
from pathlib import Path

import numpy as np


def _read_wav(path: Path):
    with wave.open(str(path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    # Only handle PCM widths commonly found in WAV (8-bit unsigned, 16-bit signed, 32-bit signed)
    if sampwidth == 1:
        data = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
        data = (data - 128.0) / 128.0
    elif sampwidth == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError("Unsupported WAV sample width for this demo.")

    if n_channels > 1:
        data = data.reshape(-1, n_channels).mean(axis=1)

    return data, sample_rate


def extract_audio_features(wav_path: Path) -> dict:
    """
    Lightweight "audio forensics" without external codecs, GPU, or paid APIs.
    Intended for student demos and enterprise-looking UX.
    """
    data, sr = _read_wav(wav_path)
    data = np.nan_to_num(data)

    duration_sec = float(len(data) / max(1, sr))

    # RMS energy
    rms = float(np.sqrt(np.mean(np.square(data))) + 1e-12)

    # Zero crossing rate
    zcr = float(np.mean(np.abs(np.diff(np.sign(data))) > 0))

    # Spectral centroid-ish (simple FFT magnitude weighted average frequency)
    # Use a short slice if huge file for speed
    max_samples = min(len(data), sr * 10)  # first 10 seconds
    segment = data[:max_samples]

    if len(segment) < 256:
        spectral_centroid = 0.0
    else:
        window = np.hanning(len(segment))
        spec = np.abs(np.fft.rfft(segment * window))
        freqs = np.fft.rfftfreq(len(segment), d=1.0 / sr)
        denom = float(np.sum(spec) + 1e-12)
        spectral_centroid = float(np.sum(freqs * spec) / denom)

    # Clipping ratio
    clipping_ratio = float(np.mean(np.abs(data) >= 0.98))

    # Silence ratio (near-zero)
    silence_ratio = float(np.mean(np.abs(data) <= 0.01))

    return {
        "duration_sec": round(duration_sec, 4),
        "sample_rate": float(sr),
        "rms": round(rms, 6),
        "zcr": round(zcr, 6),
        "spectral_centroid": round(spectral_centroid, 2),
        "clipping_ratio": round(clipping_ratio, 6),
        "silence_ratio": round(silence_ratio, 6),
    }