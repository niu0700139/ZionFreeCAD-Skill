# -*- coding: utf-8 -*-
"""Parametric road-bicycle builder for FreeCAD 1.1 (headless).

Geometry convention: X forward, Y lateral (drive side +Y), Z up, ground z=0.
Front end follows real steering geometry: head angle 73 deg, rake 45 mm,
axle-to-crown 370 mm, so the head tube sits ~150 mm behind the front axle
and the down tube clears the front tyre.
"""
import os, math, json, sys

sys.path.insert(0, os.environ["OMNIFC_SCRIPTS"])
sys.path.insert(0, os.path.join(os.environ["OMNIFC_SCRIPTS"], "lib"))

import FreeCAD as App
import Part
from fc_common import context, add_part, save_outputs

job, OUT = context()
LOG = []

def V(*a):
    return App.Vector(float(a[0]), float(a[1]), float(a[2]))

def cyl(p1, p2, r):
    a, b = V(*p1), V(*p2)
    d = b - a
    return Part.makeCylinder(r, d.Length, a, d)

def ycyl(x, z, y1, y2, r):
    return cyl((x, y1, z), (x, y2, z), r)

def box(x0, y0, z0, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x0, y0, z0))

# ---------------- key geometry (mm) ----------------
WHEEL_R = 346.0
RAX = (0.0, 0.0, 346.0)
FAX = (1020.0, 0.0, 346.0)
BB = (430.0, 0.0, 272.0)
ST = (300.0, 0.0, 790.0)

HEAD_ANGLE = math.radians(73.0)
RAKE = 45.0
ATC = 370.0
HEAD_TUBE_LEN = 150.0
_u = (-math.cos(HEAD_ANGLE), 0.0, math.sin(HEAD_ANGLE))      # up along the steering axis (leans back)
_n = (math.sin(HEAD_ANGLE), 0.0, math.cos(HEAD_ANGLE))       # perpendicular, pointing forward
# crown = axle + ATC*u - RAKE*n  ->  behind & above the axle
CROWN = (FAX[0] + ATC * _u[0] - RAKE * _n[0], 0.0,
         FAX[2] + ATC * _u[2] - RAKE * _n[2])
HT = (CROWN[0] + HEAD_TUBE_LEN * _u[0], 0.0, CROWN[2] + HEAD_TUBE_LEN * _u[2])
DT_JOIN = (CROWN[0] + 45.0 * _u[0], 0.0, CROWN[2] + 45.0 * _u[2])

PARTS = []

def add(name, shape, color):
    PARTS.append((name, shape, color))

# ---------------- wheels ----------------
def build_wheel(axle_x, hub_half=32.0, hub_drive=0.0, old=100.0, spokes_n=16):
    ax, az = axle_x, 346.0
    A = V(ax, 0, az)
    add("tyre", Part.makeTorus(331.0, 15.0, A, V(0, 1, 0)), "#1B1C1E")
    rim_o = Part.makeCylinder(316.0, 26.0, V(ax, -13, az), V(0, 1, 0))
    rim_i = Part.makeCylinder(292.0, 28.0, V(ax, -14, az), V(0, 1, 0))
    add("rim", rim_o.cut(rim_i), "#D2D7DD")
    add("hub", Part.makeCylinder(16.0, 2 * hub_half + hub_drive,
                                 V(ax, -hub_half, az), V(0, 1, 0)), "#98A0A9")
    # through-axle: reaches the dropouts so the wheel is not floating
    add("axle", Part.makeCylinder(5.0, 2 * old, V(ax, -old, az), V(0, 1, 0)), "#8A929B")
    for side, yfl in ((+1, 28.0), (-1, -28.0)):
        add("flange", Part.makeCylinder(24.0, 4.0,
                                        V(ax, yfl - 2.0, az), V(0, 1, 0)), "#8A929B")
        for i in range(spokes_n):
            phi = 2.0 * math.pi * i / spokes_n
            hub_pt = (ax + 20.0 * math.cos(phi), yfl, az + 20.0 * math.sin(phi))
            rim_pt = (ax + 300.0 * math.cos(phi + 0.24 * side), side * 6.0,
                      az + 300.0 * math.sin(phi + 0.24 * side))
            add("spoke", cyl(hub_pt, rim_pt, 1.8), "#E2E6EB")

