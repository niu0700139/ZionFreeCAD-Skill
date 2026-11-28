# -*- coding: utf-8 -*-
"""Dependency-free evidence helpers (SHA-256, atomic JSON, timestamps)."""
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone

SCHEMA_VERSION = "1.0"
PASS = "PASS"
FAIL = "FAIL"
EXPERIMENTAL = "EXPERIMENTAL"
NOT_VERIFIED = "NOT_VERIFIED"
STATUSES = (PASS, FAIL, EXPERIMENTAL, NOT_VERIFIED)


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def run_id():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    """Write JSON atomically so a crash cannot leave a half-written report."""
    directory = os.path.dirname(os.path.abspath(path))
    if directory and not os.path.isdir(directory):
        os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".ev-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return path


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def inventory(root, skip_dirs=("state", "__pycache__")):
    """Mapping of relative path -> SHA-256 for every deliverable under root."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace("\\", "/")
            out[rel] = sha256_file(full)
    return dict(sorted(out.items()))
