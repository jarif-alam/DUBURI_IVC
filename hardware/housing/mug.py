#!/usr/bin/env python3
"""DUBURI IVC - full-PETG exciter housing: a mug and a twist-on lid.

Two printed parts. The bottom of the mug is the vibrating face. The lid screws on
like a jar lid. The thread only pulls; the water is stopped by a flat rubber ring
cut from an old tyre tube, which a narrow bead on the mouth of the mug bites into.

    pip install cadquery
    python3 mug.py                # writes mug/step and mug/stl, prints the checks

All sizes in mm. In the assembly z = 0 is the top of the bead, the vibrating face
is at the +Z end and the lid is below.
"""
import math
import multiprocessing
import os
import cadquery as cq
import housing as H

# ---------------------------------------------------------------- mug
FACE_T, DEPTH = 6.0, 60.0               # vibrating face, inside depth
OD, BORE = 90.0, 66.0
CORNER_IN = 3.0                         # inside rounding between face and wall
RIM_ID, RIM_W, RIM_H = 35.0, 2.0, 1.5   # low rim that centres and locks the exciter foot

# ---------------------------------------------------------------- seal
BEAD_R, BEAD_W, BEAD_H = 39.0, 1.2, 1.2     # bead on the mouth, sanded flat on glass
GSK_T = 2.0                             # car or motorcycle tube, 1.5 to 2.5 will do
GSK_SQ = 0.12                           # drawn squeezed by this much; 10 to 15 % is the aim
GSK_ID, GSK_OD = 69.0, 87.0
SEAT_ID, SEAT_OD, SEAT_D = 68.0, 88.0, 1.0  # shallow seat in the lid

# ---------------------------------------------------------------- thread
STARTS, PITCH = 2, 6.0                  # pitch = distance between neighbouring ridges
LEAD = STARTS * PITCH                   # the lid moves this much per full turn
TH_H, TH_CREST = 1.8, 1.2               # ridge height and flat top; both sides slope 45 deg
TH_Z0, TH_Z1 = 3.0, 17.0                # threaded length on the mug
CLR_R = 0.50                            # gap at crest and root, per side
CLR_A = 0.65                            # gap along the axis on each side of a ridge
PRINT_ERR = 0.2                         # each part may come out this much too fat all over

# ---------------------------------------------------------------- lid
LID_OD, LID_T = 107.0, 6.0
SKIRT_TOP = 16.0

# ---------------------------------------------------------------- wires
# Two 18 AWG wires, each through its own hole, set in epoxy. The epoxy fills a cone
# outside and a cup inside, so neither water pressure nor a pull can move it.
WIRE_D = 2.8                            # thickest 18 AWG hook-up wire with its insulation
WIRE_HOLE, WIRE_GAP = 3.2, 12.0         # hole, and distance between the two holes
CONE_D = 8.0                            # wide end of the 45 degree cone on the outside
CUP_ID, CUP_WALL, CUP_H = 20.0, 2.0, 7.0  # epoxy cup, height above the lid's inner face
CUP_FLOOR = 4.5                         # plastic left under the cup

CUP_L = BEAD_H + DEPTH + FACE_T
LID_FACE = -(GSK_T * (1 - GSK_SQ)) + SEAT_D  # z of the lid's inner face when closed


def disc(d, z0, z1):
    return cq.Workplane("XY", origin=(0, 0, z0)).circle(d / 2).extrude(z1 - z0)


def tube(d_out, d_in, z0, z1):
    return cq.Workplane("XY", origin=(0, 0, z0)).circle(d_out / 2).circle(d_in / 2).extrude(z1 - z0)


def spin(pts):
    """Solid of revolution about Z from (r, z) points."""
    return cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0), (0, 1))


def ridges(grow_r=0.0, grow_a=0.0):
    """The helical ridges, right-handed. grow_* makes the bigger tool that cuts the lid."""
    ro, top = OD / 2, OD / 2 + TH_H + grow_r
    sink = 0.6                                              # overlap with the wall below
    half = lambda r: TH_CREST / 2 + (OD / 2 + TH_H - r) + grow_a
    a = -PITCH * 2                                          # same start for mug and lid, so they mesh
    turns = (SKIRT_TOP + 6 * PITCH) / LEAD
    prof = [(ro - sink, a - half(ro - sink)), (top, a - half(top)), (top, a + half(top)), (ro - sink, a + half(ro - sink))]
    path = cq.Workplane(obj=cq.Wire.makeHelix(LEAD, LEAD * turns, ro, cq.Vector(0, 0, a)))
    one = cq.Workplane("XZ").polyline(prof).close().sweep(path, isFrenet=True)
    return [one.rotate((0, 0, 0), (0, 0, 1), 360 / STARTS * i) for i in range(STARTS)]


