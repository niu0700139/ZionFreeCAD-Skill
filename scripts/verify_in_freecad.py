# -*- coding: utf-8 -*-
"""Reopen and verify a delivered model inside a FRESH FreeCADCmd process.

The separate process matters: it is the save -> close -> reopen evidence that
an in-memory check cannot provide.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "lib"))

import FreeCAD as App
import Part
import Mesh

from evidence import (PASS, FAIL, NOT_VERIFIED, EXPERIMENTAL, now_iso,
                      read_json, write_json)
from geometry import extents

job = read_json(os.environ["OMNIFC_JOB"])
out = os.environ["OMNIFC_OUT"]
checks = []


def add(cid, status, detail, **extra):
    item = {"id": cid, "status": status, "detail": detail}
    item.update(extra)
    checks.append(item)
    print("[%s] %s: %s" % (status, cid, detail))


def rel_diff(a, b):
    return abs(a - b) / max(abs(b), 1e-9)


def finish(exit_code):
    summary = {
        PASS: sum(1 for c in checks if c["status"] == PASS),
        FAIL: sum(1 for c in checks if c["status"] == FAIL),
        NOT_VERIFIED: sum(1 for c in checks if c["status"] == NOT_VERIFIED),
        EXPERIMENTAL: sum(1 for c in checks if c["status"] == EXPERIMENTAL),
    }
    write_json(os.path.join(out, "verify.json"), {
        "schema_version": "1.0",
        "verified_at": now_iso(),
        "fresh_process": True,
        "summary": summary,
        "checks": checks,
    })
    print("OMNIFC_VERIFY_OK %s" % summary)
    return exit_code


doc_path = os.path.join(out, job["outputs"]["document"])
if not os.path.isfile(doc_path):
    add("document_reopen", FAIL, "document missing: %s" % doc_path)
    sys.exit(finish(1))

try:
    doc = App.openDocument(doc_path)
except Exception as exc:
    add("document_reopen", FAIL, "reopen failed: %s" % exc)
    sys.exit(finish(1))

objs = [o for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull()]
add("document_reopen", PASS if objs else FAIL,
    "reopened %s with %d shapes" % (job["outputs"]["document"], len(objs)))

built_path = os.path.join(out, "built.json")
built = read_json(built_path) if os.path.isfile(built_path) else None
if built is None:
    add("built_manifest", FAIL, "built.json missing; cannot compare pre/post close")
else:
    add("built_manifest", PASS, "built.json present (%d parts)" % len(built["parts"]))

by_label = {}
for o in objs:
    by_label.setdefault(o.Label, []).append(o)

validation = job.get("validation", {})

# --- part integrity: valid solids, positive volume ---
integrity = []
if built:
    for part in built["parts"]:
        name = part["name"]
        found = by_label.get(name)
        if not found:
            integrity.append("%s: MISSING" % name)
            continue
        shp = found[0].Shape
        if not shp.isValid() or len(shp.Solids) < 1 or shp.Volume <= 0:
            integrity.append("%s: invalid geometry" % name)
    add("part_integrity", FAIL if integrity else PASS,
        "; ".join(integrity) if integrity else "all parts are valid solids")

    # --- volume readback (pre-close manifest vs reopened document) ---
    drift = []
    for part in built["parts"]:
        found = by_label.get(part["name"])
        if found:
            d = rel_diff(found[0].Shape.Volume, part["volume"])
            if d > 1e-6:
                drift.append("%s %.2e" % (part["name"], d))
    add("volume_readback", FAIL if drift else PASS,
        "max relative drift: " + (", ".join(drift) if drift else "< 1e-6"))

    # --- optional job-level expectations ---
    expected = validation.get("geometry", [])
    if expected:
        problems = []
        for item in expected:
            found = by_label.get(item["name"])
            if not found:
                problems.append("%s: MISSING" % item["name"])
                continue
            shp = found[0].Shape
            if item.get("volume") is not None:
                tol = float(item.get("tolerance", 0.001))
                d = rel_diff(shp.Volume, float(item["volume"]))
                if d > tol:
                    problems.append("%s volume drift %.4f > %.4f" % (item["name"], d, tol))
            if item.get("solids") is not None and len(shp.Solids) != int(item["solids"]):
                problems.append("%s solids %d != %s" % (item["name"], len(shp.Solids), item["solids"]))
        add("geometry_expectations", FAIL if problems else PASS,
            "; ".join(problems) if problems else "%d expectations matched" % len(expected))

    # --- bounding box: coarse check only (OCC bbox can be inflated for tori/lofts) ---
    bb_tol = float(validation.get("bbox_tolerance", 0.05))
    bbox_problems = []
    for part in built["parts"]:
        found = by_label.get(part["name"])
        if not found:
            continue
        now = extents(found[0].Shape, float(part.get("tess_tol", 0.5)))
        if any(abs(a - b) > bb_tol for a, b in zip(now, part["bbox"])):
            bbox_problems.append(part["name"])
    add("bbox_readback", FAIL if bbox_problems else PASS,
        "outside %.2f mm: %s" % (bb_tol, ", ".join(bbox_problems) if bbox_problems else "none"),
        caveat="tessellated vertex extents; OCC BoundBox is not used for this check")

# --- static interference between declared pairs ---
pairs = validation.get("interference", [])
if pairs:
    clashes = []
    for pair in pairs:
        a_objs, b_objs = by_label.get(pair["a"], []), by_label.get(pair["b"], [])
        if not a_objs or not b_objs:
            clashes.append("%s/%s: MISSING" % (pair["a"], pair["b"]))
            continue
        aa, bb = a_objs[0].Shape.BoundBox, b_objs[0].Shape.BoundBox
        pad = float(pair.get("bbox_pad", 0.05))
        overlap = (aa.XMin < bb.XMax + pad and aa.XMax > bb.XMin - pad and
                   aa.YMin < bb.YMax + pad and aa.YMax > bb.YMin - pad and
                   aa.ZMin < bb.ZMax + pad and aa.ZMax > bb.ZMin - pad)
        vol = 0.0
        if overlap:
            try:
                common = a_objs[0].Shape.common(b_objs[0].Shape)
                vol = float(common.Volume) if common.Solids else 0.0
            except Exception as exc:
                clashes.append("%s/%s: common() failed %s" % (pair["a"], pair["b"], exc))
                continue
        limit = float(pair.get("max_volume", 0.0)) + float(pair.get("tolerance", 0.0))
        if vol > limit:
            clashes.append("%s/%s: %.3f mm3 > %.3f" % (pair["a"], pair["b"], vol, limit))
    add("static_interference", FAIL if clashes else PASS,
        "; ".join(clashes) if clashes else "%d pairs clean" % len(pairs),
        note="static solid intersection only; continuous swept collision is NOT supported")

# --- STEP round trip ---
step = job["outputs"].get("step")
if step:
    sp = os.path.join(out, step)
    if not os.path.isfile(sp):
        add("step_roundtrip", FAIL, "STEP file missing")
    else:
        try:
            reopened = Part.read(sp)
            total = built["total_volume"] if built else sum(o.Shape.Volume for o in objs)
            d = rel_diff(float(reopened.Volume), float(total))
            add("step_roundtrip", PASS if d <= 1e-3 else FAIL,
                "volume drift %.2e" % d, tolerance=1e-3)
        except Exception as exc:
            add("step_roundtrip", FAIL, "Part.read failed: %s" % exc)

# --- STL: bytes + facet count; editing round trip is explicitly NOT verified ---
stl = job["outputs"].get("stl")
if stl:
    mp = os.path.join(out, stl)
    if not os.path.isfile(mp) or os.path.getsize(mp) == 0:
        add("stl_bytes", FAIL, "STL missing or empty")
    else:
        try:
            facets = Mesh.Mesh(mp).CountFacets
            add("stl_bytes", PASS if facets > 0 else FAIL,
                "%d bytes, %d facets" % (os.path.getsize(mp), facets))
        except Exception as exc:
            add("stl_bytes", FAIL, "facet read failed: %s" % exc)
    add("stl_editability", NOT_VERIFIED,
        "independent CAD re-import / edit was not verified")

add("units", PASS if job.get("units") == "mm" else NOT_VERIFIED,
    "declared units: %s" % job.get("units"))

App.closeDocument(doc.Name)
sys.exit(finish(0 if not any(c["status"] == FAIL for c in checks) else 1))
