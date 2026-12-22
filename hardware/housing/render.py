#!/usr/bin/env python3
"""Pictures of the housing: exploded view, cut view and a dimensioned section.

    pip install cadquery matplotlib
    python3 render.py             # writes <version>/img/*.png
"""
import os
import cadquery as cq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
import vtk
import housing as H
import mug as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "acrylic", "img")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(HERE, "mug", "img"), exist_ok=True)


def view(items, name, size, cam, up, zoom, labels=()):
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for shape, rgba in items:
        v, f = shape.tessellate(0.05, 0.1)
        pts, cells = vtk.vtkPoints(), vtk.vtkCellArray()
        for p in v:
            pts.InsertNextPoint(p.x, p.y, p.z)
        for tri in f:
            cells.InsertNextCell(3)
            for i in tri:
                cells.InsertCellPoint(i)
        pd = vtk.vtkPolyData()
        pd.SetPoints(pts)
        pd.SetPolys(cells)
        n = vtk.vtkPolyDataNormals()
        n.SetInputData(pd)
        n.SetFeatureAngle(30)
        m = vtk.vtkPolyDataMapper()
        m.SetInputConnection(n.GetOutputPort())
        a = vtk.vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*rgba[:3])
        a.GetProperty().SetOpacity(rgba[3])
        a.GetProperty().SetAmbient(0.25)
        a.GetProperty().SetDiffuse(0.8)
        a.GetProperty().SetSpecular(0.15)
        ren.AddActor(a)
    c = ren.GetActiveCamera()
    b = ren.ComputeVisiblePropBounds()
    mid = [(b[i] + b[i + 1]) / 2 for i in (0, 2, 4)]
    c.SetFocalPoint(*mid)
    c.SetPosition(*[mid[i] + cam[i] * 500 for i in range(3)])
    c.SetViewUp(*up)
    c.ParallelProjectionOn()
    ren.ResetCamera()
    c.Zoom(zoom)
    ren.ResetCameraClippingRange()
    w = vtk.vtkRenderWindow()
    w.SetOffScreenRendering(1)
    w.SetMultiSamples(8)
    w.SetSize(*size)
    w.AddRenderer(ren)
    w.Render()
    g = vtk.vtkWindowToImageFilter()
    g.SetInput(w)
    g.ReadFrontBufferOff()
    g.Update()
    tmp = os.path.join(OUT, name)
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(tmp)
    wr.SetInputConnection(g.GetOutputPort())
    wr.Write()
    if labels:
        pos = []
        for text, xyz, side in labels:
            ren.SetWorldPoint(*xyz, 1)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            pos.append((text, dx, size[1] - dy, side))
        img = plt.imread(tmp)
        fig = plt.figure(figsize=(size[0] / 200, size[1] / 200), dpi=200)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.imshow(img)
        ax.set_xlim(0, size[0])
        ax.set_ylim(size[1], 0)
        ax.axis("off")
        for text, x, y, side in pos:
            tx = size[0] * (0.97 if side == "r" else 0.03)
            ax.annotate(text, (x, y), (tx, y), ha="right" if side == "r" else "left", va="center", fontsize=9,
                        arrowprops=dict(arrowstyle="-", color="#555", lw=0.9, shrinkB=0), color="#111")
        fig.savefig(tmp, dpi=200)
        plt.close(fig)


def placed(explode, make=H.assembly):
    out = {}
    for c in make(explode).children:
        s = c.obj.val() if hasattr(c.obj, "val") else c.obj
        out[c.name] = (s.moved(c.loc), c.color.toTuple())
    return out


def exploded():
    p = placed(1.0)

    def top(n):
        bb = p[n][0].BoundingBox()
        return bb.xmax, (bb.zmin + bb.zmax) / 2
    names = [("front_ring_PETG", "Front ring (PETG)"), ("gasket_rubber_1mm", "Rubber gasket 1 mm"),
             ("window_acrylic_4mm", "Window: acrylic 90 x 4 mm"), ("exciter_bought_part", "Exciter, glued to window"),
             ("oring_window_75x3", "O-ring 75 x 3"), ("body_PETG", "Body (PETG)"),
             ("oring_lid_75x3", "O-ring 75 x 3"), ("lid_PETG", "Lid (PETG), PG7 gland hole")]
    lab = []
    for n, t in names:
        r, z = top(n)
        lab.append((t, (r * 0.707 * 0.98, r * 0.707 * 0.98, z), "r"))
    view(list(p.values()), "exploded.png", (1900, 2000), (1, -1, 0.45), (0, 0, 1), 1.0, lab)