# ---------------- frame ----------------
def build_frame():
    red = "#C0392B"
    add("seat_tube", cyl(BB, ST, 16.0), red)
    # top tube joins the head tube 25 mm below its top, leaving room for the stem
    tt_join = (HT[0] - 25.0 * _u[0], 0.0, HT[2] - 25.0 * _u[2])
    _d = App.Vector(tt_join[0] - ST[0], 0.0, tt_join[2] - ST[2])
    _d.normalize()
    tt_end = (tt_join[0] + 9.0 * _d.x, 0.0, tt_join[2] + 9.0 * _d.z)
    add("top_tube", cyl(ST, tt_end, 14.0), red)
    add("down_tube", cyl(BB, DT_JOIN, 18.0), red)
    add("head_tube", cyl(CROWN, HT, 14.0), red)
    # lug-style junction bosses
    add("lug_seat", Part.makeSphere(17.0, V(*ST)), red)
    add("lug_head", Part.makeSphere(16.0, V(*tt_join)), red)
    add("lug_dt", Part.makeSphere(19.5, V(*DT_JOIN)), red)
    add("bb_shell", ycyl(BB[0], BB[2], -36.0, 36.0, 18.0), "#3B4148")
    for s in (+1, -1):
        # rear end flares to 144 mm at the dropouts so the cassette clears the stays
        add("chainstay", cyl((BB[0], s * 12, BB[2]), (2.0, s * 72, 348.0), 11.0), red)
        add("seatstay", cyl((298.0, s * 11, 778.0), (2.0, s * 72, 352.0), 8.5), red)
        add("dropout", Part.makeCylinder(11.0, 14.0, V(0.0, s * 66, 346.0), V(0, 1, 0)),
            "#3B4148")

# ---------------- fork ----------------
def build_fork():
    red = "#C0392B"
    # steerer runs along the steering axis through the head tube, 25 mm above it
    top = (HT[0] + 25.0 * _u[0], 0.0, HT[2] + 25.0 * _u[2])
    add("steerer", cyl(CROWN, top, 11.0), "#3B4148")
    # headset cups
    add("headset_lo", cyl((CROWN[0] + 4 * _u[0], 0, CROWN[2] + 4 * _u[2]),
                          (CROWN[0] + 20 * _u[0], 0, CROWN[2] + 20 * _u[2]), 17.5), "#3B4148")
    add("headset_hi", cyl((HT[0] - 20 * _u[0], 0, HT[2] - 20 * _u[2]),
                          (HT[0] - 3 * _u[0], 0, HT[2] - 3 * _u[2]), 17.5), "#3B4148")
    # crown: lateral bridge joining the two blades
    add("crown", cyl((CROWN[0], -50, CROWN[2]), (CROWN[0], 50, CROWN[2]), 14.0), red)
    for s in (+1, -1):
        # tapered blade, crown -> dropout
        a = V(CROWN[0], s * 50, CROWN[2])
        b = V(FAX[0], s * 50, FAX[2])
        d = b - a
        add("blade", Part.makeCone(12.5, 7.5, d.Length, a, d), red)
        add("fork_end", Part.makeCylinder(13.0, 13.0, V(FAX[0], s * 44, FAX[2]), V(0, 1, 0)),
            "#3B4148")

# ---------------- cockpit ----------------
def catmull(keys, n=7):
    """Centripetal-ish Catmull-Rom through the key points (no global overshoot)."""
    P = [V(*k) for k in keys]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for j in range(n):
            t = j / float(n)
            t2, t3 = t * t, t * t * t
            out.append(p1 * 2.0 + (p2 - p0) * t +
                       (p0 * 2.0 - p1 * 5.0 + p2 * 4.0 - p3) * t2 +
                       (p1 * 3.0 - p0 - p2 * 3.0 + p3) * t3)
    out.append(P[-2])
    return [q * 0.5 for q in out[:-1]] + [out[-1]]

