#!/usr/bin/env python3
"""DUBURI IVC - 3D-printed (PETG) housing for the underwater exciter.

Tie-rod design: front ring | gasket | acrylic window | O-ring | body | O-ring | lid,
pulled together by 6 M4 threaded rods that run OUTSIDE the sealed volume.

    pip install cadquery trimesh
    python3 housing.py            # writes step/, stl/, dxf/ and prints the checks

All sizes in mm. Z axis = tube axis, window at the +Z end. Change the numbers
in the block below and run again to get new files.
"""
import math
import os
import cadquery as cq

# ---------------------------------------------------------------- parameters
BORE = 74.0          # inside diameter = part of the window that vibrates
BODY_OD = 90.0       # body outside diameter = window disc diameter
BODY_L = 70.0        # body length (inside depth)

WIN_T = 4.0          # acrylic window thickness (3..6 fits with the same parts)
GASKET_T = 1.0       # rubber sheet between ring and window

ORING_CS = 3.0       # O-ring 75 x 3 (inside diameter x section), two pieces
ORING_ID = 75.0
GROOVE_ID = 78.0
GROOVE_OD = 86.0
GROOVE_D = 2.25      # 25 % squeeze

ROD_R = 52.0         # radius of the circle the 6 rods sit on
ROD_HOLE = 4.5       # M4 clearance
ROD_L = 130.0        # cut length: about 25 mm is left over for the mounting
HEX_R = 62.0         # hexagon corner radius of ring and lid
CORNER_R = 9.0       # corner rounding (centre lands on the rod)

RING_T = 10.0        # front ring, solid part
RING_LIP = 2.0       # straight edge before the 45 degree opening
SKIRT_H = 10.0       # skirt that centres gasket + window + body
SKIRT_ID = BODY_OD + 0.8
SKIRT_OD = 97.6

LID_T = 10.0
SPIGOT_D = BORE - 0.6
SPIGOT_H = 4.0
GLAND_HOLE = 12.7    # PG7 cable gland
GLAND_NUT_D = 25.0   # pocket for the PG7 nut and a socket
GLAND_WALL = 5.0     # lid thickness left under the nut

EXC_FOOT_D, EXC_FOOT_H = 34.0, 6.0      # exciter foot (from the listing)
EXC_BODY_D, EXC_BODY_H = 50.0, 32.0     # biggest exciter, height is an allowance

# ------------------------------------------------------------------- parts


def hex_plate(t):
    p = cq.Workplane("XY").polygon(6, 2 * HEX_R).extrude(t)
    p = p.edges("|Z").fillet(CORNER_R)
    return p.cut(rods(ROD_HOLE, t + 2).translate((0, 0, -1)))


def rods(d, length):
    return (cq.Workplane("XY").polarArray(ROD_R, 0, 360, 6)
            .circle(d / 2).extrude(length))


def ring_groove(z_top):
    """Groove cutter whose open side is at z_top."""
    return (cq.Workplane("XY", origin=(0, 0, z_top - GROOVE_D))
            .circle(GROOVE_OD / 2).circle(GROOVE_ID / 2).extrude(GROOVE_D + 1))


def make_body():
    """Print as is: flat (lid) end on the bed, O-ring groove facing up."""
    b = cq.Workplane("XY").circle(BODY_OD / 2).circle(BORE / 2).extrude(BODY_L)
    return b.cut(ring_groove(BODY_L))


def make_ring():
    """Print as is: outer face on the bed, skirt facing up."""
    r = hex_plate(RING_T)
    cone_h = RING_T - RING_LIP
    r = r.cut(cq.Workplane("XY").circle(BORE / 2 + cone_h)
              .workplane(offset=cone_h).circle(BORE / 2).loft())
    r = r.cut(cq.Workplane("XY").circle(BORE / 2).extrude(RING_T))
    skirt = (cq.Workplane("XY", origin=(0, 0, RING_T))
             .circle(SKIRT_OD / 2).circle(SKIRT_ID / 2).extrude(SKIRT_H))
    return r.union(skirt)


def make_lid():
    """Print as is: outer face on the bed, spigot and groove facing up."""
    p = hex_plate(LID_T).cut(ring_groove(LID_T))
    p = p.union(cq.Workplane("XY", origin=(0, 0, LID_T))
                .circle(SPIGOT_D / 2).extrude(SPIGOT_H))
    p = p.cut(cq.Workplane("XY").circle(GLAND_HOLE / 2).extrude(40))
    return p.cut(cq.Workplane("XY", origin=(0, 0, GLAND_WALL))
                 .circle(GLAND_NUT_D / 2).extrude(40))


def make_window():
    return cq.Workplane("XY").circle(BODY_OD / 2).extrude(WIN_T)


