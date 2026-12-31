"""Desk stand for the 2003 Civic gauge cluster: two legs, M3 socket heads + nuts, PLA.

    pip install cadquery
    python cluster_stand.py        -> STL (already in print orientation) + STEP next to this file

All dimensions in mm. Frames:
  world: X = towards the rear (away from the viewer), Y = viewer's left, Z = up, table at Z = 0
  tab:   u = up along the tab from its bottom end, w = out of the tab's front face
"""
import math
from pathlib import Path
import cadquery as cq

# ---- measured on the cluster -------------------------------------------------
TAB_W = 36.6          # overall width (calipers)
TAB_T = 7.0           # thickness, trim + housing stacked (calipers)
HOLE_A = 10.0         # inner edge of the white housing tab -> centre of the inner hole (photo + scan)
HOLE_PITCH = 12.1     # inner -> outer hole (calipers + scan)
HOLE_U = 10.0         # tab bottom end -> hole centres (scan)

# ---- fit ---------------------------------------------------------------------
CLR_W = 0.7           # per side, tab width. Loose on purpose: the screws locate the tab sideways
CLR_T = 0.3           # per side, tab thickness
SLOT_ADJ = 1.0        # screw slots run +/- this along u, absorbs error in HOLE_U
SCREW_D = 3.4         # M3 clearance
HEAD_D, HEAD_H = 6.2, 3.4    # M3 socket head is 5.5 x 3.0
NUT_AF, NUT_H = 5.7, 2.8     # M3 nut is 5.5 x 2.4

# ---- stand -------------------------------------------------------------------
TAB_ANGLE = 45.0      # tab to table. The dial face is ~14 deg steeper than the tabs
TAB_END_Z = 32.0      # height of the tab's bottom end (mid-thickness) above the table
ENGAGE = 20.0         # slot depth. The flat part of the tab is ~23, the lens starts at 27
FLOOR_F, FLOOR_R = 3.0, 2.8  # plastic left under screw head / nut (sized for M3x16)
SIDE = 4.0            # side walls of the slot
FOOT_L, FOOT_T = 160.0, 8.0
NOSE = 6.0            # height of the blunt front edge
FILLET_IN = 14.0      # arm-to-foot inner corner
EDGE = 1.0            # chamfer on the side edges, also hides elephant's foot

GAP = TAB_T + 2 * CLR_T
WALL_F, WALL_R = FLOOR_F + HEAD_H, FLOOR_R + NUT_H
POCKET_W = TAB_W + 2 * CLR_W
WIDTH = POCKET_W + 2 * SIDE

_a = math.radians(TAB_ANGLE)
U = (math.cos(_a), math.sin(_a))       # (X, Z) up along the tab
W = (-math.sin(_a), math.cos(_a))      # (X, Z) out of the front face
# front face of the arm starts at the top of the nose, x = 0
_wf = GAP / 2 + WALL_F
_uf = (NOSE - TAB_END_Z - _wf * W[1]) / U[1]
TAB_X = -(_uf * U[0] + _wf * W[0])     # X of the tab's bottom end


def xz(u, w):
    return (TAB_X + u * U[0] + w * W[0], TAB_END_Z + u * U[1] + w * W[1])


def tab_plane(w):
    """Sketch plane parallel to the tab at height w; local x = Y (inwards), local y = u."""
    x, z = xz(0, w)
    return cq.Plane(origin=(x, 0, z), xDir=(0, 1, 0), normal=(-W[0], 0, -W[1]))


def slot_hole(shape, w, depth, d):
    """Cut through or into the part from height w towards -w, elongated along the tab."""
    for y in HOLES_Y:
        wp = cq.Workplane(tab_plane(w)).center(y, HOLE_U * _sy)
        if shape == "round":
            c = wp.slot2D(d + 2 * SLOT_ADJ, d, 90).extrude(depth)
        else:                          # hexagon with flats facing +/-Y so the nut cannot spin
            r, h = d / math.sqrt(3), d / 2
            s = SLOT_ADJ
            c = wp.polyline([(0, r + s), (h, r / 2 + s), (h, -r / 2 - s),
                             (0, -r - s), (-h, -r / 2 - s), (-h, r / 2 + s)]).close().extrude(depth)
        yield c


# inner edge of the tab at +Y here; the leg is centred on the tab
HOLES_Y = [TAB_W / 2 - HOLE_A, TAB_W / 2 - HOLE_A - HOLE_PITCH]
# the plane's local y may come out as -u depending on handedness
_yd = tab_plane(0).yDir
_sy = 1 if _yd.x * U[0] + _yd.z * U[1] > 0 else -1


