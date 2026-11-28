# -*- coding: utf-8 -*-
"""Regenerate the bicycle viewer and simulation HTML from a job run.

Usage:
    python scripts/make_pages.py                 # latest bicycle_road run
    python scripts/make_pages.py --run-dir outputs/bicycle_road/<run_id>
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def latest_run(job_id):
    base = os.path.join(ROOT, "outputs", job_id)
    if not os.path.isdir(base):
        raise SystemExit("no runs found for %s; run the job first" % job_id)
    runs = sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d)))
    if not runs:
        raise SystemExit("no runs found for %s; run the job first" % job_id)
    return os.path.join(base, runs[-1])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--job-id", default="bicycle_road")
    ap.add_argument("--run-dir", default=None, help="explicit run directory")
    args = ap.parse_args()

    run = os.path.abspath(args.run_dir) if args.run_dir else latest_run(args.job_id)
    if not os.path.isdir(run):
        raise SystemExit("run directory not found: %s" % run)

    env = os.environ.copy()
    env["OMNIFC_OUT"] = run
    for rel in ("examples/bicycle/make_viewer.py", "examples/bicycle/make_sim.py"):
        subprocess.run([sys.executable, os.path.join(ROOT, rel)], env=env,
                       cwd=ROOT, check=True)
    print("pages written to %s" % run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