def build_cockpit():
    add("stem", cyl((HT[0] + 8 * _u[0], 0, HT[2] + 8 * _u[2]), (897.0, 0, 841.0), 8.5),
        "#2E343B")
    add("bar_clamp", ycyl(897.0, 841.0, -22.0, 22.0, 13.5), "#2E343B")
    add("top_cap", cyl((HT[0] + 8 * _u[0], 0, HT[2] + 8 * _u[2]),
                       (HT[0] + 14 * _u[0], 0, HT[2] + 14 * _u[2]), 13.0), "#2E343B")
    # drop bar: tops run laterally, ramps sweep forward, then a 140 mm drop
    keys = [
        (897.0,   0.0, 841.0),
        (897.0,  62.0, 841.0),
        (898.0, 118.0, 840.0),
        (904.0, 152.0, 837.0),
        (917.0, 178.0, 831.0),
        (936.0, 194.0, 821.0),
        (955.0, 201.0, 807.0),
        (967.0, 203.0, 789.0),
        (971.0, 203.0, 768.0),
        (967.0, 203.0, 746.0),
        (956.0, 202.0, 726.0),
        (940.0, 200.0, 710.0),
        (920.0, 198.0, 702.0),
    ]
    path_pts = catmull(keys, 6)
    try:
        wire = Part.makePolygon(path_pts)
        bb = wire.BoundBox
        if not (880.0 < bb.XMin and bb.XMax < 1000.0):
            raise RuntimeError("bar out of bounds %s" % bb)
        tan = path_pts[1] - path_pts[0]
        tan.normalize()
        prof = Part.Wire([Part.Edge(Part.Circle(path_pts[0], tan, 10.0))])
        bar = wire.makePipeShell([prof], True, False)
        if not bar or bar.isNull():
            raise RuntimeError("pipe failed")
        add("bar", bar, "#1F2328")
    except Exception as e:
        LOG.append("pipe fallback: %s" % e)
        for i in range(len(path_pts) - 1):
            a, b = path_pts[i], path_pts[i + 1]
            add("bar_seg", Part.makeCylinder(10.0, (b - a).Length, a, (b - a)), "#1F2328")
        add("bar_end1", Part.makeSphere(10.0, path_pts[0]), "#1F2328")
        add("bar_end2", Part.makeSphere(10.0, path_pts[-1]), "#1F2328")
    # integrated brake hoods + lever blades, so the bar reads as a real cockpit
    add("hood", Part.makeCone(11.0, 16.0, 62.0, V(920.0, 175.0, 829.0),
                              V(0.80, 0.45, -0.40)), "#1F2328")
    add("lever", cyl((972.0, 205.0, 792.0), (985.0, 207.0, 736.0), 5.0), "#3B4148")
    for name, shape, col in list(PARTS):
        if name.startswith("bar") or name.startswith("hood") or name.startswith("lever"):
            add(name + "_L", shape.mirror(V(0, 0, 0), V(0, 1, 0)), col)

# ---------------- saddle (nose forward, wide tail) ----------------
def build_saddle():
    add("seatpost", cyl((300.0, 0, 748.0), (308.0, 0, 824.0), 8.0), "#3B4148")
    add("post_clamp", box(292.0, -14.0, 818.0, 30, 28, 12), "#3B4148")

    def ell_wire(x, w, h, zc, n=24):
        pts = [App.Vector(x, w * math.cos(2 * math.pi * k / n),
                          zc + h * math.sin(2 * math.pi * k / n)) for k in range(n)]
        bs = Part.BSplineCurve()
        bs.interpolate(pts, PeriodicFlag=True)
        return Part.Wire([bs.toShape()])

    # x increases forward: blunt wide tail at low x, narrow nose at high x
    secs = [(158, 44, 9, 842), (172, 64, 16, 841), (196, 74, 20, 839),
            (232, 76, 21, 836), (272, 68, 20, 833), (315, 55, 17, 831),
            (360, 38, 13, 830), (400, 22, 9, 830), (438, 9, 5, 830)]
    solid = Part.makeLoft([ell_wire(*s) for s in secs], True)
    add("saddle", solid, "#2A2D31")
    for s in (+1, -1):
        add("saddle_rail", cyl((200.0, s * 26, 817.0), (405.0, s * 24, 818.0), 3.2),
            "#8A929B")

