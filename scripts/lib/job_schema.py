# -*- coding: utf-8 -*-
"""Structural validation of a ZionFreeCAD job (no FreeCAD import required)."""
import os
import re

SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]+$")
DOCUMENT_TYPES = ("part", "assembly", "drawing")


def validate_job(job, repo_root=None):
    """Return a list of human-readable errors; empty list means valid."""
    errors = []
    if not isinstance(job, dict):
        return ["job must be a JSON object"]

    if job.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'")

    job_id = job.get("job_id")
    if not isinstance(job_id, str) or not SAFE_ID.match(job_id):
        errors.append("job_id must match ^[A-Za-z0-9_.-]+$")

    if job.get("document_type") not in DOCUMENT_TYPES:
        errors.append("document_type must be 'part' or 'assembly'")

    if job.get("units") != "mm":
        errors.append("units must be 'mm' (other units are not verified)")

    script = job.get("build_script")
    if not isinstance(script, str) or not script.strip():
        errors.append("build_script is required")
    elif repo_root and not os.path.isfile(os.path.join(repo_root, script.replace("/", os.sep))):
        errors.append("build_script not found: %s" % script)

    if not isinstance(job.get("parameters", {}), dict):
        errors.append("parameters must be an object")

    outputs = job.get("outputs", {})
    if not isinstance(outputs, dict) or not outputs.get("document"):
        errors.append("outputs.document is required (e.g. model.FCStd)")
    for key in ("document", "step", "stl"):
        value = outputs.get(key)
        if value is not None and (not isinstance(value, str) or os.path.isabs(value.replace("\\", "/"))):
            errors.append("outputs.%s must be a relative filename" % key)

    deps = job.get("dependencies", [])
    if not isinstance(deps, list):
        errors.append("dependencies must be a list")
    else:
        for i, dep in enumerate(deps):
            if not isinstance(dep, dict) or not dep.get("path") or not dep.get("sha256"):
                errors.append("dependencies[%d] needs path and sha256" % i)

    validation = job.get("validation", {})
    if not isinstance(validation, dict):
        errors.append("validation must be an object")
    else:
        for i, item in enumerate(validation.get("geometry", [])):
            if not isinstance(item, dict) or not item.get("name"):
                errors.append("validation.geometry[%d] needs name" % i)
            if isinstance(item, dict) and item.get("volume") is not None:
                try:
                    float(item["volume"])
                except (TypeError, ValueError):
                    errors.append("validation.geometry[%d].volume must be a number" % i)
        for i, item in enumerate(validation.get("interference", [])):
            if not isinstance(item, dict) or not item.get("a") or not item.get("b"):
                errors.append("validation.interference[%d] needs a and b" % i)

    if job.get("document_type") == "drawing":
        cfg = job.get("drawing")
        if not isinstance(cfg, dict):
            errors.append("drawing job requires a drawing config object")
        elif cfg.get("sheet", "a4") not in ("a4", "a3"):
            errors.append("drawing.sheet must be 'a4' or 'a3'")
    return errors
