"""Desk stands for the 2003 Civic gauge cluster: v2 low profile (45 deg) and v3 / v3.1 three-angle (30/45/60 deg).
v3.1 = v3 with the screw holes carried on right through the leg and threaded M3 behind the nut.

    pip install cadquery manifold3d
    python stand_v2_v3.py    -> STL (already in print orientation) + STEP in v2_low_profile/, v3_three_angle/, v3.1_three_angle/

The tab fit is the same as in v1_standard. New here: the M3 nuts drop into slots in the top of the
rear wall and stop exactly behind the screw holes, so nobody has to reach under the stand.
Hardware per leg: 2x M3x16 socket head + 2x M3 nut (v3: per slot in use).

All dimensions in mm. Frames:
  world: X = towards the rear (away from the viewer), Y = across, Z = up, table at Z = 0
  slot:  u = up along the tab from its bottom end, w = out of the tab's front face
Printed lying on the outer side, so +Y (inner side) is up on the printer. v3 and the mini test have no
overhang beyond 45 deg in that position: slots end in a 45 deg peak, screw holes are teardrops.
"""
import math
from pathlib import Path
import cadquery as cq
import manifold3d as m3
import numpy as np

# ---- measured on the cluster (same values as v1_standard) --------------------
TAB_W = 36.6          # overall width (calipers, left tab)
TAB_T = 7.0           # thickness, trim + housing stacked (calipers, left tab)
HOLE_A = 10.0         # inner edge of the white housing tab -> centre of the inner hole (photo + scan)
HOLE_PITCH = 12.1     # inner -> outer hole (calipers + scan)
HOLE_U = 10.0         # tab bottom end -> hole centres (scan)

# ---- fit ---------------------------------------------------------------------
CLR_W = 0.7           # per side, tab width. Loose on purpose: the screws locate the tab
CLR_T = 0.3           # per side, tab thickness
DROP = 0.7            # slot is this much deeper than needed. If the holes sit lower than HOLE_U
                      # says, lift the cluster slightly until the screws go in
SCREW_D = 3.4         # M3 clearance
HEAD_D, HEAD_H = 6.2, 3.2    # M3 socket head is 5.5 x 3.0
NUT_W, NUT_T = 5.9, 2.8      # M3 nut is 5.5 across flats x 2.4
NUT_CORNER = 5.5 / math.sqrt(3)      # nut centre -> corner; sets where the nut comes to rest
RIB_W, RIB_Y = 4.8, 3.5      # notch behind the tab's outer edge: the scan shows a possible rib there
RIB_FLOOR = 1.6              # plastic left between that notch and the table

# ---- slot walls --------------------------------------------------------------
ENGAGE = 18.0         # slot depth. The flat part of the tab is ~23, the lens starts at 27
FLOOR_F = 2.6         # plastic under the screw head
SKIN = 2.0            # plastic between tab and nut   (2.6 + 7.6 + 2.0 + 2.4 nut = 14.6 -> M3x16)
OUTER = 1.2           # plastic behind the nut
SIDE = 3.0            # side walls
CH = 3.5              # chamfer on the top front edge
EDGE = 0.8            # chamfer on the side edges, also hides elephant's foot

GAP = TAB_T + 2 * CLR_T
WF = GAP / 2 + FLOOR_F + HEAD_H            # w of the front wall's outer face
WR = -(GAP / 2 + SKIN + NUT_T + OUTER)     # w of the rear wall's outer face
POCKET_W = TAB_W + 2 * CLR_W
WIDTH = POCKET_W + 2 * SIDE
THREAD_P = 0.5        # v3.1: M3 x 0.5
THREAD_MAJOR = 3.2    # M3 + 0.2 for the printer
THREAD_MINOR = THREAD_MAJOR - 1.0825 * THREAD_P
PEAK_DROP = 0.1       # v3: the nut slot's peak starts this much lower, so its corners still stop the nut turning
PEAK_WALL = 1.8       # v3: plastic left above the 45 deg peak that closes the tab slot
PEAK_INNER = POCKET_W / 2 + GAP / 2 + PEAK_WALL     # v3: Y of the leg's inner side
# legs are modelled with the inner side (towards the cluster's centre) at +Y
HOLES_Y = [TAB_W / 2 - HOLE_A, TAB_W / 2 - HOLE_A - HOLE_PITCH]

