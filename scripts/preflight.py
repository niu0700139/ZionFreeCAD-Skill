# -*- coding: utf-8 -*-
"""Locate a usable FreeCADCmd and record an evidence-grade preflight report."""
import argparse
import glob
import json
import os
import platform
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
from evidence import PASS, FAIL, NOT_VERIFIED, now_iso, read_json, write_json  # noqa: E402


def candidate_paths():
    """This machine's FreeCAD install lives in a directory with a literal '=' in its name."""
    pats = [
        os.environ.get("FREECADCMD", ""),
        r"D:\FreeCAD*\bin\freecadcmd.exe",
        r"D:\FreeCAD*\**\bin\freecadcmd.exe",
        r"C:\Program Files\FreeCAD*\bin\freecadcmd.exe",
        r"C:\Program Files (x86)\FreeCAD*\bin\freecadcmd.exe",
    ]
    found = []
    for p in pats:
        if not p:
            continue
        for hit in glob.glob(p, recursive=True):
            if hit not in found:
                found.append(hit)
    if platform.system() != "Windows":
        found.append("freecadcmd")
    return found


def probe(exe, out_dir):
    target = os.path.join(out_dir, "version_probe.json")
    env = os.environ.copy()
    env["OMNIFC_VERSION_OUT"] = target
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run([exe, os.path.join(HERE, "fc_version.py")],
                          env=env, cwd=out_dir, capture_output=True,
                          text=True, errors="replace", timeout=300)
    if proc.returncode != 0 or not os.path.isfile(target):
        return None, "probe failed (rc=%s): %s" % (proc.returncode, proc.stderr[-400:])
    return read_json(target), None


def run_preflight(out_dir, override=None):
    os.makedirs(out_dir, exist_ok=True)
    notes = []
    exe = override or (candidate_paths() or [None])[0]
    version, error = (None, "no FreeCADCmd found")
    if exe:
        version, error = probe(exe, out_dir)
    if error:
        notes.append(error)
    report = {
        "schema_version": "1.0",
        "checked_at": now_iso(),
        "status": PASS if version else FAIL,
        "freecadcmd": exe,
        "version": version["version"] if version else None,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "notes": notes,
        "acceptance": {
            "headless_build": PASS if version else FAIL,
            "other_major_versions": NOT_VERIFIED,
            "gui_only_features": NOT_VERIFIED,
        },
    }
    write_json(os.path.join(out_dir, "preflight.json"), report)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="preflight_out", help="directory for preflight.json")
    ap.add_argument("--freecadcmd", default=None, help="explicit FreeCADCmd path")
    args = ap.parse_args()
    report = run_preflight(os.path.abspath(args.out), args.freecadcmd)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == PASS else 1


if __name__ == "__main__":
    sys.exit(main())
