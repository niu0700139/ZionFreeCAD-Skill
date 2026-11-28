# -*- coding: utf-8 -*-
"""Helpers imported by build scripts running inside FreeCADCmd."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))

import FreeCAD as App
import Part
import Mesh

from evidence import now_iso, read_json, write_json
from geometry import extents, occ_bbox


def context():
    """Read the job and the run directory handed over by the runner."""
    job = read_json(os.environ["OMNIFC_JOB"])
    out = os.environ["OMNIFC_OUT"]
    os.makedirs(out, exist_ok=True)
    return job, out


def add_part(doc, label, shape, color=None):
    obj = doc.addObject("Part::Feature", label.replace(" ", "_"))
    obj.Label = label
    obj.Shape = shape
    if color is not None and getattr(obj, "ViewObject", None) is not None:
        obj.ViewObject.ShapeColor = color
    return obj


def measure(obj, tol=0.5):
    shp = obj.Shape
    return {
        "name": obj.Label,
        "valid": bool(shp.isValid()),
        "solids": len(shp.Solids),
        "volume": float(shp.Volume),
        "bbox": extents(shp, tol),
        "occ_bbox": occ_bbox(shp),
        "tess_tol": tol,
    }


def save_outputs(doc, job, out):
    """Save FCStd / STEP / STL and write built.json (the pre-close manifest)."""
    doc.recompute()
    outputs = job.get("outputs", {})
    doc_path = os.path.join(out, outputs["document"])
    doc.saveAs(doc_path)

    objs = [o for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull()]
    shapes = [o.Shape for o in objs]
    if outputs.get("step") and objs:
        # Part.export needs document objects, not bare TopoShapes; passing
        # shapes silently writes a header-only STEP file.
        Part.export(objs, os.path.join(out, outputs["step"]))
    if outputs.get("stl") and objs:
        Mesh.export(objs, os.path.join(out, outputs["stl"]))

    built = {
        "schema_version": "1.0",
        "created_at": now_iso(),
        "document": outputs["document"],
        "parts": [measure(o) for o in objs],
        "total_volume": float(sum(s.Volume for s in shapes)),
    }
    write_json(os.path.join(out, "built.json"), built)
    print("OMNIFC_BUILD_OK parts=%d volume=%.3f" % (len(objs), built["total_volume"]))
    return built