# ---- the rest of the leg -----------------------------------------------------
NOSE = 3.0            # height of the blunt front edge
FOOT_TAPER = 12.0     # length over which it narrows down to that
FOOT_END_T = 4.0      # thickness at the rear end


class Slot:
    def __init__(self, angle, x, z, peaked=False, hole_end=None):
        """Tab at `angle` to the table; its bottom end (mid-thickness) at (x, z).
        peaked: no overhang beyond 45 deg when printed on the outer side.
        hole_end: w where the screw clearance hole stops (default: just past the rear wall)."""
        self.angle, self.x, self.z, self.peaked = angle, x, z, peaked
        self.hole_end = WR - 0.6 if hole_end is None else hole_end
        self.c, self.s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        self.plane = cq.Plane(origin=(x, 0, z), xDir=(0, 1, 0), normal=(self.c, 0, self.s))

    def xz(self, u, w):
        return self.x + u * self.c - w * self.s, self.z + u * self.s + w * self.c

    def on_face(self, z, w):
        """Point at height z on the plane w = const."""
        return self.xz((z - self.z - w * self.c) / self.s, w)

    def place(self, wp):
        """Local (y, w, u) -> world."""
        return cq.Workplane(obj=wp.val().moved(cq.Location(self.plane)))

    def block(self, front):
        """Side profile of the slot's walls; `front` = the points leading up to the front face."""
        top = self.xz(ENGAGE, WR)
        return prism(front + [self.xz(ENGAGE - CH, WF), self.xz(ENGAGE, WF - CH), top, (top[0], 0)], PEAK_INNER if self.peaked else WIDTH / 2)

    def cutters(self):
        top = ENGAGE + 1
        rod_ = teardrop if self.peaked else rod
        if self.peaked:
            yield self.place(cq.Workplane("XY", origin=(0, 0, -DROP)).polyline(pocket()).close().extrude(DROP + top))
            yield self.place(cq.Workplane("XY", origin=(0, 0, ENGAGE - 1)).polyline(pocket()).close()
                             .workplane(offset=1.01).polyline(pocket(1.0)).close().loft(ruled=True))
        else:
            yield self.place(yw_box(POCKET_W, -GAP / 2, GAP / 2, -DROP, top))
            lead = (cq.Workplane("XY", origin=(0, 0, ENGAGE - 1)).rect(POCKET_W, GAP)
                    .workplane(offset=1.01).rect(POCKET_W + 2, GAP + 2).loft())
            yield self.place(lead)
        # notch for a possible rib; its 45 deg roof prints without support
        y0, w0 = -POCKET_W / 2, -GAP / 2
        notch = self.place(cq.Workplane("XY", origin=(0, 0, -DROP))
                           .polyline([(y0, w0 + 1), (y0, w0 - RIB_W), (y0 + RIB_Y, w0 - RIB_W),
                                      (y0 + RIB_Y + RIB_W, w0), (y0 + RIB_Y + RIB_W, w0 + 1)]).close().extrude(DROP + top))
        yield notch.intersect(cq.Workplane("XY", origin=(0, 0, RIB_FLOOR)).rect(999, 999).extrude(999))
        for y in HOLES_Y:
            yield self.place(rod_(SCREW_D, y, self.hole_end, WF + 1))
            yield self.place(rod_(HEAD_D, y, GAP / 2 + FLOOR_F, WF + 60))        # head and hex key path
            lo, h = HOLE_U - NUT_CORNER, NUT_W / 2
            v = lo + h * math.tan(math.radians(30))
            w1 = -GAP / 2 - SKIN
            hp = h - PEAK_DROP if self.peaked else h
            vp = lo + hp * math.tan(math.radians(30))
            yield self.place(cq.Workplane("XZ", origin=(0, w1, 0))              # nut slot, V at the bottom
                             .polyline([(y, lo), (y + hp, vp), (y + hp, ENGAGE + 9), (y - h, ENGAGE + 9), (y - h, v)])
                             .close().extrude(NUT_T))
            if self.peaked:                                                    # 45 deg peak on the nut slot
                yield self.place(cq.Workplane("XY", origin=(0, 0, vp))
                                 .polyline([(y + hp - 1, w1), (y + hp, w1), (y + hp + NUT_T / 2, w1 - NUT_T / 2),
                                            (y + hp, w1 - NUT_T), (y + hp - 1, w1 - NUT_T)]).close().extrude(ENGAGE + 9 - vp))


