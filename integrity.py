import json
import hashlib
from datetime import datetime
from pathlib import Path

from models.db import db
from models.schema import AnalysisRun
from utils.paths import ledger_path


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def append_ledger_and_chain_hash(run: AnalysisRun) -> dict:
    """
    Blockchain-inspired local evidence ledger:
      - hash each run
      - chain hashes (prev_hash)
      - store in JSON ledger
      - store run_hash + prev_hash in DB record
    """
    lp = ledger_path()
    lp.parent.mkdir(parents=True, exist_ok=True)

    if lp.exists():
        try:
            ledger = json.loads(lp.read_text(encoding="utf-8") or "[]")
            if not isinstance(ledger, list):
                ledger = []
        except Exception:
            ledger = []
    else:
        ledger = []

    prev_hash = ledger[-1]["run_hash"] if ledger else "0" * 64

    payload = {
        "run_id": run.id,
        "user_id": run.user_id,
        "created_at": run.created_at.isoformat() if run.created_at else datetime.utcnow().isoformat(),
        "analysis_type": run.analysis_type,
        "prediction": run.prediction,
        "probability": float(run.probability or 0.0),
        "risk_level": run.risk_level,
        "features_json": run.features_json or "{}",
        "findings_json": run.findings_json or "[]",
        "filename": run.filename,
        "prev_hash": prev_hash,
    }

    run_hash = _sha256_hex(_canonical_json(payload))

    ledger_entry = {
        "ts_utc": datetime.utcnow().isoformat() + "Z",
        "run_id": run.id,
        "prev_hash": prev_hash,
        "run_hash": run_hash,
        "algo": "SHA256",
    }

    ledger.append(ledger_entry)

    # Persist ledger
    try:
        lp.write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        # If ledger write fails, still store hash in DB to keep demo stable
        pass

    # Store into DB
    try:
        run.prev_hash = prev_hash
        run.run_hash = run_hash
        db.session.commit()
    except Exception:
        db.session.rollback()

    return {"prev_hash": prev_hash, "run_hash": run_hash}