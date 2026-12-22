#!/usr/bin/env python3
"""DUBURI IVC - full-PETG exciter housing: a mug and a tight push-on lid.

Two printed parts. The bottom of the mug is the vibrating face; the lid is a plug
with two O-rings round it. No screws, no lock: push it in. Under water the
pressure holds the lid shut.

    pip install cadquery
    python3 mug.py                # writes mug/step and mug/stl, prints the checks

All sizes in mm. In the assembly z = 0 is the mouth of the mug, face at the top.
"""
import math
import os
import cadquery as cq
import housing as H

# 6 mm face with a 12 mm wall was the loudest of the shapes tried in vibration_sim.py
FACE_T, DEPTH = 6.0, 70.0               # vibrating face, inside depth
OD, BORE = 90.0, 66.0
CUP_L = FACE_T + DEPTH
CORNER_IN = 3.0                         # inside rounding between face and wall
RIM_ID, RIM_W, RIM_H = 35.0, 2.0, 1.5   # low rim that centres and locks the exciter foot

# seal: 70 x 3 O-ring, two pieces, squeezed between plug and mouth
SEAL_BORE, SEAL_L = 76.0, 20.0          # mouth of the mug, must be smooth
LEAD = 1.5                              # lead-in chamfer at the mouth
PLUG_OD, PLUG_L = SEAL_BORE - 0.7, 17.0
OR_ID, OR_CS = 70.0, 3.0
GRV_D = SEAL_BORE - 4.8                 # 20 % squeeze
GRV_W = 3.6                             # flat bottom; the inner side slopes 45 deg
GRV_Z = (2.6, 9.6)                      # start of each groove above the mouth

LID_OD, LID_T = 98.0, 6.0               # 4 mm lip all round to pull on
POCKET_D, POCKET_FLOOR = 56.0, 5.0      # hollow inside of the lid
GLAND_WALL = 3.5                        # PG7 thread is only about 8 mm long


def disc(d, z0, z1):
    return cq.Workplane("XY", origin=(0, 0, z0)).circle(d / 2).extrude(z1 - z0)


def spin(pts):
    """Solid of revolution about Z from (r, z) points."""
    return cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0), (0, 1))


def make_mug():
    """Drawn mouth down at z = 0; turned over for printing."""
    c = disc(OD, 0, CUP_L)
    c = c.cut(disc(BORE, -1, DEPTH).faces(">Z").edges().fillet(CORNER_IN)).cut(disc(SEAL_BORE, -1, SEAL_L))
    c = c.cut(spin([(0, -1), (SEAL_BORE / 2 + LEAD + 1, -1), (SEAL_BORE / 2, LEAD), (0, LEAD)]))
    return c.union(cq.Workplane("XY", origin=(0, 0, DEPTH - RIM_H)).circle(RIM_ID / 2 + RIM_W)
                   .circle(RIM_ID / 2).extrude(RIM_H + 0.5))


def make_lid():
    """Outer face at z = -LID_T, which is also the print bed."""
    b = disc(LID_OD, -LID_T, 0).edges().chamfer(1.0)
    plug = disc(PLUG_OD, -1, PLUG_L).faces(">Z").edges().chamfer(1.0)
    g = (PLUG_OD - GRV_D) / 2
    for z in GRV_Z:
        a, o = GRV_D / 2, PLUG_OD / 2 + 1
        plug = plug.cut(spin([(a, z), (o, z), (o, z + GRV_W + g + 1), (a, z + GRV_W)]))
    b = b.union(plug)
    b = b.cut(disc(POCKET_D, -LID_T + POCKET_FLOOR, PLUG_L + 1))
    b = b.cut(disc(26.0, -LID_T + GLAND_WALL, PLUG_L + 1))
    return b.cut(disc(H.GLAND_HOLE, -LID_T - 1, PLUG_L + 1))


def make_oring():
    area = math.pi * OR_CS ** 2 / 4 * (OR_ID + OR_CS) / (GRV_D + OR_CS)
    return (cq.Workplane("XY").circle(SEAL_BORE / 2).circle(GRV_D / 2)
            .extrude(area / ((SEAL_BORE - GRV_D) / 2)))


MUG, LID, ORING = make_mug(), make_lid(), make_oring()