def halves(p):
    """Everything except the exciter, with the near half taken away."""
    box = cq.Workplane("XY").box(200, 200, 400).translate((0, -100, 0)).val()
    items = []
    for n, (s, c) in p.items():
        if n.startswith("exciter"):
            items.append((s, c))
        else:
            r = s.cut(box)
            if r.Volume() > 1e-6:
                items.append((r, c))
    return items


def cut():
    view(halves(placed(0.0)), "cut.png", (1500, 1500), (0.35, -1, 0.3), (0, 0, 1), 1.3)


def mug():
    d = os.path.join(HERE, "mug", "img")
    view(halves(placed(0.0, M.assembly)), os.path.join(d, "cut.png"), (1900, 1300), (0.3, -1, 0.3), (0, 0, 1), 1.12,
         [("Vibrating face 6 mm", (33, 0, 64), "r"), ("Exciter, glued to the face", (25, 0, 38), "r"),
          ("Twist thread", (46.5, 0, 13), "r"), ("Rubber ring from a tyre tube", (43, 0, -0.6), "r"),
          ("Epoxy cup", (-11, 0, 4), "l"),
          ("Two 18 AWG wire holes", (-8, 0, -5), "l")])
    view(list(placed(0.0, M.assembly).values()), os.path.join(d, "bottom.png"), (1500, 1200), (0.35, -0.75, -1), (0, 0, 1), 1.2,
         [("Wire hole, 3.2 mm", (M.WIRE_GAP / 2 + 3, 0, M.LID_FACE - M.LID_T), "r")])
    view(list(placed(1.0, M.assembly).values()), os.path.join(d, "exploded.png"),
         (1900, 2200), (0.6, -1, 0.5), (0, 0, 1), 1.05,
         [("Mug (PETG)", (43, 0, 140), "r"), ("Exciter", (24, 0, 72), "r"), ("Rubber ring (tyre tube)", (43, 0, 24.5), "r"),
          ("Twist-on lid (PETG)", (50, 0, -15), "r")])


def closed():
    view(list(placed(0.0).values()), "closed.png", (1500, 1500), (0.8, -1, 0.75), (0, 0, 1), 1.12)