def prism(pts, inner=WIDTH / 2):
    """Side profile, from the outer side at -WIDTH/2 to the inner side."""
    if inner == WIDTH / 2:
        return cq.Workplane("XZ").polyline(pts).close().extrude(inner, both=True)
    return cq.Workplane("XZ", origin=(0, inner, 0)).polyline(pts).close().extrude(inner + WIDTH / 2)


def pocket(grow=0.0, tip_grow=0.0):
    """(y, w) outline of the tab slot, closed at the inner end by a 45 deg peak. Walls moved out by `grow`,
    the peak by `tip_grow`."""
    a, g = POCKET_W / 2, GAP / 2 + grow
    tip = a + GAP / 2 + tip_grow
    return [(-a - grow, -g), (tip - g, -g), (tip, 0), (tip - g, g), (-a - grow, g)]


def yw_box(wy, w0, w1, u0, u1):
    return cq.Workplane("XY").box(wy, w1 - w0, u1 - u0, centered=(True, False, False)).translate((0, w0, u0))


def rod(d, y, w0, w1):
    """Cylinder along w at height HOLE_U (local slot coordinates)."""
    return cq.Workplane("XZ", origin=(0, w1, 0)).center(y, HOLE_U).circle(d / 2).extrude(w1 - w0)


def teardrop(d, y, w0, w1):
    """rod() with a 45 deg point towards +Y."""
    r = d / 2 / math.sqrt(2)
    tip = (cq.Workplane("XZ", origin=(0, w1, 0)).polyline([(y, HOLE_U), (y + r, HOLE_U - r), (y + 2 * r, HOLE_U), (y + r, HOLE_U + r)])
           .close().extrude(w1 - w0))
    return rod(d, y, w0, w1).union(tip)


def edge_at(x, z):
    return cq.selectors.BoxSelector((x - .05, -99, z - .05), (x + .05, 99, z + .05))


def finish(solid, x_full, length, foot_w, slots, texts, side=WIDTH / 2):
    """Full-width side profile -> chamfer, narrow the foot behind x_full (flush with the outer side),
    cut the slots, letter, mirror. side = Y of the inner side."""
    solid = solid.clean().faces("<Y or >Y").edges().chamfer(EDGE)
    i, n = side, foot_w - WIDTH / 2
    solid = solid.cut(cq.Workplane("XY", origin=(0, 0, -1))
                      .polyline([(x_full, i + 1), (x_full, i), (x_full + FOOT_TAPER, n), (length + 1, n), (length + 1, i + 1)])
                      .close().extrude(80))
    for s in slots:
        for c in s.cutters():
            solid = solid.cut(c)
    legs = {}
    for name, inner in (("right", 1), ("left", -1)):
        leg = solid if inner > 0 else solid.mirror("XZ")
        for txt, x, z, size in texts + [("R" if inner > 0 else "L", *LETTER, 6)]:
            pl = cq.Plane(origin=(x, inner * side, z), xDir=(-inner, 0, 0), normal=(0, inner, 0))
            leg = leg.cut(cq.Workplane(pl).text(txt, size, -0.6, kind="bold"))
        legs[name] = (leg, inner)
    return legs


LETTER = (8.0, 4.6)

# ---- v2: one low 45 deg slot -------------------------------------------------
V2_L, V2_FOOT_W = 118.0, 16.0
_z = 6.2              # leaves 3 mm of plastic under the slot
_x = -Slot(45, 0, _z).on_face(NOSE, WF)[0]
V2_SLOTS = [Slot(45, _x, _z)]