def assembly(explode=0.0):
    e = explode
    a = cq.Assembly(name="duburi_exciter_mug")
    H._add(a, MUG, "mug_PETG", 135 * e, "petg")
    H._add(a, H.EXCITER, "exciter_bought_part", DEPTH - H.EXC_BODY_H - H.EXC_FOOT_H + 45 * e, "exc")
    for i, z in enumerate(GRV_Z):
        H._add(a, ORING, f"oring_{i+1}_70x3", z + 0.2 + (16 + 12 * i) * e, "rubber")
    H._add(a, LID, "lid_PETG", -25 * e, "petg2")
    return a


def checks():
    t = H.t
    print("Mug version (all PETG, push-on lid)")
    for n, p in (("mug", MUG), ("lid", LID)):
        t(f"{n} is one valid solid", p.val().isValid() and p.solids().size() == 1, f"{p.val().Volume()/1000:.0f} cm3")
    H.check_overlap(assembly())
    ov = [MUG.val().intersect(LID.translate((0, 0, -d)).val()).Volume() for d in (0, 5, 10, 15)]
    t("lid slides straight in", max(ov) < 1e-3, "plastic never touches plastic on the way")
    sq = 1 - (SEAL_BORE - GRV_D) / 2 / OR_CS
    t("O-ring squeeze 15-25 %", 0.15 <= sq <= 0.25, f"{100*sq:.0f} %")
    t("O-ring stretch 1-5 %", 1.01 <= GRV_D / OR_ID <= 1.05, f"{100*(GRV_D/OR_ID-1):.1f} %")
    t("both O-rings on the smooth bore", GRV_Z[1] + GRV_W + 2 < SEAL_L and GRV_Z[0] > LEAD,
      f"{GRV_Z[0]:.1f} to {GRV_Z[1]+GRV_W:.1f} mm, smooth from {LEAD} to {SEAL_L:.0f}")
    t("foot fits inside the rim", 0.5 <= RIM_ID - H.EXC_FOOT_D <= 1.5, f"{RIM_ID-H.EXC_FOOT_D:.1f} mm play")
    t("space beside a 50 mm exciter", (BORE - H.EXC_BODY_D) / 2 > 5, f"{(BORE-H.EXC_BODY_D)/2:.0f} mm")
    t("free space behind exciter", DEPTH - PLUG_L - H.EXC_BODY_H - H.EXC_FOOT_H > 10,
      f"{DEPTH-PLUG_L-H.EXC_BODY_H-H.EXC_FOOT_H:.0f} mm, more inside the hollow lid")
    q = 1000 * 9.81 * 5 / 1e6
    s = 3 * 3.38 / 8 * q * (BORE / 2 / FACE_T) ** 2
    t("face stress at 5 m", s < 9, f"at most {s:.1f} MPa, PETG breaks near 45")
    A = math.pi * (SEAL_BORE / 2) ** 2
    print(f"  water pushes the lid in: {q*A:.0f} N at 5 m, {q*A/5:.0f} N at 1 m")
    print(f"  air 15 C warmer than when closed pushes it out: {0.1013*15/298*A:.0f} N (out of the water only)")
    petg = (MUG.val().Volume() + LID.val().Volume()) / 1000 * 1.27
    vol = MUG.val().Volume() + LID.val().Volume() + math.pi * (BORE / 2) ** 2 * (DEPTH - SEAL_L) \
        + A * (SEAL_L - PLUG_L) + math.pi * (POCKET_D / 2) ** 2 * (PLUG_L + LID_T - POCKET_FLOOR)
    print(f"  PETG {petg:.0f} g + exciter ~150 g; pushes away {vol/1000:.0f} g -> lifts with about {vol/1000-petg-150:+.0f} g")
    print("ALL OK" if H.OK else "SOMETHING FAILED")
    return H.OK


def export():
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mug")
    for s in ("step", "stl"):
        os.makedirs(os.path.join(d, s), exist_ok=True)
    assembly().export(os.path.join(d, "step", "00_assembly.step"))
    mug = MUG.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, CUP_L))
    for n, p in (("01_mug", mug), ("02_lid", LID.translate((0, 0, LID_T)))):
        cq.exporters.export(p, os.path.join(d, "step", n + ".step"))
        cq.exporters.export(p, os.path.join(d, "stl", n + ".stl"), tolerance=0.02, angularTolerance=0.05)


if __name__ == "__main__":
    good = checks()
    export()
    raise SystemExit(0 if good else 1)
