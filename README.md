# Voice Phishing Detection Using Audio Forensics and Machine Learning (Flask + SQLite)

## Features
- Secure login (Werkzeug password hashing) + session management (Flask-Login)
- Analyze page:
  - Text input (transcript) OR WAV upload (audio forensics + ML)
- ML model (local, free, no APIs): sklearn LogisticRegression trained on simulated data (demo-friendly)
- Audio forensics:
  - duration, RMS, zero-crossing rate, spectral centroid-ish, clipping ratio, silence ratio
- Risk scoring: Low / Medium / High / Critical
- Dashboard:
  - Summary cards + 2 charts (Chart.js): risk distribution + runs trend
- History page (saved to SQLite) + Result page shows hash
- PDF report export (ReportLab)
- Evidence integrity ("blockchain-inspired"):
  - SHA256 hash per run + chained JSON ledger (`database/ledger.json`)

## Run (Windows 10/11, Python 3.12)
```bash
cd voice-phishing-detector
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py