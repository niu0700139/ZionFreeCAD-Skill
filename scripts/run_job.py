# -*- coding: utf-8 -*-
"""Drive one job: validate -> preflight -> build -> verify -> evidence report."""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "lib"))

from evidence import (PASS, FAIL, NOT_VERIFIED, inventory, now_iso, read_json,
                      run_id, write_json)  # noqa: E402
from job_schema import validate_job  # noqa: E402
import preflight  # noqa: E402

REPO_ROOT = os.path.dirname(HERE)


def env_for(job_path, out):
    env = os.environ.copy()
    env.update({
        "OMNIFC_JOB": job_path,
        "OMNIFC_OUT": out,
        "OMNIFC_SCRIPTS": HERE,
        "PYTHONIOENCODING": "utf-8",
    })
    return env


def run_freecad(exe, script, job_path, out, name):
    log_dir = os.path.join(out, "logs")
    os.makedirs(log_dir, exist_ok=True)
    proc = subprocess.run([exe, os.path.abspath(script)], env=env_for(job_path, out),
                          cwd=out, capture_output=True, text=True, errors="replace", timeout=1800)
    log = os.path.join(log_dir, name + ".log")
    with open(log, "w", encoding="utf-8") as f:
        f.write("COMMAND: %s %s\nEXIT: %s\n\n--- stdout ---\n%s\n--- stderr ---\n%s\n"
                % (exe, script, proc.returncode, proc.stdout, proc.stderr))
    return proc


def marker(out, name):
    return os.path.join(out, "state", name + ".ok")


def done(out, name, required=()):
    return (os.path.isfile(marker(out, name)) and
            all(os.path.exists(os.path.join(out, r)) for r in required))


