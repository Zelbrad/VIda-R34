"""Render the packed (or stock) elegy_hi draws: views of the front bumper, hood vent, engine bay."""
import sys, math
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
from stockdraw import decode_draw, W
from render import render, look
src = sys.argv[1] if len(sys.argv) > 1 else "elegy_hi_gpu0_r34.bin"
outp = sys.argv[2] if len(sys.argv) > 2 else "pk"
views = sys.argv[3].split(",") if len(sys.argv) > 3 else ["front", "vent", "bay"]
DRAWS = [(0x340880, 0x70ef50), (0x000000, 0x5f4c10), (0x4ddc90, 0x77f180), (0x423d60, 0x734f50), (0x74e880, 0x8223c0),
         (0x6e00b0, 0x8109d0), (0x767840, 0x8251b0), (0x6afa20, 0x7e4570), (0x56f4a0, 0x7c1f80), (0x67bc40, 0x7fbdf0),
         (0x647430, 0x809e40), (0x7a28b0, 0x82a740), (0x791160, 0x832d00), (0x7b3ef0, 0x83ca60)]
gpu = (W / src).read_bytes()
import os
BYDRAW = os.environ.get("BYDRAW") == "1"
MATC = {0x00: (200, 200, 205), 0x09: (45, 45, 48), 0x0c: (25, 25, 25), 0x1e: (110, 112, 118), 0x1f: (235, 235, 240),
        0x2d: (120, 90, 60), 0x2c: (150, 60, 60), 0xff: (90, 160, 220), 0x17: (255, 230, 120), 0x0b: (255, 140, 60)}
T, C, B = [], [], []
ONLY = [int(x) for x in os.environ.get("ONLY", "").split(",") if x]
for vb, ib in DRAWS:
    if ONLY and DRAWS.index((vb, ib)) not in ONLY: continue
    d = decode_draw(gpu, vb, ib)
    pos = np.array(d["pos"]); 
    for t in d["tris"]:
        if t[0] == t[1] or t[1] == t[2] or t[0] == t[2]: continue
        m = d["raw"][t[0]].get(1, b"\0\0\0\xff")[3]
        col = MATC.get(m, (80 + (m * 37) % 150, 80 + (m * 91) % 150, 80 + (m * 53) % 150))
        if BYDRAW: col = [(230,60,60),(60,200,60),(60,90,230),(230,200,40),(200,60,200),(40,200,200),(240,140,30),(250,250,250),(140,80,30),(0,120,80),(160,160,160),(100,0,160),(255,120,180),(120,255,180)][DRAWS.index((vb, ib))]
        T.append(pos[list(t)]); C.append(col); B.append(d["bones"][t[0]])
T = np.array(T); C = np.array(C, float); B = np.array(B)
print("tris", len(T))
O = r"renders"
def sel(box, nobone=()):
    c = T.mean(1)
    m = np.ones(len(T), bool)
    for k, (a, b) in enumerate(box):
        m &= (c[:, k] > a) & (c[:, k] < b)
    for nb in nobone: m &= B != nb
    return m
if "ventc" in views:
    m = sel(((-1, 1), (0.9, 2.0), (0.2, 0.8)))
    render(T[m], C[m], look((-0.10, 2.05, 0.95), (-0.33, 1.43, 0.49)), f"{O}/{outp}_ventc.png", fov=24)
    render(T[m], C[m], look((-0.33, 1.40, 1.25), (-0.33, 1.43, 0.49), up=(0, 1, 0)), f"{O}/{outp}_ventt.png", fov=24)
if "rear" in views:
    m = sel(((-1.2, 1.2), (-2.6, -1.2), (-0.4, 1.0)))
    render(T[m], C[m], look((0.0, -4.4, 0.75), (0.0, -2.2, 0.30)), f"{O}/{outp}_rear.png", fov=24)
    render(T[m], C[m], look((0.15, -3.1, 0.62), (0.05, -2.15, 0.40)), f"{O}/{outp}_badge.png", fov=22)
    render(T[m], C[m], look((-1.0, -3.2, 0.05), (-0.40, -2.2, -0.04)), f"{O}/{outp}_tips.png", fov=16)
    render(T[m], C[m], look((0.6, -3.4, -0.25), (0.0, -2.1, 0.0)), f"{O}/{outp}_diff.png", fov=26)
