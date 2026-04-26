from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from models.db import db


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    runs = db.relationship("AnalysisRun", backref="user", lazy=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        try:
            return check_password_hash(self.password_hash, password)
        except Exception:
            return False

    @staticmethod
    def bootstrap_default_admin():
        """
        Creates a demo admin:
          email: admin@demo.local
          pass : Admin@123
        """
        u = User(name="Demo Admin", email="admin@demo.local")
        u.set_password("Admin@123")
        db.session.add(u)
        db.session.commit()


class AnalysisRun(db.Model):
    __tablename__ = "analysis_runs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    analysis_type = db.Column(db.String(20), nullable=False)  # audio/text
    input_text = db.Column(db.Text, nullable=True)
    filename = db.Column(db.String(260), nullable=True)

    prediction = db.Column(db.String(20), nullable=False)     # Phishing/Benign
    probability = db.Column(db.Float, nullable=False)
    risk_level = db.Column(db.String(20), nullable=False)

    features_json = db.Column(db.Text, nullable=False, default="{}")
    findings_json = db.Column(db.Text, nullable=False, default="[]")

    # Integrity chain fields
    prev_hash = db.Column(db.String(64), nullable=True)
    run_hash = db.Column(db.String(64), nullable=True)