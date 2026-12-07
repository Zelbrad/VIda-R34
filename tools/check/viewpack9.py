"""v9 checks of a packed elegy_hi gpu0: cowl (hood/windscreen gap), rear-window corners, trunk (lid off), arches.
Magenta = see-through. Glass and the boot lid are left out where they would hide a hole."""
import sys, os
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
from stockdraw import decode_draw, W
from render import render, look
from pathlib import Path
src = Path(sys.argv[1]) if len(sys.argv) > 1 else W / "elegy_hi_gpu0_r34.bin"
if not src.is_absolute(): src = W / src
outp = sys.argv[2] if len(sys.argv) > 2 else "v9"
views = sys.argv[3].split(",") if len(sys.argv) > 3 else ["cowl", "rwin", "trunk", "arch"]
DRAWS = [(0x340880, 0x70ef50), (0x000000, 0x5f4c10), (0x4ddc90, 0x77f180), (0x423d60, 0x734f50), (0x74e880, 0x8223c0),
         (0x6e00b0, 0x8109d0), (0x767840, 0x8251b0), (0x6afa20, 0x7e4570), (0x56f4a0, 0x7c1f80), (0x67bc40, 0x7fbdf0),
         (0x647430, 0x809e40), (0x7a28b0, 0x82a740), (0x791160, 0x832d00), (0x7b3ef0, 0x83ca60)]
gpu = src.read_bytes()
MATC = {0x00: (200, 200, 205), 0x09: (45, 45, 48), 0x0c: (25, 25, 25), 0x1e: (110, 112, 118), 0x1f: (235, 235, 240),
        0x2d: (120, 90, 60), 0x2c: (150, 60, 60), 0xff: (90, 160, 220), 0x17: (255, 230, 120), 0x0b: (255, 140, 60)}
PAL = [(230,60,60),(60,200,60),(60,90,230),(230,200,40),(200,60,200),(40,200,200),(240,140,30),(250,250,250),(140,80,30),(0,120,80),(160,160,160),(100,0,160),(255,120,180),(120,255,180)]
T, C, B = [], [], []
for vb, ib in DRAWS:
    d = decode_draw(gpu, vb, ib)
    pos = np.array(d["pos"])
    for t in d["tris"]:
        if t[0] == t[1] or t[1] == t[2] or t[0] == t[2]: continue
        m = d["raw"][t[0]].get(1, b"\0\0\0\xff")[3]
        col = MATC.get(m, (80 + (m * 37) % 150, 80 + (m * 91) % 150, 80 + (m * 53) % 150))
        if os.environ.get("BYDRAW") == "1": col = PAL[DRAWS.index((vb, ib))]
        T.append(pos[list(t)]); C.append(col); B.append(d["bones"][t[0]])
T = np.array(T); C = np.array(C, float); B = np.array(B)
O = r"renders"
GLASS = (0x4C, 0x57, 0x14C, 0x14D, 0x14E, 0x14F)
def sel(box, nobone=()):
    c = T.mean(1); m = np.ones(len(T), bool)
    for k, (a, b) in enumerate(box): m &= (c[:, k] > a) & (c[:, k] < b)
    for nb in nobone: m &= B != nb
    return m
MG = (255, 0, 255)
if "cowl" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)), nobone=GLASS)
    render(T[m], C[m], look((-1.3, 2.1, 1.5), (-0.45, 0.85, 0.58)), f"{O}/{outp}_cowl_l.png", fov=30, bg=MG)
    render(T[m], C[m], look((0.0, 2.6, 1.6), (0.0, 0.85, 0.55)), f"{O}/{outp}_cowl_c.png", fov=40, bg=MG)
if "rwin" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)), nobone=GLASS)
    render(T[m], C[m], look((-1.2, -2.9, 1.4), (-0.45, -1.45, 0.68)), f"{O}/{outp}_rwin_l.png", fov=30, bg=MG)
    render(T[m], C[m], look((1.2, -2.9, 1.4), (0.45, -1.45, 0.68)), f"{O}/{outp}_rwin_r.png", fov=30, bg=MG)
if "trunk" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)), nobone=GLASS + (0x17,))
    render(T[m], C[m], look((-0.7, -3.0, 1.7), (0.0, -1.75, 0.3)), f"{O}/{outp}_trunk_34.png", fov=40, bg=MG)
    render(T[m], C[m], look((0.0, -1.75, 3.0), (0.0, -1.75, 0.0), up=(0, 1, 0)), f"{O}/{outp}_trunk_top.png", fov=30, bg=MG)
if "arch" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)))
    render(T[m], C[m], look((2.2, 1.45, 0.35), (0.75, 1.40, 0.25)), f"{O}/{outp}_arch_rf.png", fov=30, bg=MG)
    render(T[m], C[m], look((1.6, 2.7, 0.45), (0.75, 1.40, 0.25)), f"{O}/{outp}_arch_rf2.png", fov=30, bg=MG)
    render(T[m], C[m], look((-2.2, 1.45, 0.35), (-0.75, 1.40, 0.25)), f"{O}/{outp}_arch_lf.png", fov=30, bg=MG)
    render(T[m], C[m], look((2.2, -1.25, 0.35), (0.75, -1.30, 0.25)), f"{O}/{outp}_arch_rr.png", fov=30, bg=MG)
if "door" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)), nobone=GLASS)
    render(T[m], C[m], look((0.35, -0.05, 0.62), (-0.75, 0.05, 0.42)), f"{O}/{outp}_door_l.png", fov=60, bg=MG)
    render(T[m], C[m], look((-0.35, -0.05, 0.62), (0.75, 0.05, 0.42)), f"{O}/{outp}_door_r.png", fov=60, bg=MG)
    render(T[m], C[m], look((0.30, -0.35, 0.68), (-0.62, 0.55, 0.72)), f"{O}/{outp}_apil_l.png", fov=50, bg=MG)
    render(T[m], C[m], look((-0.30, -0.35, 0.68), (0.62, 0.55, 0.72)), f"{O}/{outp}_apil_r.png", fov=50, bg=MG)
if "apz" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)), nobone=GLASS)
    render(T[m], C[m], look((-0.15, 0.05, 0.72), (-0.66, 0.52, 0.66)), f"{O}/{outp}_apz_l.png", fov=28, bg=MG)
    render(T[m], C[m], look((0.15, 0.05, 0.72), (0.66, 0.52, 0.66)), f"{O}/{outp}_apz_r.png", fov=28, bg=MG)
if "dtop" in views:
    m = sel(((-1.5, 1.5), (-3, 3), (-1, 2)), nobone=GLASS)
    render(T[m], C[m], look((-1.25, 0.1, 1.15), (-0.72, 0.05, 0.62)), f"{O}/{outp}_dtop_l.png", fov=40, bg=MG)
    render(T[m], C[m], look((1.25, 0.1, 1.15), (0.72, 0.05, 0.62)), f"{O}/{outp}_dtop_r.png", fov=40, bg=MG)
print("tris", len(T))