def make_gasket():
    return cq.Workplane("XY").circle(BODY_OD / 2).circle(BORE / 2).extrude(GASKET_T)


def make_oring():
    """Drawn squeezed into its groove (same volume as the free ring)."""
    area = math.pi * ORING_CS ** 2 / 4 * (ORING_ID + ORING_CS) / (GROOVE_ID + ORING_CS)
    w = area / GROOVE_D
    return (cq.Workplane("XY").circle(GROOVE_ID / 2 + w).circle(GROOVE_ID / 2)
            .extrude(GROOVE_D))


def make_exciter():
    """Stand-in for the bought part. Foot on top (glued to the window)."""
    e = cq.Workplane("XY").circle(EXC_BODY_D / 2).extrude(EXC_BODY_H)
    return e.union(cq.Workplane("XY", origin=(0, 0, EXC_BODY_H))
                   .circle(EXC_FOOT_D / 2).extrude(EXC_FOOT_H))


def make_nut():
    return cq.Workplane("XY").polygon(6, 8.1).extrude(3.2)


BODY, RING, LID = make_body(), make_ring(), make_lid()
WINDOW, GASKET, ORING, EXCITER = make_window(), make_gasket(), make_oring(), make_exciter()

# --------------------------------------------------------------- assembly
# z = 0 is the lid end of the body
Z_WIN = BODY_L
Z_GSK = Z_WIN + WIN_T
Z_RING_TOP = Z_GSK + GASKET_T + RING_T
Z_ROD = Z_RING_TOP + 6.0 - ROD_L


