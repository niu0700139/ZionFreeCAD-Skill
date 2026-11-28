# -*- coding: utf-8 -*-
"""Geometry helpers shared by the build and verify sides.

OCC's Shape.BoundBox can be inflated by tens of millimetres for tori and
lofts, and can change after a save/reopen.  Use tessellated vertex extents
instead when a stable, comparable coarse bbox is needed.
"""


def extents(shape, deflection=0.5):
    """Return [xmin, ymin, zmin, xmax, ymax, zmax] from tessellated vertices."""
    try:
        verts, _ = shape.tessellate(deflection)
    except Exception:
        verts = []
    if not verts:
        bb = shape.BoundBox
        return [float(bb.XMin), float(bb.YMin), float(bb.ZMin),
                float(bb.XMax), float(bb.YMax), float(bb.ZMax)]
    xs = [v.x for v in verts]
    ys = [v.y for v in verts]
    zs = [v.z for v in verts]
    return [float(min(xs)), float(min(ys)), float(min(zs)),
            float(max(xs)), float(max(ys)), float(max(zs))]


def occ_bbox(shape):
    bb = shape.BoundBox
    return [float(bb.XMin), float(bb.YMin), float(bb.ZMin),
            float(bb.XMax), float(bb.YMax), float(bb.ZMax)]
