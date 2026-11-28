# -*- coding: utf-8 -*-
"""Generate an engineering drawing (SVG + DXF + BOM) from a saved FreeCAD model.

Projection uses native TechDraw view objects. Dimensions, BOM and balloons are
scripted SVG annotations and are explicitly labelled non-associative.
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "lib"))

import FreeCAD as App
import Part
import TechDraw

from evidence import now_iso, read_json, write_json
from geometry import extents

job = read_json(os.environ["OMNIFC_JOB"])
out = os.environ["OMNIFC_OUT"]
cfg = job.get("drawing", {})
sheet = cfg.get("sheet", "a4")
SHEETS = {"a4": (297.0, 210.0), "a3": (420.0, 297.0)}
W, H = SHEETS[sheet]

DIRECTIONS = {
    "front": (0.0, -1.0, 0.0),
    "top": (0.0, 0.0, 1.0),
    "right": (1.0, 0.0, 0.0),
    "iso": (1.0, -1.0, 1.0),
}
XDIRECTIONS = {
    "front": (1.0, 0.0, 0.0),
    "top": (1.0, 0.0, 0.0),
    "right": (0.0, 1.0, 0.0),
    "iso": (1.0, 1.0, 0.0),
}
POSITIONS = {
    "a4": {"front": (85.0, 130.0), "top": (85.0, 80.0),
           "right": (220.0, 130.0), "iso": (220.0, 80.0)},
    "a3": {"front": (115.0, 205.0), "top": (115.0, 110.0),
           "right": (305.0, 205.0), "iso": (305.0, 110.0)},
}
MAX_SCALE = {"a4": 0.6, "a3": 0.8}
BOM_MAX_ROWS = {"a4": 6, "a3": 9}
view_names = [v for v in cfg.get("views", ["front", "top", "right", "iso"])
              if v in DIRECTIONS]

doc = App.openDocument(os.path.join(out, job["outputs"]["document"]))
objs = [o for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull()]
compound = Part.makeCompound([o.Shape for o in objs])

bb = extents(compound, 0.5)
sizes = {"X": bb[3] - bb[0], "Y": bb[4] - bb[1], "Z": bb[5] - bb[2]}
span = max(max(sizes.values()), 1.0)
scale = float(cfg["scale"]) if cfg.get("scale") else min(100.0 / span, MAX_SCALE[sheet])

# ---------- native TechDraw page: geometry for SVG and DXF ----------
template_path = os.path.join(REPO, "templates", "gb_%s.svg" % sheet)
page = doc.addObject("TechDraw::DrawPage", "DrawingPage")
tpl = doc.addObject("TechDraw::DrawSVGTemplate", "DrawingTemplate")
tpl.Template = template_path
page.Template = tpl

views = {}
for name in view_names:
    view = doc.addObject("TechDraw::DrawViewPart", "View_" + name)
    view.Source = objs
    view.Direction = App.Vector(*DIRECTIONS[name])
    view.XDirection = App.Vector(*XDIRECTIONS[name])
    view.ScaleType = "Custom"
    view.Scale = scale
    page.addView(view)
    if "AutoPosition" in view.PropertiesList:
        view.AutoPosition = False
    view.X, view.Y = POSITIONS[sheet].get(name, (W / 2, H / 2))
    views[name] = view
doc.recompute()


def dim_line(x1, y1, x2, y2, label):
    a = 2.2
    return (
        '<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#000" stroke-width="0.25"/>'
        '<polygon points="%.2f,%.2f %.2f,%.2f %.2f,%.2f" fill="#000"/>'
        '<polygon points="%.2f,%.2f %.2f,%.2f %.2f,%.2f" fill="#000"/>'
        '<text x="%.2f" y="%.2f" font-family="sans-serif" font-size="3.2" fill="#000" '
        'text-anchor="middle">%s</text>' %
        (x1, y1, x2, y2,
         x1, y1, x1 + a, y1 - a / 2, x1 + a, y1 + a / 2,
         x2, y2, x2 - a, y2 - a / 2, x2 - a, y2 + a / 2,
         (x1 + x2) / 2, y1 - 2.0, label))


# ---------- SVG groups ----------
groups = []
view_info = []
for name in view_names:
    view = views[name]
    svg = TechDraw.viewPartAsSvg(view)
    paths = re.findall(r'd\s*=\s*"([^"]+)"', svg)
    vx, vy = view.X.Value, view.Y.Value
    groups.append('<g transform="translate(%.3f %.3f)">%s</g>' % (vx, vy, svg))
    groups.append('<text x="%.2f" y="%.2f" font-family="sans-serif" font-size="3.5" '
                  'fill="#000" text-anchor="middle">%s</text>'
                  % (vx, vy + (24.0 if sheet == "a4" else 28.0), name.upper()))
    view_info.append({"name": name, "direction": DIRECTIONS[name],
                      "paths": len(paths), "scale": scale})

# dimensions in the free top-right area
dx = 170.0 if sheet == "a4" else 285.0
dim_y = 46.0 if sheet == "a4" else 56.0
for i, key in enumerate(("X", "Y", "Z")):
    length = min(max(sizes[key] * scale, 2.0), 105.0)
    groups.append(dim_line(dx, dim_y - i * 7.0, dx + length, dim_y - i * 7.0,
                           "%s %.1f" % (key, sizes[key])))

# ---------- BOM ----------
rows = []
for idx, obj in enumerate(sorted(objs, key=lambda o: o.Label), 1):
    rows.append([idx, obj.Label, len(obj.Shape.Solids), round(obj.Shape.Volume, 1)])
with open(os.path.join(out, "bom.csv"), "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerow(["item", "name", "qty", "total_volume_mm3"])
    writer.writerows(rows)

shown = min(int(cfg.get("bom_rows", BOM_MAX_ROWS[sheet])), len(rows), BOM_MAX_ROWS[sheet])
y0 = 164.0 if sheet == "a4" else 242.0
row_h = 4.0
groups.append('<text x="20" y="%.2f" font-family="sans-serif" font-size="4" '
              'font-weight="bold" fill="#000">BILL OF MATERIALS</text>' % (y0 - 3))
for i, row in enumerate(rows[:shown]):
    y = y0 + i * row_h
    groups.append('<text x="20" y="%.2f" font-family="sans-serif" font-size="3" fill="#000">%d</text>' % (y, row[0]))
    groups.append('<text x="28" y="%.2f" font-family="sans-serif" font-size="3" fill="#000">%s</text>' % (y, row[1][:24]))
    groups.append('<text x="105" y="%.2f" font-family="sans-serif" font-size="3" fill="#000">%d</text>' % (y, row[2]))
    groups.append('<text x="120" y="%.2f" font-family="sans-serif" font-size="3" fill="#000">%.1f</text>' % (y, row[3]))
if len(rows) > shown:
    groups.append('<text x="20" y="%.2f" font-family="sans-serif" font-size="3" fill="#000">'
                  'Full BOM: bom.csv (%d rows)</text>' % (y0 + shown * row_h + 2, len(rows)))

# ---------- balloons ----------
balloons = min(int(cfg.get("balloons", 8)), len(rows))
for i in range(balloons):
    if sheet == "a4":
        bx = 25.0 + (i % 4) * 17.0
        by = 106.0 + (i // 4) * 12.0
    else:
        bx = 25.0 + (i % 5) * 18.0
        by = 178.0 + (i // 5) * 12.0
    cx, cy = POSITIONS[sheet].get("front", (W / 2, H / 2))
    groups.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#000" stroke-width="0.2"/>'
                  % (bx, by, cx, cy))
    groups.append('<circle cx="%.2f" cy="%.2f" r="4" fill="#fff" stroke="#000" stroke-width="0.3"/>' % (bx, by))
    groups.append('<text x="%.2f" y="%.2f" font-family="sans-serif" font-size="3.5" fill="#000" '
                  'text-anchor="middle">%d</text>' % (bx, by + 1.2, i + 1))

# ---------- compose SVG ----------
with open(template_path, encoding="utf-8") as f:
    template = f.read()
title_values = (
    '<text x="225" y="169" font-family="sans-serif" font-size="3.2" fill="#000">%s</text>'
    '<text x="225" y="180" font-family="sans-serif" font-size="3.0" fill="#000">%s</text>'
    '<text x="260" y="180" font-family="sans-serif" font-size="3.0" fill="#000">%.3f</text>'
    % (job.get("job_id"), job.get("job_id")[:12], scale)) if sheet == "a4" else (
    '<text x="345" y="252" font-family="sans-serif" font-size="3.5" fill="#000">%s</text>'
    '<text x="352" y="264" font-family="sans-serif" font-size="3.0" fill="#000">%s</text>'
    '<text x="390" y="264" font-family="sans-serif" font-size="3.0" fill="#000">%.3f</text>'
    % (job.get("job_id"), job.get("job_id")[:10], scale))
notes = (
    '<text x="20" y="23" font-family="sans-serif" font-size="4" font-weight="bold" '
    'fill="#000">%s</text>'
    '<text x="20" y="29" font-family="sans-serif" font-size="3" fill="#000">'
    'UNIT mm | SCALE %.4f | DIMENSIONS AUTO-MEASURED (NON-ASSOCIATIVE)</text>'
    % (job.get("job_id"), scale)) + title_values
svg = template.rstrip().replace("</svg>", notes + "\n" + "\n".join(groups) + "\n</svg>")
svg_path = os.path.join(out, "drawing.svg")
with open(svg_path, "w", encoding="utf-8") as f:
    f.write(svg)

# ---------- native DXF from the same page ----------
dxf_path = os.path.join(out, "drawing.dxf")
dxf_error = None
try:
    TechDraw.writeDXFPage(page, dxf_path)
except Exception as exc:
    dxf_error = str(exc)

manifest = {
    "schema_version": "1.0",
    "created_at": now_iso(),
    "sheet": sheet,
    "scale": scale,
    "document": job["outputs"]["document"],
    "views": view_info,
    "dimensions": {k: round(v, 3) for k, v in sizes.items()},
    "bom_rows": len(rows),
    "bom_shown": shown,
    "balloons": balloons,
    "svg": os.path.basename(svg_path),
    "dxf": os.path.basename(dxf_path) if os.path.isfile(dxf_path) else None,
    "dxf_error": dxf_error,
    "note": "dimensions, BOM and balloons are scripted annotations, not associative TechDraw objects",
}
write_json(os.path.join(out, "drawing.json"), manifest)
print("OMNIFC_DRAW_OK views=%d bom=%d" % (len(view_info), len(rows)))
