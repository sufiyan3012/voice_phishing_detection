import json
from datetime import datetime
from pathlib import Path

from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from models.schema import AnalysisRun
from utils.paths import get_app_root


def build_pdf_report(run: AnalysisRun) -> Path:
    root = get_app_root()
    reports_dir = root / "database" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    out_path = reports_dir / f"voice_phishing_report_run_{run.id}.pdf"

    c = canvas.Canvas(str(out_path), pagesize=LETTER)
    width, height = LETTER

    y = height - 60

    def line(txt, dy=16, bold=False):
        nonlocal y
        if bold:
            c.setFont("Helvetica-Bold", 12)
        else:
            c.setFont("Helvetica", 11)
        c.drawString(50, y, txt)
        y -= dy

    c.setTitle(f"Voice Phishing Report - Run {run.id}")

    line("Voice Phishing Detection Report", dy=22, bold=True)
    c.setFont("Helvetica", 10)
    line(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC", dy=18)

    line(f"Run ID: {run.id}", bold=True)
    line(f"Analysis Type: {run.analysis_type}")
    line(f"Prediction: {run.prediction}")
    line(f"Probability: {float(run.probability or 0.0):.3f}")
    line(f"Risk Level: {run.risk_level}")

    y -= 6
    line("Evidence Integrity (Hash Chain)", dy=18, bold=True)
    line(f"Run Hash: {run.run_hash or 'N/A'}", dy=14)
    line(f"Prev Hash: {run.prev_hash or 'N/A'}", dy=14)

    y -= 8
    line("Findings Summary", dy=18, bold=True)
    try:
        findings = json.loads(run.findings_json or "[]")
    except Exception:
        findings = []

    for f in findings[:12]:
        msg = f"- [{f.get('severity','Low')}] {f.get('type','System')}: {f.get('msg','')}"
        if len(msg) > 110:
            msg = msg[:107] + "..."
        line(msg, dy=14)

    y -= 8
    line("Features (Key Signals)", dy=18, bold=True)
    try:
        feats = json.loads(run.features_json or "{}")
    except Exception:
        feats = {}

    # Print a compact selection
    keys = list(feats.keys())[:14]
    for k in keys:
        v = feats.get(k)
        txt = f"- {k}: {v}"
        if len(txt) > 110:
            txt = txt[:107] + "..."
        line(txt, dy=14)

    y -= 8
    line("Recommendations", dy=18, bold=True)
    recs = [
        "Do not share OTP/PIN/passwords on calls.",
        "Verify caller identity via official channels (call back using official numbers).",
        "Avoid installing APKs or clicking links shared over a call.",
        "If high risk, report to your security team and preserve audio evidence.",
    ]
    for r in recs:
        line(f"- {r}", dy=14)

    c.showPage()
    c.save()

    return out_path