def v2():
    s, = V2_SLOTS
    root, top = s.on_face(7.0, WR), s.xz(ENGAGE, WR)
    body = prism([(0, 0), (0, NOSE), s.xz(ENGAGE - CH, WF), s.xz(ENGAGE, WF - CH), top, root, (V2_L, FOOT_END_T), (V2_L, 0)])
    body = body.edges(edge_at(*root)).fillet(2.5)
    return finish(body, top[0], V2_L, V2_FOOT_W, V2_SLOTS, [])


# ---- v3: 60 / 45 / 30 deg from front to rear ----------------------------------
# Heights: the housing hangs over the slots behind the one in use, so the front two sit higher
#          (3 to 5 mm of air between housing and stand in the scan).
# Spacing: just enough to drop nuts in and get a hex key onto the screws of the slot behind.
V3_L, V3_FOOT_W = 175.0, 20.0
V3_SLOTS = [Slot(60, 22.0, 14.5, True), Slot(45, 43.0, 14.0, True), Slot(30, 63.5, 8.0, True)]


def v3(slots=V3_SLOTS):
    a, b, c = slots
    body = a.block([(0, 0), (0, NOSE), a.on_face(14.0, WF)])
    body = body.union(b.block([b.on_face(0, WF)])).union(c.block([c.on_face(0, WF)]))
    top = c.xz(ENGAGE, WR)
    # the foot thins out quickly: at 30 deg the housing's rear edge hangs just above it
    body = body.union(prism([(c.x, 0), (c.x, top[1]), top, (top[0] + 16, 6.2), (V3_L, FOOT_END_T), (V3_L, 0)], PEAK_INNER))
    return finish(body, top[0], V3_L, V3_FOOT_W, slots, [(str(s.angle), *s.xz(ENGAGE / 2, 0), 6) for s in slots],
                  PEAK_INNER)


# ---- v3.1: v3 with threaded holes right through -------------------------------
NUT_BACK = -(GAP / 2 + SKIN + NUT_T)       # w of the nut slot's rear face; the thread starts here
V31_SLOTS = [Slot(s.angle, s.x, s.z, True, NUT_BACK) for s in V3_SLOTS]


def exit_w(s):
    """w where the screw axis comes out of the leg's underside."""
    return -(s.z + HOLE_U * s.s) / s.c


def v31():
    """Solids with smooth core holes (for STEP); threaded() cuts the thread into the mesh."""
    legs = v3(V31_SLOTS)
    for name, (leg, inner) in legs.items():
        for s in V31_SLOTS:
            for y in HOLES_Y:
                c = s.place(teardrop(THREAD_MINOR, y, exit_w(s) - 4, NUT_BACK + 0.01))
                leg = leg.cut(c if inner > 0 else c.mirror("XZ"))
        legs[name] = (leg, inner)
    return legs


def to_manifold(wp, tol=0.02, ang=0.1):
    v, f = wp.val().tessellate(tol, ang)
    v, idx = np.unique(np.round([p.toTuple() for p in v], 6), axis=0, return_inverse=True)
    f = idx.reshape(-1)[np.array(f)]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
    m = m3.Manifold(m3.Mesh64(v, f.astype(np.uint64)))
    assert m.status() == m3.Error.NoError and m.volume() > 0, m.status()
    return m