def mark(out, name):
    path = marker(out, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(now_iso() + "\n")


def write_report(out, result):
    checks = result["checks"]
    lines = [
        "# ZionFreeCAD 验收报告",
        "",
        "- 作业：`%s`  |  运行：`%s`" % (result["job_id"], result["run_id"]),
        "- 总判定：**%s**  |  完成时间：%s" % (result["overall"], result["finished_at"]),
        "- 宿主：%s" % (result["host"].get("freecadcmd") or "未找到"),
        "",
        "## 检查结果",
        "",
        "| 检查 | 状态 | 说明 |",
        "|---|---|---|",
    ]
    for c in checks:
        detail = str(c["detail"]).replace("|", "\\|").replace("\n", " ")
        lines.append("| `%s` | %s | %s |" % (c["id"], c["status"], detail))
    lines += ["", "## 证据文件（SHA-256）", ""]
    for rel, digest in sorted(result["evidence"].items()):
        lines.append("- `%s` — `%s`" % (rel, digest))
    lines += [
        "",
        "状态分级：`PASS` 实测通过；`FAIL` 未通过；`EXPERIMENTAL` 实验性；"
        "`NOT_VERIFIED` 未验证（不计为通过，也不伪造数据）。",
        "",
    ]
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("job", help="job JSON path")
    ap.add_argument("--repo-root", default=REPO_ROOT)
    ap.add_argument("--out-root", default=os.path.join(REPO_ROOT, "outputs"))
    ap.add_argument("--run", default=None, help="existing run id to resume")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--freecadcmd", default=os.environ.get("FREECADCMD"))
    args = ap.parse_args()

    job_path = os.path.abspath(args.job)
    if not os.path.isfile(job_path):
        print("job not found: %s" % job_path)
        return 2
    job = read_json(job_path)
    errors = validate_job(job, os.path.abspath(args.repo_root))
    if errors:
        print("INVALID JOB:")
        for e in errors:
            print(" -", e)
        return 2

    job_id = job["job_id"]
    out_root = os.path.abspath(args.out_root)
    if args.resume and not args.run:
        base = os.path.join(out_root, job_id)
        runs = sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))) if os.path.isdir(base) else []
        if not runs:
            print("no run to resume")
            return 2
        args.run = runs[-1]
    run = args.run or run_id()
    out = os.path.join(out_root, job_id, run)
    os.makedirs(out, exist_ok=True)

    # 1. preflight
    if not done(out, "preflight", ("preflight.json",)):
        pf = preflight.run_preflight(out, args.freecadcmd)
        if pf["status"] != PASS:
            write_report(out, {
                "schema_version": "1.0", "job_id": job_id, "run_id": run,
                "finished_at": now_iso(), "overall": FAIL,
                "checks": [{"id": "preflight", "status": FAIL, "detail": "; ".join(pf["notes"])}],
                "evidence": inventory(out), "host": pf,
            })
            return 2
        mark(out, "preflight")
    pf = read_json(os.path.join(out, "preflight.json"))
    exe = pf["freecadcmd"]

    # 2. build (real geometry, fresh process)
    if not done(out, "build", ("built.json", job["outputs"]["document"])):
        script = os.path.join(os.path.abspath(args.repo_root), job["build_script"].replace("/", os.sep))
        proc = run_freecad(exe, script, job_path, out, "build")
        if proc.returncode != 0 or not os.path.isfile(os.path.join(out, "built.json")):
            print("build failed; see logs/build.log")
            return 1
        mark(out, "build")

    # 3. verify in a SEPARATE process: this is the save/close/reopen evidence
    if not done(out, "verify", ("verify.json",)):
        proc = run_freecad(exe, os.path.join(HERE, "verify_in_freecad.py"), job_path, out, "verify")
        if not os.path.isfile(os.path.join(out, "verify.json")):
            print("verify failed; see logs/verify.log")
            return 1
        mark(out, "verify")

    # 4. drawing jobs: project views and write SVG / DXF / BOM
    drawing = None
    pdf = None
    if job.get("document_type") == "drawing":
        if not done(out, "draw", ("drawing.svg", "drawing.json")):
            proc = run_freecad(exe, os.path.join(HERE, "draw_in_freecad.py"), job_path, out, "draw")
            if not os.path.isfile(os.path.join(out, "drawing.json")):
                print("draw failed; see logs/draw.log")
                return 1
            mark(out, "draw")
        drawing = read_json(os.path.join(out, "drawing.json"))
        if not done(out, "pdf", ("drawing_pdf.json",)):
            subprocess.run(
                [sys.executable, os.path.join(HERE, "make_pdf.py"),
                 "--svg", os.path.join(out, "drawing.svg"),
                 "--pdf", os.path.join(out, "drawing.pdf"),
                 "--out-json", os.path.join(out, "drawing_pdf.json")],
                cwd=out, capture_output=True, text=True, timeout=300)
            mark(out, "pdf")
        if os.path.isfile(os.path.join(out, "drawing_pdf.json")):
            pdf = read_json(os.path.join(out, "drawing_pdf.json"))

    verify = read_json(os.path.join(out, "verify.json"))
    checks = list(verify.get("checks", []))
    if drawing:
        dxf_path = os.path.join(out, drawing["dxf"]) if drawing.get("dxf") else ""
        checks.extend([
            {"id": "drawing_views",
             "status": PASS if len(drawing.get("views", [])) >= 3 else FAIL,
             "detail": "%d projected views" % len(drawing.get("views", []))},
            {"id": "drawing_dimensions",
             "status": PASS if len(drawing.get("dimensions", {})) >= 3 else FAIL,
             "detail": "X/Y/Z auto-measured"},
            {"id": "drawing_bom",
             "status": PASS if drawing.get("bom_rows", 0) > 0 else FAIL,
             "detail": "%d BOM rows, %d shown, full list in bom.csv"
                       % (drawing.get("bom_rows", 0), drawing.get("bom_shown", 0))},
            {"id": "drawing_balloons",
             "status": PASS if drawing.get("balloons", 0) > 0 else FAIL,
             "detail": "%d balloons" % drawing.get("balloons", 0)},
            {"id": "drawing_dxf",
             "status": PASS if dxf_path and os.path.isfile(dxf_path) and os.path.getsize(dxf_path) > 0 else FAIL,
             "detail": drawing.get("dxf_error") or "native TechDraw DXF page"},
        ])
        if pdf:
            checks.append({"id": "drawing_pdf", "status": pdf["status"],
                           "detail": "%s: %s" % (pdf.get("tool") or "none", pdf.get("detail"))})
    if not any(c["status"] == PASS for c in checks):
        checks.insert(0, {"id": "verification", "status": FAIL, "detail": "no check passed"})
    failed = [c["id"] for c in checks if c["status"] == FAIL]
    overall = FAIL if failed else (PASS if any(c["status"] == PASS for c in checks) else NOT_VERIFIED)

    result = {
        "schema_version": "1.0",
        "job_id": job_id,
        "run_id": run,
        "finished_at": now_iso(),
        "overall": overall,
        "failed_checks": failed,
        "checks": checks,
        "host": pf,
        "drawing": drawing,
        "pdf": pdf,
        "evidence": inventory(out),
        "acceptance": {
            "fresh_process_reopen": PASS,
            "static_interference": PASS if any(c["id"] == "static_interference" and c["status"] == PASS for c in checks) else NOT_VERIFIED,
            "continuous_swept_collision": NOT_VERIFIED,
            "independent_cad_editability": NOT_VERIFIED,
            "associative_dimensions": NOT_VERIFIED,
            "drawing_annotations": "scripted (SVG overlays), not native TechDraw dimensions",
        },
    }
    write_json(os.path.join(out, "result.json"), result)
    write_report(out, result)
    mark(out, "report")
    print("OVERALL %s | run dir: %s" % (overall, out))
    return 0 if overall == PASS else 1


if __name__ == "__main__":
    sys.exit(main())