# ---------------- drivetrain (drive side = +Y) ----------------
def belt_tangent(c1, r1, c2, r2):
    dx, dz = c1[0] - c2[0], c1[1] - c2[1]
    d = math.hypot(dx, dz)
    g = math.acos(max(-1.0, min(1.0, (r1 - r2) / d)))
    m = math.atan2(dz, dx)
    out = []
    for s in (+1, -1):
        th = m + s * g
        n = (math.cos(th), math.sin(th))
        p1 = (c1[0] - r1 * n[0], c1[1] - r1 * n[1])
        p2 = (c2[0] - r2 * n[0], c2[1] - r2 * n[1])
        out.append((p1, p2))
    return out

def build_drivetrain():
    global CHAIN
    CHAIN_Y = 43.5          # real road chainline: 43.5 mm from the frame centre plane
    CRANK_LEN = 170.0
    CRANK_Y = 55.0          # crank arms sit outboard of the ring, clearing the chain
    C1, r1 = (430.0, 272.0), 100.0          # 50T ring, r = 100 mm
    C2, r2 = (0.0, 346.0), 38.0             # chain runs on the 38T cog (2nd from inside)
    CHAIN = dict(c1=C1, r1=r1, c2=C2, r2=r2, y=CHAIN_Y, crank=CRANK_LEN)
    # bottom-bracket spindle sticks out of the shell, cranks clamp on its ends
    add("bb_spindle", ycyl(430.0, 272.0, -CRANK_Y, CRANK_Y, 8.0), "#8A929B")
    # chainring: toothed annulus + flat spider blades + hub, all on the chain line
    ring = Part.makeCylinder(r1, 3.0, V(430.0, CHAIN_Y - 1.5, 272.0), V(0, 1, 0))
    hole = Part.makeCylinder(r1 - 15.0, 4.0, V(430.0, CHAIN_Y - 2.0, 272.0), V(0, 1, 0))
    add("chainring", ring.cut(hole), "#C7CDD4")
    add("chainring_hub",
        Part.makeCylinder(32.0, 3.0, V(430.0, CHAIN_Y - 1.5, 272.0), V(0, 1, 0)), "#C7CDD4")
    # spider boss bridges the ring to the crank arm, so the drive side is one chain
    add("chainring_boss", ycyl(430.0, 272.0, CHAIN_Y - 2.0, CRANK_Y, 17.0), "#C7CDD4")
    for k in range(5):
        blade = Part.makeBox(58.0, 3.0, 15.0,
                             V(430.0 + 31.0, CHAIN_Y - 1.5, 272.0 - 7.5))
        blade.rotate(V(430.0, CHAIN_Y, 272.0), V(0, 1, 0), k * 72.0)
        add("spider", blade, "#C7CDD4")
    for k in range(50):
        a = 2.0 * math.pi * k / 50.0
        px, pz = 430.0 + (r1 + 2.0) * math.cos(a), 272.0 + (r1 + 2.0) * math.sin(a)
        add("tooth", box(px - 2.8, CHAIN_Y - 1.3, pz - 2.8, 5.6, 2.6, 5.6), "#C7CDD4")
    # cranks + pedals, 170 mm crank arms
    for s, ang in ((+1, -25.0), (-1, 155.0)):
        cx = 430.0 + CRANK_LEN * math.cos(math.radians(ang))
        cz = 272.0 + CRANK_LEN * math.sin(math.radians(ang))
        tag = "R" if s > 0 else "L"
        add("crank_" + tag, cyl((430.0, s * CRANK_Y, 272.0), (cx, s * CRANK_Y, cz), 7.0), "#3B4148")
        add("pedal_axle_" + tag, cyl((cx, s * CRANK_Y, cz), (cx, s * (CRANK_Y + 48.0), cz), 4.0),
            "#8A929B")
        y0 = (CRANK_Y + 7.0) if s > 0 else -(CRANK_Y + 62.0)
        add("pedal_" + tag, box(cx - 37.5, y0, cz - 6.5, 75, 55, 13), "#1F2328")
    # cassette: 6 cogs, packed inboard of the dropout so nothing pierces the frame
    for i, rr in enumerate([45.0, 38.0, 31.0, 24.0, 17.0, 11.0]):
        add("cog", Part.makeCylinder(rr, 3.4, V(0.0, 38.0 + i * 3.6, 346.0), V(0, 1, 0)),
            "#C7CDD4")
    # chain: tangent runs + wrap rings, all on CHAIN_Y
    t = belt_tangent(C1, r1, C2, r2)
    upper = max(t, key=lambda s: 0.5 * (s[0][1] + s[1][1]))
    lower = min(t, key=lambda s: 0.5 * (s[0][1] + s[1][1]))
    add("chain_up", cyl((upper[0][0], CHAIN_Y, upper[0][1]),
                        (upper[1][0], CHAIN_Y, upper[1][1]), 3.4), "#7E858D")
    add("chain_lo", cyl((lower[0][0], CHAIN_Y, lower[0][1]),
                        (lower[1][0], CHAIN_Y, lower[1][1]), 3.4), "#7E858D")
    add("chain_ring", Part.makeTorus(r1, 3.4, V(430.0, CHAIN_Y, 272.0), V(0, 1, 0)),
        "#7E858D")
    add("chain_cog", Part.makeTorus(r2, 3.4, V(0.0, CHAIN_Y, 346.0), V(0, 1, 0)),
        "#7E858D")