def assembly(explode=0.0):
    """explode = 0 is the closed housing; 1 spreads the parts for a picture."""
    e = explode
    a = cq.Assembly(name="duburi_exciter_housing")
    col = {"petg": (0.16, 0.42, 0.62), "petg2": (0.95, 0.55, 0.15), "clear": (0.7, 0.9, 1.0, 0.45),
           "rubber": (0.12, 0.12, 0.12), "steel": (0.7, 0.72, 0.75), "exc": (0.82, 0.84, 0.86)}

    def add(p, name, z, c, flip=False):
        loc = cq.Location(cq.Vector(0, 0, z))
        if flip:
            loc = loc * cq.Location(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
        a.add(p, name=name, loc=loc, color=cq.Color(*col[c]))

    add(BODY, "body_PETG", 0, "petg")
    add(LID, "lid_PETG", -LID_T - 55 * e, "petg2")
    add(ORING, "oring_lid_75x3", -GROOVE_D - 28 * e, "rubber")
    add(ORING, "oring_window_75x3", BODY_L - GROOVE_D + 14 * e, "rubber")
    add(EXCITER, "exciter_bought_part", Z_WIN - EXC_BODY_H - EXC_FOOT_H + 75 * e, "exc")
    add(WINDOW, "window_acrylic_4mm", Z_WIN + 82 * e, "clear")
    add(GASKET, "gasket_rubber_1mm", Z_GSK + 98 * e, "rubber")
    add(RING, "front_ring_PETG", Z_RING_TOP + 120 * e, "petg2", flip=True)
    if e == 0:
        for i in range(6):
            t = math.radians(60 * i)
            x, y = ROD_R * math.cos(t), ROD_R * math.sin(t)
            rod = cq.Workplane("XY", origin=(x, y, 0)).circle(2).extrude(ROD_L)
            nut = make_nut().translate((x, y, 0))
            add(rod, f"rod_M4_{i+1}", Z_ROD, "steel")
            add(nut, f"nut_front_{i+1}", Z_RING_TOP, "steel")
            add(nut, f"nut_back_{i+1}", -LID_T - 3.2, "steel")
    return a


# ----------------------------------------------------------------- checks
def checks():
    ok = True

    def t(name, cond, info):
        nonlocal ok
        ok &= bool(cond)
        print(f"  {'OK  ' if cond else 'FAIL'} {name}: {info}")

    print("Geometry")
    placed = {}
    for c in assembly().children:
        placed[c.name] = c.obj.val().moved(c.loc) if hasattr(c.obj, "val") else c.obj.moved(c.loc)
    names, worst = list(placed), (0, "none")
    for i, m in enumerate(names):
        for n in names[i + 1:]:
            if m.startswith(("rod", "nut")) and n.startswith(("rod", "nut")):
                continue                      # thread in nut: overlap by design
            v = placed[m].intersect(placed[n]).Volume()
            if v > worst[0]:
                worst = (v, f"{m} / {n}")
    t("no parts overlap", worst[0] < 1e-3, f"largest overlap {worst[0]:.4f} mm3 ({worst[1]})")
    for n, p in (("body", BODY), ("ring", RING), ("lid", LID)):
        t(f"{n} is one valid solid", p.val().isValid() and p.solids().size() == 1,
          f"{p.val().Volume() / 1000:.0f} cm3")
    fill = math.pi * ORING_CS ** 2 / 4 * (ORING_ID + ORING_CS) / (GROOVE_ID + ORING_CS) \
        / (GROOVE_D * (GROOVE_OD - GROOVE_ID) / 2)
    t("O-ring squeeze 20-30 %", 0.2 <= 1 - GROOVE_D / ORING_CS <= 0.3, f"{100*(1-GROOVE_D/ORING_CS):.0f} %")
    t("O-ring fills groove < 85 %", fill < 0.85, f"{100*fill:.0f} %")
    t("O-ring stretch 1-5 %", 1.01 <= GROOVE_ID / ORING_ID <= 1.05, f"{100*(GROOVE_ID/ORING_ID-1):.0f} %")
    t("rod holes clear the skirt", ROD_R - ROD_HOLE / 2 > SKIRT_OD / 2, f"{ROD_R-ROD_HOLE/2-SKIRT_OD/2:.2f} mm wall")
    for w in (3, 4, 5, 6):
        t(f"{w} mm window: body still caught by skirt", SKIRT_H - w - GASKET_T > 2, f"{SKIRT_H-w-GASKET_T:.0f} mm")
    gap = BODY_L - SPIGOT_H - EXC_BODY_H - EXC_FOOT_H
    t("free space behind exciter", gap > 15, f"{gap:.0f} mm")
    t("space beside a 50 mm exciter", (BORE - EXC_BODY_D) / 2 > 5, f"{(BORE-EXC_BODY_D)/2:.0f} mm")

    print("Strength at 5 m (0.049 MPa)")
    q, a = 1000 * 9.81 * 5 / 1e6, BORE / 2
    lo, hi = 0.75 * q * (a / WIN_T) ** 2, 3 * 3.37 / 8 * q * (a / WIN_T) ** 2
    t("window stress", hi < 14, f"{lo:.1f} (clamped) to {hi:.1f} MPa (free edge), acrylic breaks near 70")
    t("body wall squeeze", True, f"{q*BODY_OD/(BODY_OD-BORE):.2f} MPa, PETG is good for about 45")
    # O-ring 5 N/mm of length is a middle value for 70 Shore rubber at 25 %
    f = 5 * math.pi * (GROOVE_ID + ORING_CS)
    b = HEX_R * math.cos(math.pi / 6) - BORE / 2      # narrowest place, at a flat
    s = f * (ROD_R - 41) / (2 * math.pi) / (b * LID_T ** 2 / 6)
    t("rod pull to close the O-rings", True, f"about {f:.0f} N in all, {f/6:.0f} N per rod")
    t("ring and lid bending", s < 15, f"about {s:.0f} MPa, PETG is good for about 45")

    print("Weight in fresh water")
    petg = sum(p.val().Volume() for p in (BODY, RING, LID)) / 1000 * 1.27
    acr = WINDOW.val().Volume() / 1000 * 1.19
    steel = 6 * (math.pi * 1.9 ** 2 * ROD_L / 1000 * 7.9 + 2 * 0.8)
    exc = 150.0                               # allowance, weigh the real one
    cavity = math.pi * (BORE / 2) ** 2 * BODY_L / 1000
    vol = sum(p.val().Volume() for p in (BODY, RING, LID, WINDOW)) / 1000 + cavity + 6 * math.pi * 4 * ROD_L / 1000
    mass = petg + acr + steel + exc
    print(f"  PETG {petg:.0f} g, window {acr:.0f} g, rods {steel:.0f} g, exciter ~{exc:.0f} g -> {mass:.0f} g")
    print(f"  pushes away {vol:.0f} g of water -> floats up with about {vol-mass:.0f} g")
    print("ALL OK" if ok else "SOMETHING FAILED")
    return ok


def export():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in ("step", "stl", "dxf"):
        os.makedirs(os.path.join(here, d), exist_ok=True)
    j = lambda *p: os.path.join(here, *p)
    assembly().export(j("step", "00_assembly.step"))
    for n, p in (("01_body", BODY), ("02_front_ring", RING), ("03_lid", LID)):
        cq.exporters.export(p, j("step", n + ".step"))
        cq.exporters.export(p, j("stl", n + ".stl"), tolerance=0.02, angularTolerance=0.05)
    cq.exporters.export(cq.Workplane("XY").circle(BODY_OD / 2).extrude(1).faces("<Z"),
                        j("dxf", "window_acrylic_4mm_laser.dxf"))
    cq.exporters.export(GASKET.faces("<Z"), j("dxf", "gasket_rubber_1mm.dxf"))


if __name__ == "__main__":
    good = checks()
    export()
    raise SystemExit(0 if good else 1)