def make_mug():
    """Drawn mouth down; turned over for printing."""
    c = disc(OD, BEAD_H, CUP_L)
    c = c.cut(disc(BORE, -1, BEAD_H + DEPTH).faces(">Z").edges().fillet(CORNER_IN))
    c = c.union(tube(2 * BEAD_R + BEAD_W, 2 * BEAD_R - BEAD_W, 0, BEAD_H + 0.5))
    c = c.union(tube(RIM_ID + 2 * RIM_W, RIM_ID, BEAD_H + DEPTH - RIM_H, BEAD_H + DEPTH + 0.5))
    # ridges, with 45 degree run-in and run-out
    ro, rt = OD / 2, OD / 2 + TH_H
    keep = spin([(ro - 2, TH_Z0), (ro, TH_Z0), (rt + 0.01, TH_Z0 + TH_H), (rt + 0.01, TH_Z1 - TH_H), (ro, TH_Z1), (ro - 2, TH_Z1)])
    for t in ridges():
        c = c.union(t.intersect(keep))
    return c


def make_lid():
    """Drawn closed. The outer face is the print bed."""
    f = LID_FACE
    b = disc(LID_OD, f - LID_T, SKIRT_TOP).faces("<Z").edges().chamfer(1.0)
    b = b.cut(disc(OD + 2 * CLR_R, f, SKIRT_TOP + 1))
    b = b.cut(tube(SEAT_OD, SEAT_ID, f - SEAT_D, f + 1))
    r0, r1 = OD / 2 + CLR_R, OD / 2 + TH_H + CLR_R
    # 45 degree mouth so the first ridge finds its groove
    b = b.cut(spin([(r0 - 1, SKIRT_TOP - (r1 - r0) - 1), (r1 + 1, SKIRT_TOP + 1), (r0 - 1, SKIRT_TOP + 1)]))
    stop = spin([(r0 - 3, 1.0), (r0, 1.0), (r1 + 1, 2.0 + r1 - r0), (r1 + 1, SKIRT_TOP + 1), (r0 - 3, SKIRT_TOP + 1)])
    for t in ridges(CLR_R, CLR_A):
        before = b.val().Volume()
        b = b.cut(t.intersect(stop))
        assert before - b.val().Volume() > 500, "the CAD kernel did not cut the groove"
    b = b.cut(cq.Workplane("XY", origin=(0, 0, f - LID_T - 1)).polarArray(LID_OD / 2 + 5 - 1.5, 10, 360, 18)
              .circle(5).extrude(LID_T + SKIRT_TOP - f + 2))
    out = f - LID_T
    b = b.union(disc(CUP_ID + 2 * CUP_WALL, f - 0.5, f + CUP_H)).cut(disc(CUP_ID, out + CUP_FLOOR, f + CUP_H + 1))
    w, c = WIRE_HOLE / 2, CONE_D / 2
    drill = spin([(0, out - 1), (c + 1, out - 1), (w, out + c - w), (w, f + 1), (0, f + 1)])
    for x in (-WIRE_GAP / 2, WIRE_GAP / 2):
        b = b.cut(drill.translate((x, 0, 0)))
    return b


def make_gasket(t=None):
    """Drawn squeezed: flat ring as thick as it is under the bead."""
    return tube(GSK_OD, GSK_ID, 0, GSK_T * (1 - GSK_SQ) if t is None else t)


MUG, LID, GASKET = make_mug(), make_lid(), make_gasket()
TEMPLATE = make_gasket(4.0)             # draw round it to cut the rubber; with sandpaper on it, it flattens the seat
NECK = MUG.intersect(tube(OD + 10, OD - 10, -1, TH_Z1 + 1))   # thin test ring: thread only


def assembly(explode=0.0):
    e = explode
    a = cq.Assembly(name="duburi_exciter_mug")
    H._add(a, MUG, "mug_PETG", 100 * e, "petg")
    H._add(a, H.EXCITER, "exciter_bought_part", BEAD_H + DEPTH - H.EXC_BODY_H - H.EXC_FOOT_H + 35 * e, "exc")
    H._add(a, GASKET, "gasket_tyre_tube_rubber", -GSK_T * (1 - GSK_SQ) + 25 * e, "rubber")
    H._add(a, LID, "lid_PETG", -15 * e, "petg2")
    return a


