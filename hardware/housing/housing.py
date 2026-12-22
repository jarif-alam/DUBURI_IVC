#!/usr/bin/env python3
"""DUBURI IVC - 3D-printed (PETG) housing for the underwater exciter.

Two versions share the lid, the O-ring and the 6 M4 tie rods, which run OUTSIDE
the sealed volume:

  petg/     everything printed: cup (front face + tube in one piece) | O-ring | lid
  acrylic/  front ring | gasket | acrylic window | O-ring | tube | O-ring | lid

    pip install cadquery
    python3 housing.py            # writes petg/ and acrylic/, prints the checks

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

# full-PETG version
FACE_T = 5.0         # printed front face, the part that vibrates (4..6)
CUP_DEPTH = 70.0     # inside depth
CUP_L = FACE_T + CUP_DEPTH
FLANGE_T = 10.0      # hexagon flange round the front face
CORNER_IN = 3.0      # inside rounding between face and tube
RIM_ID, RIM_W, RIM_H = 35.0, 2.0, 1.5   # low rim that centres and locks the exciter foot
CUP_ROD_L = 120.0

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


def make_cup():
    """Print as is: front face on the bed, open end up. No supports."""
    c = hex_plate(FLANGE_T).union(cq.Workplane("XY").circle(BODY_OD / 2).extrude(CUP_L))
    hole = (cq.Workplane("XY", origin=(0, 0, FACE_T)).circle(BORE / 2).extrude(CUP_DEPTH + 1)
            .faces("<Z").edges().fillet(CORNER_IN))
    rim = (cq.Workplane("XY", origin=(0, 0, FACE_T - 0.5))
           .circle(RIM_ID / 2 + RIM_W).circle(RIM_ID / 2).extrude(RIM_H + 0.5))
    return c.cut(hole).union(rim)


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
CUP = make_cup()
WINDOW, GASKET, ORING, EXCITER = make_window(), make_gasket(), make_oring(), make_exciter()

# --------------------------------------------------------------- assembly
# z = 0 is the lid end of the body
Z_WIN = BODY_L
Z_GSK = Z_WIN + WIN_T
Z_RING_TOP = Z_GSK + GASKET_T + RING_T
Z_ROD = Z_RING_TOP + 6.0 - ROD_L


COLORS = {"petg": (0.16, 0.42, 0.62), "petg2": (0.95, 0.55, 0.15), "clear": (0.7, 0.9, 1.0, 0.45),
          "rubber": (0.12, 0.12, 0.12), "steel": (0.7, 0.72, 0.75), "exc": (0.82, 0.84, 0.86)}


def _add(a, p, name, z, c, flip=False):
    loc = cq.Location(cq.Vector(0, 0, z))
    if flip:
        loc = loc * cq.Location(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
    a.add(p, name=name, loc=loc, color=cq.Color(*COLORS[c]))


def _add_rods(a, z_front, length):
    for i in range(6):
        t = math.radians(60 * i)
        x, y = ROD_R * math.cos(t), ROD_R * math.sin(t)
        rod = cq.Workplane("XY", origin=(x, y, 0)).circle(2).extrude(length)
        nut = make_nut().translate((x, y, 0))
        _add(a, rod, f"rod_M4_{i+1}", z_front + 6.0 - length, "steel")
        _add(a, nut, f"nut_front_{i+1}", z_front, "steel")
        _add(a, nut, f"nut_back_{i+1}", -LID_T - 3.2, "steel")


def assembly(explode=0.0):
    """Acrylic version. explode = 0 is closed; 1 spreads the parts for a picture."""
    e = explode
    a = cq.Assembly(name="duburi_exciter_housing_acrylic")
    _add(a, BODY, "body_PETG", 0, "petg")
    _add(a, LID, "lid_PETG", -LID_T - 55 * e, "petg2")
    _add(a, ORING, "oring_lid_75x3", -GROOVE_D - 28 * e, "rubber")
    _add(a, ORING, "oring_window_75x3", BODY_L - GROOVE_D + 14 * e, "rubber")
    _add(a, EXCITER, "exciter_bought_part", Z_WIN - EXC_BODY_H - EXC_FOOT_H + 75 * e, "exc")
    _add(a, WINDOW, "window_acrylic_4mm", Z_WIN + 82 * e, "clear")
    _add(a, GASKET, "gasket_rubber_1mm", Z_GSK + 98 * e, "rubber")
    _add(a, RING, "front_ring_PETG", Z_RING_TOP + 120 * e, "petg2", flip=True)
    if e == 0:
        _add_rods(a, Z_RING_TOP, ROD_L)
    return a


def assembly_petg(explode=0.0):
    """Full-PETG version. z = 0 is the open (lid) end of the cup, front face at the top."""
    e = explode
    a = cq.Assembly(name="duburi_exciter_housing_petg")
    _add(a, CUP, "cup_PETG", CUP_L + 75 * e, "petg", flip=True)
    _add(a, EXCITER, "exciter_bought_part", CUP_DEPTH - EXC_BODY_H - EXC_FOOT_H + 5 * e, "exc")
    _add(a, ORING, "oring_lid_75x3", -GROOVE_D - 5 * e, "rubber")
    _add(a, LID, "lid_PETG", -LID_T - 30 * e, "petg2")
    if e == 0:
        _add_rods(a, CUP_L, CUP_ROD_L)
    return a


# ----------------------------------------------------------------- checks
OK = True


def t(name, cond, info):
    global OK
    OK &= bool(cond)
    print(f"  {'OK  ' if cond else 'FAIL'} {name}: {info}")


def check_overlap(asm):
    placed = {}
    for c in asm.children:
        placed[c.name] = c.obj.val().moved(c.loc)
    names, worst = list(placed), (0, "none")
    for i, m in enumerate(names):
        for n in names[i + 1:]:
            if m.startswith(("rod", "nut")) and n.startswith(("rod", "nut")):
                continue                      # thread in nut: overlap by design
            v = placed[m].intersect(placed[n]).Volume()
            if v > worst[0]:
                worst = (v, f"{m} / {n}")
    t("no parts overlap", worst[0] < 1e-3, f"largest overlap {worst[0]:.4f} mm3 ({worst[1]})")


def weight(printed, window_g, extra_vol, depth, rod_l):
    petg = sum(p.val().Volume() for p in printed) / 1000 * 1.27
    steel = 6 * (math.pi * 1.9 ** 2 * rod_l / 1000 * 7.9 + 2 * 0.8)
    exc = 150.0                               # allowance, weigh the real one
    vol = (sum(p.val().Volume() for p in printed) / 1000 + extra_vol
           + math.pi * (BORE / 2) ** 2 * depth / 1000 + 6 * math.pi * 4 * rod_l / 1000)
    mass = petg + window_g + steel + exc
    print(f"  PETG {petg:.0f} g, window {window_g:.0f} g, rods {steel:.0f} g, exciter ~{exc:.0f} g -> {mass:.0f} g")
    print(f"  pushes away {vol:.0f} g of water -> lifts with about {vol-mass:+.0f} g")


def plate(name, h, e_gpa, rho, breaks):
    """Clamped-edge numbers for a round plate with radius BORE/2 at 5 m depth."""
    q, a = 1000 * 9.81 * 5 / 1e6, BORE / 2
    lo, hi = 0.75 * q * (a / h) ** 2, 3 * 3.37 / 8 * q * (a / h) ** 2
    t(f"{name} stress at 5 m", hi < breaks / 5, f"{lo:.1f} to {hi:.1f} MPa, breaks near {breaks}")
    water = 8 / 3 * 1000 * (a / 1e3) ** 3 * 1e3
    own = rho * h / 1e3 * math.pi * (a / 1e3) ** 2 * 1e3
    return e_gpa * h ** 3, water + own


def checks():
    print("Shared: lid, O-ring, rods")
    t("lid is one valid solid", LID.val().isValid() and LID.solids().size() == 1, f"{LID.val().Volume()/1000:.0f} cm3")
    fill = math.pi * ORING_CS ** 2 / 4 * (ORING_ID + ORING_CS) / (GROOVE_ID + ORING_CS) \
        / (GROOVE_D * (GROOVE_OD - GROOVE_ID) / 2)
    t("O-ring squeeze 20-30 %", 0.2 <= 1 - GROOVE_D / ORING_CS <= 0.3, f"{100*(1-GROOVE_D/ORING_CS):.0f} %")
    t("O-ring fills groove < 85 %", fill < 0.85, f"{100*fill:.0f} %")
    t("O-ring stretch 1-5 %", 1.01 <= GROOVE_ID / ORING_ID <= 1.05, f"{100*(GROOVE_ID/ORING_ID-1):.0f} %")
    # O-ring 5 N/mm of length is a middle value for 70 Shore rubber at 25 %
    f = 5 * math.pi * (GROOVE_ID + ORING_CS)
    b = HEX_R * math.cos(math.pi / 6) - BORE / 2      # narrowest place, at a flat
    s = f * (ROD_R - 41) / (2 * math.pi) / (b * LID_T ** 2 / 6)
    t("lid, ring and flange bending", s < 15, f"about {s:.0f} MPa ({f/6:.0f} N per rod), PETG is good for about 45")
    gap = CUP_DEPTH - SPIGOT_H - EXC_BODY_H - EXC_FOOT_H
    t("free space behind exciter", gap > 15, f"{gap:.0f} mm")
    t("space beside a 50 mm exciter", (BORE - EXC_BODY_D) / 2 > 5, f"{(BORE-EXC_BODY_D)/2:.0f} mm")

    print("Full-PETG version")
    t("cup is one valid solid", CUP.val().isValid() and CUP.solids().size() == 1, f"{CUP.val().Volume()/1000:.0f} cm3")
    check_overlap(assembly_petg())
    t("foot fits inside the rim", 0.5 <= RIM_ID - EXC_FOOT_D <= 1.5, f"{RIM_ID-EXC_FOOT_D:.1f} mm play")
    t("rim stays clear of the exciter body", EXC_FOOT_H - RIM_H > 2, f"{EXC_FOOT_H-RIM_H:.1f} mm")
    # wall root takes the whole flange moment (pessimistic)
    m = f * (ROD_R - 41) / (2 * math.pi * 41) / (((BODY_OD - BORE) / 2) ** 2 / 6)
    t("tube root bending across layers", m < 12, f"about {m:.0f} MPa, layers hold about 25")
    kp, mp = plate("printed face", FACE_T, 2.0, 1270, 45)
    ka, ma = plate("(acrylic window)", WIN_T, 3.2, 1190, 70)
    print(f"  {FACE_T:.0f} mm PETG face against {WIN_T:.0f} mm acrylic: {kp/ka:.2f} x as stiff, "
          f"{20*math.log10(ma/mp):+.1f} dB from its weight")
    weight((CUP, LID), 0, 0, CUP_DEPTH, CUP_ROD_L)

    print("Acrylic version")
    for n, p in (("body", BODY), ("ring", RING)):
        t(f"{n} is one valid solid", p.val().isValid() and p.solids().size() == 1, f"{p.val().Volume()/1000:.0f} cm3")
    check_overlap(assembly())
    t("rods clear the skirt", ROD_R - ROD_HOLE / 2 > SKIRT_OD / 2, f"{ROD_R-ROD_HOLE/2-SKIRT_OD/2:.2f} mm")
    for w in (3, 4, 5, 6):
        t(f"{w} mm window: body still caught by skirt", SKIRT_H - w - GASKET_T > 2, f"{SKIRT_H-w-GASKET_T:.0f} mm")
    v = WINDOW.val().Volume() / 1000
    weight((BODY, RING, LID), v * 1.19, v, BODY_L, ROD_L)
    print("ALL OK" if OK else "SOMETHING FAILED")
    return OK


def export():
    here = os.path.dirname(os.path.abspath(__file__))
    versions = {"petg": (assembly_petg(), (("01_cup", CUP), ("02_lid", LID))),
                "acrylic": (assembly(), (("01_body", BODY), ("02_front_ring", RING), ("03_lid", LID)))}
    for v, (asm, parts) in versions.items():
        for d in ("step", "stl"):
            os.makedirs(os.path.join(here, v, d), exist_ok=True)
        asm.export(os.path.join(here, v, "step", "00_assembly.step"))
        for n, p in parts:
            cq.exporters.export(p, os.path.join(here, v, "step", n + ".step"))
            cq.exporters.export(p, os.path.join(here, v, "stl", n + ".stl"), tolerance=0.02, angularTolerance=0.05)
    d = os.path.join(here, "acrylic", "dxf")
    os.makedirs(d, exist_ok=True)
    cq.exporters.export(cq.Workplane("XY").circle(BODY_OD / 2).extrude(1).faces("<Z"),
                        os.path.join(d, "window_acrylic_4mm_laser.dxf"))
    cq.exporters.export(GASKET.faces("<Z"), os.path.join(d, "gasket_rubber_1mm.dxf"))


if __name__ == "__main__":
    good = checks()
    export()
    raise SystemExit(0 if good else 1)