def make_leg():
    """Leg with the inner side of the cluster at +Y (= the viewer's RIGHT leg)."""
    wb = -(GAP / 2 + WALL_R)
    ub = (FOOT_T - TAB_END_Z - wb * W[1]) / U[1]       # rear face of the arm meets the foot
    pts = [(0, 0), (0, NOSE), xz(ENGAGE, _wf), xz(ENGAGE, wb), xz(ub, wb),
           (FOOT_L, FOOT_T), (FOOT_L, 0)]
    leg = (cq.Workplane("XZ").polyline(pts).close().extrude(WIDTH / 2, both=True))
    bx, bz = xz(ub, wb)
    leg = leg.edges(cq.selectors.BoxSelector((bx - .1, -99, bz - .1), (bx + .1, 99, bz + .1))).fillet(FILLET_IN)
    leg = leg.edges(cq.selectors.BoxSelector((FOOT_L - .1, -99, FOOT_T - .1), (FOOT_L + .1, 99, FOOT_T + .1))).fillet(5)
    for u, w, r in ((ENGAGE, _wf, 2.0), (ENGAGE, wb, 2.0)):
        x, z = xz(u, w)
        leg = leg.edges(cq.selectors.BoxSelector((x - .1, -99, z - .1), (x + .1, 99, z + .1))).fillet(r)
    leg = leg.faces("<Y or >Y").edges().chamfer(EDGE)

    # slot for the tab, with a lead-in at the mouth
    x, z = xz(0, 0)
    mouth = cq.Plane(origin=(x, 0, z), xDir=(0, 1, 0), normal=(U[0], 0, U[1]))
    leg = leg.cut(cq.Workplane(mouth).rect(POCKET_W, GAP).extrude(ENGAGE + 5))
    lead = 1.0
    leg = leg.cut(cq.Workplane(mouth).workplane(offset=ENGAGE - lead).rect(POCKET_W, GAP)
                  .workplane(offset=lead + .01).rect(POCKET_W + 2 * lead, GAP + 2 * lead).loft())

    front = _wf
    for c in slot_hole("round", front + 1, 60, SCREW_D):
        # stop the clearance hole behind the arm, clear of the foot
        leg = leg.cut(c.intersect(cq.Workplane(tab_plane(front + 1)).rect(200, 200).extrude(front + 2 - wb)))
    for c in slot_hole("round", front + 1, HEAD_H + 1, HEAD_D):
        leg = leg.cut(c)
    for c in slot_hole("hex", wb + NUT_H, NUT_H + 1, NUT_AF):
        leg = leg.cut(c)
    return leg


def mark(leg, letter, inner):
    """Engrave L / R on the inner side of the foot (faces up while printing)."""
    pl = cq.Plane(origin=(FOOT_L - 24, inner * WIDTH / 2, FOOT_T / 2), xDir=(-inner, 0, 0), normal=(0, inner, 0))
    return leg.cut(cq.Workplane(pl).text(letter, 6, -0.6, kind="bold"))


def printable(part, inner):
    """Lay the part on its outer side: no supports, layers run along the arm."""
    p = part.rotate((0, 0, 0), (1, 0, 0), 90 * inner)
    bb = p.val().BoundingBox()
    return p.translate((-bb.center.x, -bb.center.y, -bb.zmin))


def coupon(leg):
    """Only the slot and its holes, to check the fit before printing the legs."""
    x, z = xz(0, 0)
    pl = cq.Plane(origin=(x, 0, z), xDir=(0, 1, 0), normal=(U[0], 0, U[1]))
    return leg.intersect(cq.Workplane(pl).workplane(offset=-3).rect(200, 60).extrude(60))


right = make_leg()
left = right.mirror("XZ")
LEGS = {"left": (mark(left, "L", -1), -1), "right": (mark(right, "R", 1), 1)}

if __name__ == "__main__":
    out = Path(__file__).parent
    for name, (leg, inner) in LEGS.items():
        cq.exporters.export(leg, str(out / f"leg_{name}.step"))
        cq.exporters.export(printable(leg, inner), str(out / f"leg_{name}.stl"), tolerance=0.02, angularTolerance=0.1)
        c = coupon(leg)
        cq.exporters.export(printable(c, inner), str(out / f"fit_test_{name}.stl"), tolerance=0.02, angularTolerance=0.1)
        bb = leg.val().BoundingBox()
        print(f"{name}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, {leg.val().Volume()/1000:.1f} cm3, "
              f"valid={leg.val().isValid()}, solids={leg.solids().size()}; fit test {c.val().Volume()/1000:.1f} cm3")
    print(f"slot {POCKET_W:.1f} x {GAP:.1f} x {ENGAGE:.0f}; tab end at X={TAB_X:.1f}; "
          f"head seat to nut far side = {FLOOR_F + GAP + FLOOR_R + 2.4:.1f} (M3x16)")