def section():
    """2D half-and-half section, horizontal, with dimensions."""
    fig, ax = plt.subplots(figsize=(15, 10.5), dpi=150)
    petg, petg2, acr, rub, st = "#3d7ea6", "#e8963a", "#bfe6f7", "#222", "#b5bac0"
    zw, zg, zr = H.Z_WIN, H.Z_GSK, H.Z_RING_TOP
    f = 60.6                      # section goes through the hexagon corners

    def poly(pts, col, **k):
        for s in (1, -1):
            ax.add_patch(Polygon([(z, s * r) for z, r in pts], fc=col, ec="k", lw=0.8, **k))

    B, O, gi, go = H.BORE / 2, H.BODY_OD / 2, H.GROOVE_ID / 2, H.GROOVE_OD / 2
    poly([(0, B), (zw, B), (zw, gi), (zw - H.GROOVE_D, gi), (zw - H.GROOVE_D, go), (zw, go), (zw, O), (0, O)], petg)
    g, L = H.GLAND_HOLE / 2, H.LID_T
    poly([(-L, g), (-L, f), (0, f), (0, go), (-H.GROOVE_D, go), (-H.GROOVE_D, gi), (0, gi), (0, H.SPIGOT_D / 2),
          (H.SPIGOT_H, H.SPIGOT_D / 2), (H.SPIGOT_H, H.GLAND_NUT_D / 2), (-L + H.GLAND_WALL, H.GLAND_NUT_D / 2),
          (-L + H.GLAND_WALL, g)], petg2)
    ax.add_patch(Rectangle((zw, -O), H.WIN_T, 2 * O, fc=acr, ec="k", lw=0.8))
    poly([(zg, B), (zg, O), (zg + H.GASKET_T, O), (zg + H.GASKET_T, B)], rub)
    zi = zg + H.GASKET_T
    c = H.RING_T - H.RING_LIP
    poly([(zi, B), (zi + H.RING_LIP, B), (zr, B + c), (zr, f), (zi, f), (zi, H.SKIRT_OD / 2),
          (zi - H.SKIRT_H, H.SKIRT_OD / 2), (zi - H.SKIRT_H, H.SKIRT_ID / 2), (zi, H.SKIRT_ID / 2)], petg2)
    for z in (zw - H.GROOVE_D, -H.GROOVE_D):
        poly([(z, gi), (z + H.GROOVE_D, gi), (z + H.GROOVE_D, gi + 3.02), (z, gi + 3.02)], rub)
    zf = zw - H.EXC_FOOT_H
    ax.add_patch(Rectangle((zf - H.EXC_BODY_H, -H.EXC_BODY_D / 2), H.EXC_BODY_H, H.EXC_BODY_D, fc="#dfe3e6", ec="k", lw=.8))
    ax.add_patch(Rectangle((zf, -H.EXC_FOOT_D / 2), H.EXC_FOOT_H, H.EXC_FOOT_D, fc="#c3c9cd", ec="k", lw=.8))
    ax.text(zf - H.EXC_BODY_H / 2, 0, "exciter\n(40-50 mm)", ha="center", va="center", fontsize=11)
    ax.text(16, 0, "air", ha="center", va="center", fontsize=11, color="#555")
    # rods
    for s in (1, -1):
        ax.add_patch(Rectangle((H.Z_ROD, s * H.ROD_R - 2), H.ROD_L, 4, fc=st, ec="k", lw=.7))
        for z in (zr, -L - 3.2):
            ax.add_patch(Rectangle((z, s * H.ROD_R - 3.5), 3.2, 7, fc=st, ec="k", lw=.7))
    ax.axhline(0, color="#999", lw=.7, ls="-.")
    for i in range(3):
        ax.add_patch(matplotlib.patches.Arc((zr - 2, 0), 26 + 16 * i, 60 + 22 * i, theta1=-50, theta2=50, color="#2a7", lw=2))
    ax.text(zr + 32, 0, "sound\nto water", color="#187a4c", fontsize=12, va="center")

    def dim_h(z1, z2, y, t):
        ax.annotate("", (z1, y), (z2, y), arrowprops=dict(arrowstyle="<->", lw=1))
        ax.text((z1 + z2) / 2, y + 1.2, t, ha="center", va="bottom", fontsize=11)
        for z in (z1, z2):
            ax.plot([z, z], [y - 1.5 if y < 0 else 62, 62 * (1 if y > 0 else -1)] if y > 0 else [y - 1.5, -62], color="#888", lw=.5)

    def dim_v(z, r, t):
        ax.annotate("", (z, -r), (z, r), arrowprops=dict(arrowstyle="<->", lw=1))
        ax.text(z - 1.2, 0, t, ha="right", va="center", rotation=90, fontsize=11)
        for s in (1, -1):
            ax.plot([z - 1, -L], [s * r, s * r], color="#888", lw=.5)

    dim_h(-L, 0, 68, "10")
    dim_h(0, zw, 68, "body 70")
    dim_h(zi, zr, 68, "10")
    dim_h(H.Z_ROD, H.Z_ROD + H.ROD_L, -73, "M4 rod 130")
    dim_v(-38, H.BORE / 2, f"inside Ø{H.BORE:.0f} (this much window vibrates)")
    dim_v(-47, H.BODY_OD / 2, f"body and window Ø{H.BODY_OD:.0f}")
    dim_v(-56, H.ROD_R, f"rods on Ø{2*H.ROD_R:.0f}")

    def note(t, xy, xt):
        ax.annotate(t, xy, xt, fontsize=11, ha="left", va="center", arrowprops=dict(arrowstyle="->", color="#444", lw=1))

    note("front ring (PETG)", (zr - 3, 49), (104, 60))
    note("rubber gasket 1 mm", (zg + .5, 40), (104, 50))
    note("acrylic window 4 mm", (zw + 2, 24), (104, 40))
    note("O-ring 75 x 3", (zw - 1, -41), (104, -62))
    note("epoxy: exciter foot to window", (zw - .2, -10), (104, -40))
    note("lid (PETG)", (-6, -30), (-60, -84))
    note("O-ring 75 x 3", (-1, -41), (-26, -84))
    note("PG7 cable gland here", (-10, 5), (-62, 76))
    ax.set_xlim(-64, 146)
    ax.set_ylim(-90, 84)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(os.path.join(OUT, "section.png"), bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    closed(); cut(); exploded(); section(); mug()