def thread(length, major, minor, n=28, hand=1):
    """Solid M3 thread shape along +Z from z = 0 (60 deg flanks); hand = 1 is right-handed."""
    p, r0, r1 = THREAD_P, minor / 2, major / 2
    z0 = np.array([0, p / 8, p / 8 + 5 * p / 16, 3 * p / 4])          # crest flat p/8, flank, root flat p/4, flank
    r = np.array([r1, r1, r0, r0])
    turns = math.ceil(length / p) + 4
    zj, rj = np.concatenate([z0 + p * k for k in range(turns)]) - 2 * p, np.tile(r, turns)
    m = len(zj) - 4                                                   # rows; column n is column 0 one pitch on
    a = 2 * math.pi * np.arange(n) / n
    pts = [(rj[j] * math.cos(t), rj[j] * math.sin(t), zj[j] + p * i / n) for i, t in enumerate(a) for j in range(m + 4)]
    vid = lambda i, j: i * (m + 4) + j if i < n else j + 4
    f = []
    for i in range(n):
        for j in range(m - 1):
            q = vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)
            f += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    lo = [vid(i, 0) for i in range(n)] + [vid(0, j) for j in (4, 3, 2, 1)]
    hi = [vid(i, m - 1) for i in range(n)] + [vid(0, m - 1 + j) for j in (4, 3, 2, 1)]
    c0, c1 = len(pts), len(pts) + 1
    pts += [(0, 0, zj[0] - 0.2), (0, 0, zj[m + 3] + 0.2)]
    f += [(c0, b, a_) for a_, b in zip(lo, lo[1:] + lo[:1])] + [(c1, a_, b) for a_, b in zip(hi, hi[1:] + hi[:1])]
    pts, f = np.array(pts, float), np.array(f)
    used, idx = np.unique(f, return_inverse=True)
    pts, f = pts[used], idx.reshape(f.shape)
    if hand < 0:
        pts, f = pts * [1, -1, 1], f[:, ::-1]
    t = m3.Manifold(m3.Mesh64(pts, f.astype(np.uint64)))
    assert t.status() == m3.Error.NoError and t.volume() > 0, (t.status(), t.volume())
    return t ^ m3.Manifold.cylinder(length, 5)


def along_hole(shape, s, y, inner):
    """Put a shape made along +Z at the start of a thread; its +X points to the leg's inner side.
    Rotation only, never mirrored: threads stay right-handed on both legs."""
    x, z = s.xz(HOLE_U, NUT_BACK)
    d, u = np.array([s.s, 0, -s.c]), np.array([0, inner, 0])
    return shape.transform(np.column_stack([u, np.cross(d, u), d, [x, inner * y, z]]))


def threaded(name):
    """Mesh of the leg with real threads, cut from the leg without core holes (no coinciding surfaces)."""
    leg, inner = v3(V31_SLOTS)[name]
    m = to_manifold(leg)
    q, k = THREAD_MAJOR * 1.02 / 2 / math.sqrt(2), THREAD_MAJOR * 1.02 / 2 * math.sqrt(2)
    for s in V31_SLOTS:
        n = NUT_BACK - exit_w(s) + 4
        tip = m3.Manifold.extrude(m3.CrossSection([[(0, 0), (q, -q), (k, 0), (q, q)]]), n)      # 45 deg peak, no thread
        cut = (thread(n, THREAD_MAJOR, THREAD_MINOR) + tip).translate((0, 0, -0.02))     # starts just inside the nut slot
        for y in HOLES_Y:
            m -= along_hole(cut, s, y, inner)
    return m.simplify(0.004)


def printable_mesh(m, inner):
    m = m.rotate((90 * inner, 0, 0))
    x0, y0, z0, x1, y1, _ = m.bounding_box()
    return m.translate((-(x0 + x1) / 2, -(y0 + y1) / 2, -z0))


