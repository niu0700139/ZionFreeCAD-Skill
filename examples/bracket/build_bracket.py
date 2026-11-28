# -*- coding: utf-8 -*-
"""Example build job: a through-hole base plate plus a clearance pin."""
import os
import sys

sys.path.insert(0, os.environ["OMNIFC_SCRIPTS"])
sys.path.insert(0, os.path.join(os.environ["OMNIFC_SCRIPTS"], "lib"))

import FreeCAD as App
import Part
from fc_common import context, add_part, save_outputs

job, out = context()
p = job["parameters"]

doc = App.newDocument(job["job_id"])

# base plate with a through hole
base = Part.makeBox(p["width"], p["height"], p["thickness"])
hole = Part.makeCylinder(
    p["hole_d"] / 2.0, p["thickness"],
    App.Vector(p["hole_x"], p["hole_y"], 0),
)
add_part(doc, "base", base.cut(hole))

# pin: radial clearance means it must NOT intersect the plate
pin_r = p["hole_d"] / 2.0 - p["clearance"]
pin = Part.makeCylinder(
    pin_r, p["pin_height"],
    App.Vector(p["hole_x"], p["hole_y"], -p["pin_below"]),
)
add_part(doc, "pin", pin)

save_outputs(doc, job, out)