# ---------------- chain centre-line (closed loop, for the simulation) ----------------
def chain_path(n_arc=36):
    """Closed chain loop, ordered along the direction of travel."""
    c1, r1, c2, r2 = CHAIN["c1"], CHAIN["r1"], CHAIN["c2"], CHAIN["r2"]
    t = belt_tangent(c1, r1, c2, r2)
    ring_up, cog_up = max(t, key=lambda s: 0.5 * (s[0][1] + s[1][1]))
    ring_lo, cog_lo = min(t, key=lambda s: 0.5 * (s[0][1] + s[1][1]))
    pts = [cog_up, ring_up]

    def arc(centre, rad, p_from, p_to, n):
        a0 = math.atan2(p_from[1] - centre[1], p_from[0] - centre[0])
        a1 = math.atan2(p_to[1] - centre[1], p_to[0] - centre[0])
        while a1 > a0:            # always sweep clockwise (direction of travel)
            a1 -= 2.0 * math.pi
        for k in range(1, n):
            a = a0 + (a1 - a0) * k / float(n)
            pts.append((centre[0] + rad * math.cos(a), centre[1] + rad * math.sin(a)))
        pts.append(p_to)

    arc(c1, r1, ring_up, ring_lo, n_arc)      # around the chainring, via the front
    pts.append(cog_lo)
    arc(c2, r2, cog_lo, cog_up, n_arc)        # around the cog, via the back
    return pts

# ---------------- disc brakes (non-drive side) ----------------
def build_brakes():
    # front: rotor inboard of the left dropout, caliper clamped on the fork blade
    add("rotor_f", Part.makeCylinder(80.0, 2.0, V(1020.0, -42.0, 346.0), V(0, 1, 0)),
        "#B9C0C8")
    add("rotor_mount_f", Part.makeCylinder(20.0, 12.0, V(1020.0, -42.0, 346.0), V(0, 1, 0)),
        "#8A929B")
    add("caliper_f", box(963.0, -58.0, 398.0, 36, 24, 52), "#2E343B")
    # rear: rotor on the left of the hub, caliper tabbed onto the chainstay
    add("rotor_r", Part.makeCylinder(80.0, 2.0, V(0.0, -42.0, 346.0), V(0, 1, 0)), "#B9C0C8")
    add("rotor_mount_r", Part.makeCylinder(20.0, 12.0, V(0.0, -42.0, 346.0), V(0, 1, 0)),
        "#8A929B")
    add("caliper_r", box(40.0, -58.0, 380.0, 34, 24, 52), "#2E343B")
    add("caliper_tab_r", cyl((57.0, -52.0, 340.0), (57.0, -52.0, 386.0), 7.0), "#C0392B")

# ================= build all =================
build_wheel(0.0, hub_half=30.0, old=84.0)
build_wheel(1020.0, hub_half=30.0, old=50.0)
build_frame()
build_fork()
build_cockpit()
build_saddle()
build_drivetrain()
build_brakes()