if "cabin" in views:
    m = sel(((-1.2, 1.2), (-1.8, 1.0), (-0.4, 0.78)))
    render(T[m], C[m], look((0.0, -0.2, 2.4), (0.0, -0.3, 0.3), up=(0, 1, 0)), f"{O}/{outp}_cabin_top.png", fov=40)
    render(T[m], C[m], look((0.9, -0.9, 1.3), (-0.2, 0.3, 0.45)), f"{O}/{outp}_cabin_34.png", fov=40)
if "lipc" in views:
    m = sel(((-1, 1), (1.6, 2.5), (-0.4, 0.5)))
    render(T[m], C[m], look((0.25, 3.1, 0.35), (0.35, 2.2, -0.05)), f"{O}/{outp}_lipc.png", fov=18)
if "plate" in views:
    m = sel(((-1, 1), (1.6, 2.5), (-0.4, 0.5)))
    render(T[m], C[m], look((0.0, 3.0, 0.30), (0.0, 2.2, 0.17)), f"{O}/{outp}_plate.png", fov=22)
if "front" in views:
    m = sel(((-1, 1), (1.6, 2.5), (-0.4, 0.5)))
    render(T[m], C[m], look((0.0, 4.2, 0.25), (0.0, 2.2, 0.02)), f"{O}/{outp}_front.png", fov=22)
    render(T[m], C[m], look((0.0, 3.0, 0.15), (0.0, 2.2, 0.08)), f"{O}/{outp}_front_c.png", fov=22)
    render(T[m], C[m], look((0.0, 3.0, 0.05), (0.0, 2.2, -0.08)), f"{O}/{outp}_lip.png", fov=22)
if "vent" in views:
    m = sel(((-1, 1), (0.6, 2.4), (-0.4, 1.0)))
    c = T[m].mean(1)
    render(T[m], C[m], look((0.0, 1.3, 1.4), (0.0, 1.55, 0.55), up=(0, 1, 0)), f"{O}/{outp}_vent_top.png", fov=25)
    render(T[m], C[m], look((0.6, 2.6, 1.0), (0.0, 1.5, 0.55)), f"{O}/{outp}_vent_34.png", fov=25)
if "fog" in views:
    m = sel(((0.3, 1.2), (1.8, 2.5), (-0.2, 0.5)))
    render(T[m], C[m], look((0.62, 3.1, 0.30), (0.70, 2.15, 0.20)), f"{O}/{outp}_fog.png", fov=12)
if "drv" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)))
    render(T[m], C[m], look((-0.37, -0.35, 0.62), (-0.30, 0.8, 0.45)), f"{O}/{outp}_drv.png", fov=70)
    render(T[m], C[m], look((0.40, -0.30, 0.62), (0.2, 0.8, 0.40)), f"{O}/{outp}_pas.png", fov=70)
    render(T[m], C[m], look((0.0, 0.45, 0.70), (0.0, -1.5, 0.35)), f"{O}/{outp}_back.png", fov=70)
if "outside" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)))
    render(T[m], C[m], look((3.2, 0.2, 0.9), (0.0, -0.1, 0.4)), f"{O}/{outp}_out_side.png", fov=55, bg=(255, 0, 255))
    render(T[m], C[m], look((-2.4, -3.4, 1.3), (0.0, -0.6, 0.45)), f"{O}/{outp}_out_rear34.png", fov=45, bg=(255, 0, 255))
    render(T[m], C[m], look((-1.4, 0.9, 1.05), (-0.2, -0.2, 0.45)), f"{O}/{outp}_out_window.png", fov=50, bg=(255, 0, 255))
if "holes" in views:
    m = sel(((-1.2, 1.2), (0.5, 2.4), (-0.6, 1.0)), nobone=(0x0b,))
    render(T[m], C[m], look((0.0, 1.35, 3.0), (0.0, 1.35, 0.0), up=(0, 1, 0)), f"{O}/{outp}_holes_top.png", fov=36, bg=(255, 0, 255))
    render(T[m], C[m], look((0.9, 3.0, 1.6), (0.0, 1.3, 0.1)), f"{O}/{outp}_holes_34.png", fov=38, bg=(255, 0, 255))
if "bay" in views:
    m = sel(((-1, 1), (0.6, 2.4), (-0.4, 1.0)), nobone=(0x0b,))
    render(T[m], C[m], look((0.0, 0.9, 2.0), (0.0, 1.5, 0.3), up=(0, 1, 0)), f"{O}/{outp}_bay_top.png", fov=40)
    render(T[m], C[m], look((0.9, 3.2, 1.4), (0.0, 1.4, 0.3)), f"{O}/{outp}_bay_34.png", fov=35)