def write_stl(m, path):
    me = m.to_mesh64()
    v, idx = np.unique(np.asarray(me.vert_properties)[:, :3].astype("<f4"), axis=0, return_inverse=True)
    f = idx.reshape(-1)[np.asarray(me.tri_verts).astype(np.int64)]
    t = v[f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, t
    Path(path).write_bytes(b"M3 threaded leg".ljust(80) + np.uint32(len(t)).tobytes() + rec.tobytes())


def printable(part, inner):
    """Lay the part on its outer side: no supports, layers run along the walls and the foot."""
    p = part.rotate((0, 0, 0), (1, 0, 0), 90 * inner)
    bb = p.val().BoundingBox()
    return p.translate((-bb.center.x, -bb.center.y, -bb.zmin))


def fit_test(leg):
    """Only the v2 slot with its holes and nut slots. For v3 see mini_test()."""
    s, = V2_SLOTS
    return leg.intersect(s.place(yw_box(WIDTH + 2, WR, WF, -DROP - 3, ENGAGE + 1)))


def mini_test(wall=2.0):
    """Lightest test of the v3 slot: `wall` thin shell, full thickness only around screw heads, nuts and rib notch.
    Cut with the same cutters as the leg. Returned in slot coordinates (y, w, u), inner side at +Y."""
    s = V3_SLOTS[-1]      # 30 deg: its rib notch is the tightest of the three
    f, r, i, g = GAP / 2 + wall, -GAP / 2 - wall, POCKET_W / 2 + wall, GAP / 2
    y0, y1 = HOLES_Y[1] - 4.5, HOLES_Y[0] + 5.8

    def slab(pts, u0, u1):          # (y, w) outline between two heights
        return cq.Workplane("XY", origin=(0, 0, u0)).polyline(pts).close().extrude(u1 - u0)

    # printed standing on the outer side (-Y down), so everything that sticks out starts with a 45 deg ramp
    bottom, lo, hi = -DROP - wall, HOLE_U - 4.6, HOLE_U + 4.6
    body = slab([(-i, r)] + pocket(wall, wall * math.sqrt(2))[1:4] + [(-i, f)], bottom, ENGAGE)
    body = body.union(slab([(y0 - (WF - f), f), (y0, WF), (y1, WF), (y1, f), (y1, 0), (y0, 0)], lo, hi))
    body = body.union(slab([(y0 - (r - WR), r), (y0, WR), (y1, WR), (y1, r), (y1, 0), (y0, 0)], lo, hi))
    k = -POCKET_W / 2 + RIB_Y + 1.7
    body = body.union(slab([(-i, 0), (-i, WR), (k - OUTER, WR), (k - OUTER + r - WR, r), (k - OUTER + r - WR, 0)], bottom, ENGAGE))
    for c in s.cutters():
        body = body.cut(cq.Workplane(obj=c.val().moved(cq.Location(s.plane).inverse)))
    # the tab only needs to land on the two ends of the floor
    return body.cut(slab([(-11, -g), (11, -g), (11 + g, 0), (11, g), (-11, g)], bottom - 1, 0))


VERSIONS = {"v2_low_profile": (v2, V2_SLOTS), "v3_three_angle": (v3, V3_SLOTS),
            "v3.1_three_angle": (v31, V31_SLOTS)}

if __name__ == "__main__":
    here = Path(__file__).parent
    fine = dict(tolerance=0.02, angularTolerance=0.1)
    tests = {n: printable(fit_test(leg), i) for n, (leg, i) in v2().items()}
    for version, (make, slots) in VERSIONS.items():
        out = here / version
        out.mkdir(exist_ok=True)
        for name, (leg, inner) in make().items():
            cq.exporters.export(leg, str(out / f"leg_{name}.step"))
            if make is v31:
                write_stl(printable_mesh(threaded(name), inner), out / f"leg_{name}.stl")
            else:
                cq.exporters.export(printable(leg, inner), str(out / f"leg_{name}.stl"), **fine)
            if version == "v2_low_profile":
                cq.exporters.export(tests[name], str(out / f"fit_test_{name}.stl"), **fine)
            bb = leg.val().BoundingBox()
            print(f"{version} {name}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, {leg.val().Volume()/1000:.1f} cm3, "
                  f"valid={leg.val().isValid()}, solids={leg.solids().size()}")
    mini = mini_test()
    for name, inner in (("right", 1), ("left", -1)):
        part = (mini if inner > 0 else mini.mirror("YZ")).rotate((0, 0, 0), (0, 1, 0), -90 * inner)     # outer side down
        part = part.translate((0, 0, -part.val().BoundingBox().zmin))
        cq.exporters.export(part, str(here / "v3_three_angle" / f"mini_test_{name}.stl"), **fine)
    print(f"slot {POCKET_W:.1f} x {GAP:.1f} x {ENGAGE:.0f}; screw stack {FLOOR_F + GAP + SKIN + 2.4:.1f} -> M3x16; "
          f"fit test {tests['left'].val().Volume()/1000:.1f} cm3, mini test {mini.val().Volume()/1000:.1f} cm3")