def screw(shape, down):
    """Unscrew: `down` mm along the axis with the turn that goes with it (right-handed)."""
    return shape.rotate((0, 0, 0), (0, 0, 1), -360 * down / LEAD).translate((0, 0, -down))


def _measure(job):
    """One position of the lid; run in parallel because it is slow.

    "screw": closest distance between mug and lid with the lid unscrewed by d mm.
    "shift": shared volume with the lid pushed straight by the vector d."""
    kind, d = job
    if kind == "screw":
        return MUG.val().distance(screw(LID, d).val())
    return MUG.val().intersect(LID.translate(d).val()).Volume()


def checks():
    t = H.t
    m = MUG.val()
    print("Mug version (all PETG, twist-on lid, tyre-tube gasket)")
    for n, p in (("mug", MUG), ("lid", LID), ("test ring", NECK)):
        t(f"{n} is one valid solid", p.val().isValid() and p.solids().size() == 1, f"{p.val().Volume()/1000:.0f} cm3")
    H.check_overlap(assembly())
    s = CLR_R - 0.15
    turns = (0, 0.3, 1, 3, 5, 7, 9, 11, 13)
    jobs = [("screw", d) for d in turns] \
        + [("shift", v) for v in ((s, 0, 0), (0, s, 0), (0, 0, -1.0), (0, 0, -CLR_A - 0.01))]
    with multiprocessing.get_context("spawn").Pool(min(4, os.cpu_count() or 1)) as pool:
        v = pool.map(_measure, jobs, chunksize=1)
    gap, v = min(v[:len(turns)]), v[len(turns):]
    t("lid screws on all the way without touching", gap > 0, f"never closer than {gap:.2f} mm, 0 to {turns[-1]} mm open")
    t(f"still screws on if both parts are {PRINT_ERR} mm too fat all over", gap > 2 * PRINT_ERR + 0.03, f"{gap-2*PRINT_ERR:.2f} mm left")
    t(f"still turns {s:.2f} mm off centre", max(v[:2]) < 1e-3, "no touch")
    t("cannot be pulled straight off", v[2] > 20, f"{v[2]:.0f} mm3 of plastic in the way at 1 mm")
    t("ridges carry the load", v[3] / 0.01 > 300, f"{v[3]/0.01:.0f} mm2 of ridge in contact (seen along the axis)")
    t("ridges still catch if both parts are too thin", TH_H - CLR_R - 2 * PRINT_ERR >= 0.8,
      f"{TH_H-CLR_R:.1f} mm overlap, {TH_H-CLR_R-2*PRINT_ERR:.1f} mm at worst")
    for g in (1.5, GSK_T, 2.5):
        z = -g * (1 - GSK_SQ) + SEAT_D                  # lid face when this rubber is squeezed
        t(f"{g} mm rubber: lid face clear of the mouth", BEAD_H - z > g * 0.3, f"{BEAD_H-z:.2f} mm left to tighten")
        eng = min(TH_Z1, SKIRT_TOP + z - LID_FACE) - TH_Z0
        t(f"{g} mm rubber: thread engaged", eng > 9, f"{eng:.1f} mm")
        print(f"       turn after the rubber is touched: {0.10*g/LEAD*360:.0f} to {0.15*g/LEAD*360:.0f} degrees")
    t("bead lands on the rubber", GSK_ID / 2 + 2 < BEAD_R - BEAD_W / 2 and GSK_OD / 2 - 2 > BEAD_R + BEAD_W / 2,
      f"{BEAD_R-BEAD_W/2-GSK_ID/2:.1f} mm inside, {GSK_OD/2-BEAD_R-BEAD_W/2:.1f} mm outside")
    wall = LID_OD / 2 - 1.5 - (OD / 2 + TH_H + CLR_R)
    t("lid wall behind the grooves", wall > 4, f"{wall:.1f} mm")
    t("foot fits inside the rim", 0.5 <= RIM_ID - H.EXC_FOOT_D <= 1.5, f"{RIM_ID-H.EXC_FOOT_D:.1f} mm play")
    t("space beside a 50 mm exciter", (BORE - H.EXC_BODY_D) / 2 > 5, f"{(BORE-H.EXC_BODY_D)/2:.0f} mm")
    t("free space behind exciter", DEPTH - H.EXC_BODY_H - H.EXC_FOOT_H > 15, f"{DEPTH-H.EXC_BODY_H-H.EXC_FOOT_H:.0f} mm")
    t("18 AWG wire fits even if the hole prints small", WIRE_HOLE - 2 * PRINT_ERR >= WIRE_D - 1e-9,
      f"{WIRE_HOLE} mm hole, {WIRE_HOLE-2*PRINT_ERR:.1f} mm at worst, wire up to {WIRE_D} mm")
    t("plastic between the two cones", WIRE_GAP - CONE_D >= 3, f"{WIRE_GAP-CONE_D:.0f} mm")
    t("both holes inside the epoxy cup", CUP_ID / 2 - WIRE_GAP / 2 - WIRE_HOLE / 2 > 2, f"{CUP_ID/2-WIRE_GAP/2-WIRE_HOLE/2:.1f} mm of epoxy round the wires")
    room = BEAD_H + DEPTH - H.EXC_BODY_H - H.EXC_FOOT_H - LID_FACE - CUP_H
    t("cup stays clear of the exciter", room > 10, f"{room:.0f} mm left for the wires")
    print(f"       epoxy: {LID_T-CUP_FLOOR+CUP_H:.1f} mm deep, about {math.pi*(CUP_ID/2)**2*(LID_T-CUP_FLOOR+CUP_H)/1000:.1f} ml")
    q = 1000 * 9.81 * 5 / 1e6
    pl = lambda a, h: 3 * 3.38 / 8 * q * (a / h) ** 2
    t("stress at 5 m, face and lid", max(pl(BORE / 2, FACE_T), pl(BEAD_R, LID_T - SEAT_D)) < 9,
      f"{pl(BORE/2, FACE_T):.1f} and {pl(BEAD_R, LID_T-SEAT_D):.1f} MPa, PETG breaks near 45")
    # rubber: 3 MPa, 1.95 to 3.25 times stiffer because the bead is narrow and the ring is wide (estimate)
    A, rm = math.pi * BEAD_R ** 2, OD / 2 + TH_H / 2
    F = [2 * math.pi * BEAD_R * BEAD_W * 3.0 * GSK_SQ * k for k in (1.95, 3.25)]
    slope = LEAD / (2 * math.pi * rm)
    T = lambda f, mu: f * (rm * (slope + mu / math.cos(math.pi / 4)) + mu * BEAD_R) / 1000
    t("does not unscrew by itself", 0.12 / math.cos(math.pi / 4) > 2 * slope, f"slope {slope:.3f}, friction {0.12/math.cos(math.pi/4):.2f} even when greased")
    t("can be closed by hand when greased", T(F[1], 0.12) < 6, f"about {T(F[0],0.12):.0f} to {T(F[1],0.12):.0f} N m for {F[0]:.0f} to {F[1]:.0f} N on the bead; dry {T(F[0],0.25):.0f} to {T(F[1],0.25):.0f} N m")
    print(f"  water presses the lid on: {q*A:.0f} N at 5 m, {q*A/5:.0f} N at 1 m")
    petg = (m.Volume() + LID.val().Volume()) / 1000 * 1.27
    out = m.Volume() + LID.val().Volume() + math.pi * (BORE / 2) ** 2 * DEPTH
    print(f"  PETG {petg:.0f} g + exciter ~150 g; pushes away {out/1000:.0f} g -> lifts with about {out/1000-petg-150:+.0f} g")
    print("ALL OK" if H.OK else "SOMETHING FAILED")
    return H.OK


def export():
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mug")
    for s in ("step", "stl"):
        os.makedirs(os.path.join(d, s), exist_ok=True)
    assembly().export(os.path.join(d, "step", "00_assembly.step"))
    turn = lambda p, h: p.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, h))
    parts = (("01_mug", turn(MUG, CUP_L)), ("02_lid", LID.translate((0, 0, LID_T - LID_FACE))),
             ("03_test_ring", turn(NECK, TH_Z1 + 1)), ("04_gasket_template", TEMPLATE))
    for n, p in parts:
        cq.exporters.export(p, os.path.join(d, "step", n + ".step"))
        cq.exporters.export(p, os.path.join(d, "stl", n + ".stl"), tolerance=0.02, angularTolerance=0.08)


if __name__ == "__main__":
    good = checks()
    export()
    raise SystemExit(0 if good else 1)
