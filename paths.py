import sys
from pathlib import Path


def get_app_root() -> Path:
    """
    In PyInstaller EXE:
      - templates/static/models live in _MEIPASS (read-only)
      - runtime-writable files should live next to the EXE (sys.executable directory)
    In normal Python:
      - project root is the folder containing run.py
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def resource_dir() -> Path:
    """
    Read-only resources:
    - In PyInstaller: sys._MEIPASS
    - In dev: app root
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS).resolve()
    return get_app_root()


def uploads_dir() -> Path:
    p = get_app_root() / "uploads"
    p.mkdir(parents=True, exist_ok=True)
    return p


def models_dir() -> Path:
    # In EXE, allow models to be writable (train-on-first-run), so keep them near exe
    p = get_app_root() / "models"
    p.mkdir(parents=True, exist_ok=True)
    return p


def ledger_path() -> Path:
    p = get_app_root() / "database" / "ledger.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def ensure_runtime_folders():
    (get_app_root() / "database").mkdir(parents=True, exist_ok=True)
    uploads_dir()
    models_dir()
    lp = ledger_path()
    if not lp.exists():
        lp.write_text("[]", encoding="utf-8")


def get_database_uri() -> str:
    # Must be in app root as data.db to avoid sqlite path errors in EXE
    db_path = get_app_root() / "data.db"
    return f"sqlite:///{db_path.as_posix()}"