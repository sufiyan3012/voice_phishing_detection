from flask import Flask
from flask_login import LoginManager
from models.db import db
from models.schema import User
from utils.paths import ensure_runtime_folders, get_database_uri
from utils.errors import register_error_handlers

login_manager = LoginManager()
login_manager.login_view = "main.login"

def create_app():
    app = Flask(__name__, template_folder="../templates", static_folder="../static")

    # Sensible defaults (change in production)
    app.config["SECRET_KEY"] = "dev-secret-change-me"
    app.config["SQLALCHEMY_DATABASE_URI"] = get_database_uri()
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB

    ensure_runtime_folders()

    db.init_app(app)
    login_manager.init_app(app)
    register_error_handlers(app)

    from detector.routes import bp as main_bp
    app.register_blueprint(main_bp)

    with app.app_context():
        db.create_all()
        # Create a default admin user if none exist (demo-friendly)
        if not User.query.first():
            User.bootstrap_default_admin()

    return app


@login_manager.user_loader
def load_user(user_id: str):
    try:
        return User.query.get(int(user_id))
    except Exception:
        return None