compound = Part.makeCompound([sh for _, sh, _ in PARTS])
LOG.append("solids: %d" % len(PARTS))
LOG.append("bbox: %s" % compound.BoundBox)
LOG.append("volume: %.0f mm3" % compound.Volume)
LOG.append("crown: (%.1f, %.1f)  head tube top: (%.1f, %.1f)" %
           (CROWN[0], CROWN[2], HT[0], HT[2]))

import MeshPart

# One document object per part name so the verifier can reopen and check
# named groups (chainring vs chainstay, etc.) instead of one opaque compound.
doc = App.newDocument(job["job_id"])
groups = {}
for name, shp, col in PARTS:
    groups.setdefault(name, []).append(shp)
for name, shapes in groups.items():
    shape = shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)
    add_part(doc, name, shape)

save_outputs(doc, job, OUT)
LOG.append("saved fcstd+step+stl via fc_common (%d named groups)" % len(groups))

# edge polylines for the interactive viewer
polys = []
for name, shp, col in PARTS:
    for e in shp.Edges:
        try:
            if isinstance(e.Curve, (Part.Circle, Part.Ellipse, Part.BSplineCurve)):
                n = 20
            else:
                n = min(12, int(e.Length / 40.0) + 2)
            pts = e.discretize(Number=max(2, n))
            if e.isClosed() and len(pts) > 2:
                pts = list(pts) + [pts[0]]
        except Exception:
            continue
        polys.append([[round(p.x * 2) / 2.0, round(p.y * 2) / 2.0, round(p.z * 2) / 2.0]
                      for p in pts])
wire_path = os.path.join(OUT, "bicycle_wireframe.json")
with open(wire_path, "w") as f:
    json.dump(polys, f, separators=(",", ":"))
LOG.append("wireframe json: %d polylines, %d points" % (len(polys), sum(len(p) for p in polys)))

# coarse shaded mesh for the interactive 3D viewer + motion groups for the sim
WHEEL_PARTS = ("tyre", "rim", "hub", "axle", "flange", "spoke", "rotor")
CRANK_PARTS = ("chainring", "spider", "tooth", "crank_", "bb_spindle")

def motion_group(name, shp):
    """0 static | 1 rear wheel | 2 front wheel | 3 crank set | 4 pedal (translate only)"""
    cx = shp.BoundBox.Center.x
    if name.startswith(WHEEL_PARTS):
        return 1 if cx < 510.0 else 2
    if name.startswith(CRANK_PARTS):
        return 3
    if name.startswith("pedal"):
        return 4
    return 0

palette, meshes = [], []
for name, shp, col in PARTS:
    try:
        m = MeshPart.meshFromShape(Shape=shp, LinearDeflection=3.2,
                                   AngularDeflection=0.85, Relative=False)
    except Exception:
        continue
    if m.CountFacets == 0:
        continue
    if col not in palette:
        palette.append(col)
    ci = palette.index(col)
    v = []
    for p in m.Points:
        v.extend([round(p.x, 1), round(p.y, 1), round(p.z, 1)])
    f = []
    for tri in m.Facets:
        f.extend([tri.PointIndices[0], tri.PointIndices[1], tri.PointIndices[2]])
    entry = {"c": ci, "n": name, "g": motion_group(name, shp), "v": v, "f": f}
    if entry["g"] == 4:
        # initial crank phase: +Y pedal starts at -25 deg, -Y pedal at 155 deg
        entry["ph"] = -25.0 if shp.BoundBox.Center.y > 0 else 155.0
    meshes.append(entry)
mesh_path = os.path.join(OUT, "bicycle_mesh.json")
with open(mesh_path, "w") as fh:
    json.dump({"palette": palette, "parts": meshes,
               "chain": {"y": CHAIN["y"],
                         "pts": [[round(x, 1), round(z, 1)] for x, z in chain_path()]}},
              fh, separators=(",", ":"))
LOG.append("mesh json: %d parts, %d tris, %.0f KB" %
           (len(meshes), sum(len(m["f"]) // 3 for m in meshes),
            os.path.getsize(mesh_path) / 1024.0))

print("BUILD-DONE")
print("\n".join(LOG))
