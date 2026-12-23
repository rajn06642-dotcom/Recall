"""Synchronize authoritative `ml/artifacts/` -> `backend/ml/artifacts/` for container builds."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "ml" / "artifacts"
DST_DIR = ROOT / "backend" / "ml" / "artifacts"
DEPLOY_FILES = ("model.joblib", "metrics.json")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sync_deployment_artifacts() -> dict[str, str]:
    DST_DIR.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}
    for filename in DEPLOY_FILES:
        src = SRC_DIR / filename
        if not src.exists():
            raise FileNotFoundError(f"Authoritative ML artifact missing: {src}")
        dst = DST_DIR / filename
        shutil.copy2(src, dst)
        src_hash = _sha256(src)
        dst_hash = _sha256(dst)
        if src_hash != dst_hash:
            raise RuntimeError(f"Artifact checksum mismatch after copy for {filename}")
        hashes[filename] = src_hash
    return hashes


if __name__ == "__main__":
    result = sync_deployment_artifacts()
    for name, digest in result.items():
        print(f"Synced {name} (sha256={digest[:12]}) -> {DST_DIR / name}")
