import os
import json
from datetime import datetime, timedelta
from pathlib import Path

from flask import (
    Blueprint, render_template, request, redirect, url_for,
    flash, send_file
)
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename

from models.db import db
from models.schema import User, AnalysisRun

from detector.ml import ensure_models_loaded, predict_audio_features, predict_text
from detector.audio_forensics import extract_audio_features
from detector.scoring import compute_risk_and_findings
from detector.integrity import append_ledger_and_chain_hash
from detector.report import build_pdf_report

from utils.paths import get_app_root, uploads_dir, models_dir
from utils.notifications import simulate_alert

bp = Blueprint("main", __name__)

ALLOWED_AUDIO_EXT = {"wav"}


@bp.get("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("main.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        try:
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""

            user = User.query.filter_by(email=email).first()
            if not user or not user.check_password(password):
                flash("Invalid credentials.", "danger")
                return render_template("auth_login.html")

            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("main.dashboard"))
        except Exception:
            flash("Login failed due to an unexpected error.", "danger")
            return render_template("auth_login.html")

    return render_template("auth_login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        try:
            name = (request.form.get("name") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""

            if not name or not email or not password:
                flash("All fields are required.", "warning")
                return render_template("auth_register.html")

            if User.query.filter_by(email=email).first():
                flash("Email already registered. Please login.", "warning")
                return redirect(url_for("main.login"))

            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

            flash("Account created. Please login.", "success")
            return redirect(url_for("main.login"))
        except Exception:
            db.session.rollback()
            flash("Registration failed due to an unexpected error.", "danger")
            return render_template("auth_register.html")

    return render_template("auth_register.html")


@bp.get("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("main.login"))


@bp.get("/dashboard")
@login_required
def dashboard():
    try:
        ensure_models_loaded()

        # Summary metrics
        total = AnalysisRun.query.filter_by(user_id=current_user.id).count()
        high_crit = AnalysisRun.query.filter(
            AnalysisRun.user_id == current_user.id,
            AnalysisRun.risk_level.in_(["High", "Critical"])
        ).count()

        last_run = AnalysisRun.query.filter_by(user_id=current_user.id).order_by(AnalysisRun.created_at.desc()).first()

        avg_prob = db.session.query(db.func.avg(AnalysisRun.probability)).filter_by(user_id=current_user.id).scalar()
        avg_prob = float(avg_prob) if avg_prob is not None else 0.0

        # Risk distribution
        risks = ["Low", "Medium", "High", "Critical"]
        risk_counts = []
        for r in risks:
            c = AnalysisRun.query.filter_by(user_id=current_user.id, risk_level=r).count()
            risk_counts.append(c)

        # Trend (last 14 days)
        days = 14
        today = datetime.utcnow().date()
        labels = []
        counts = []
        for i in range(days - 1, -1, -1):
            d = today - timedelta(days=i)
            labels.append(d.strftime("%d-%b"))
            start = datetime(d.year, d.month, d.day)
            end = start + timedelta(days=1)
            c = AnalysisRun.query.filter(
                AnalysisRun.user_id == current_user.id,
                AnalysisRun.created_at >= start,
                AnalysisRun.created_at < end
            ).count()
            counts.append(c)

        return render_template(
            "dashboard.html",
            summary={
                "total": total,
                "high_crit": high_crit,
                "avg_prob": round(avg_prob, 3),
                "last_run": last_run.created_at.strftime("%Y-%m-%d %H:%M:%S UTC") if last_run else "—"
            },
            chart_data={
                "risk_labels": risks,
                "risk_counts": risk_counts,
                "trend_labels": labels,
                "trend_counts": counts
            }
        )
    except Exception:
        flash("Dashboard could not be loaded. Showing minimal view.", "warning")
        return render_template(
            "dashboard.html",
            summary={"total": 0, "high_crit": 0, "avg_prob": 0.0, "last_run": "—"},
            chart_data={"risk_labels": ["Low","Medium","High","Critical"], "risk_counts": [0,0,0,0],
                        "trend_labels": [], "trend_counts": []}
        )


@bp.route("/analyze", methods=["GET", "POST"])
@login_required
def analyze():
    if request.method == "GET":
        return render_template("analyze.html")

    # POST
    try:
        ensure_models_loaded()

        text_input = (request.form.get("text_input") or "").strip()
        file = request.files.get("audio_file")

        if not text_input and (file is None or file.filename == ""):
            flash("Provide either text input OR upload a WAV file.", "warning")
            return redirect(url_for("main.analyze"))

        analysis_type = None
        features = {}
        probability = 0.0
        prediction = "Benign"

        saved_filename = None

        if file and file.filename:
            ext = file.filename.rsplit(".", 1)[-1].lower()
            if ext not in ALLOWED_AUDIO_EXT:
                flash("Only .wav audio is supported in this demo (no external codecs required).", "warning")
                return redirect(url_for("main.analyze"))

            safe_name = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            saved_filename = f"{timestamp}_{safe_name}"
            save_path = uploads_dir() / saved_filename
            file.save(str(save_path))

            analysis_type = "audio"
            features = extract_audio_features(save_path)
            probability, prediction = predict_audio_features(features)

        else:
            analysis_type = "text"
            features = {"text_length": len(text_input)}
            probability, prediction, text_signals = predict_text(text_input)
            features.update(text_signals)

        risk_level, findings = compute_risk_and_findings(
            analysis_type=analysis_type,
            probability=probability,
            prediction=prediction,
            features=features,
            text_input=text_input
        )

        # Create DB record
        run = AnalysisRun(
            user_id=current_user.id,
            analysis_type=analysis_type,
            input_text=(text_input[:5000] if text_input else None),
            filename=saved_filename,
            features_json=json.dumps(features, ensure_ascii=False),
            prediction=prediction,
            probability=float(probability),
            risk_level=risk_level,
            findings_json=json.dumps(findings, ensure_ascii=False),
        )
        db.session.add(run)
        db.session.commit()

        # Integrity chain (hash stored into run + ledger)
        chain_info = append_ledger_and_chain_hash(run)

        # Optional alert simulation (no SMTP/OAuth)
        if risk_level in ("High", "Critical"):
            simulate_alert(
                title="Voice Phishing Alert (Simulated)",
                message=f"Run #{run.id} flagged as {risk_level} risk. Prediction={prediction}, p={run.probability:.2f}"
            )

        flash("Analysis completed successfully.", "success")
        return redirect(url_for("main.result", run_id=run.id))

    except Exception:
        db.session.rollback()
        flash("Analysis failed due to an unexpected error. Please try again.", "danger")
        return redirect(url_for("main.analyze"))


@bp.get("/result/<int:run_id>")
@login_required
def result(run_id: int):
    try:
        run = AnalysisRun.query.filter_by(id=run_id, user_id=current_user.id).first()
        if not run:
            flash("Result not found.", "warning")
            return redirect(url_for("main.history"))

        features = json.loads(run.features_json or "{}")
        findings = json.loads(run.findings_json or "[]")

        return render_template(
            "result.html",
            run=run,
            features=features,
            findings=findings
        )
    except Exception:
        flash("Could not load result. Returning to history.", "warning")
        return redirect(url_for("main.history"))


@bp.get("/history")
@login_required
def history():
    try:
        page = int(request.args.get("page", "1"))
        page = max(page, 1)
        per_page = 10

        pagination = AnalysisRun.query.filter_by(user_id=current_user.id)\
            .order_by(AnalysisRun.created_at.desc())\
            .paginate(page=page, per_page=per_page, error_out=False)

        return render_template("history.html", pagination=pagination)
    except Exception:
        flash("History could not be loaded.", "warning")
        return render_template("history.html", pagination=None)


@bp.get("/report/<int:run_id>.pdf")
@login_required
def report(run_id: int):
    try:
        run = AnalysisRun.query.filter_by(id=run_id, user_id=current_user.id).first()
        if not run:
            flash("Report target not found.", "warning")
            return redirect(url_for("main.history"))

        pdf_path = build_pdf_report(run)
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=f"voice_phishing_report_run_{run.id}.pdf",
            mimetype="application/pdf"
        )
    except Exception:
        flash("Could not generate PDF report.", "danger")
        return redirect(url_for("main.result", run_id=run_id))