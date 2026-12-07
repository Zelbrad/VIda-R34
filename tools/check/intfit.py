"""Stock Elegy GTA 6 interior inside the packed R34 shell: render to check fit."""
import sys, os
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
from stockdraw import decode_draw, W
from render import render, look
O = r"renders"
stock = (W / "elegy_hi_gpu0.bin").read_bytes()
pk = (W / "elegy_hi_gpu0_r34.bin").read_bytes()
T, C = [], []
def add(gpu, vb, ib, col, keep=lambda b, c: True):
    d = decode_draw(gpu, vb, ib); n = 0
    for t in d["tris"]:
        if len(set(t)) < 3: continue
        P = np.array([d["pos"][i] for i in t]); c = P.mean(0)
        if not keep(d["bones"][t[0]], c): continue
        T.append(P); C.append(col(d["raw"][t[0]].get(1, b"\0\0\0\xff")[3])); n += 1
    return n
mode = sys.argv[1]
shell = lambda m: (200, 200, 205)
glass = lambda m: (90, 160, 220)
cut = lambda b, c: c[2] < 0.80 and c[0] < 0.95
add(pk, 0x340880, 0x70ef50, shell, cut)            # R34 paint
add(pk, 0x74e880, 0x8223c0, glass, lambda b, c: cut(b, c) and c[1] > 0.3)   # windscreen region glass
add(pk, 0x6afa20, 0x7e4570, shell, cut)            # door panels
if mode == "elegy":
    pal = lambda m: (60 + (m * 37) % 180, 60 + (m * 91) % 180, 60 + (m * 53) % 180)
    n = 0
    for vb, ib in ((0x423d60, 0x734f50), (0x647430, 0x809e40), (0x7a28b0, 0x82a740), (0x791160, 0x832d00)):
        n += add(stock, vb, ib, pal)
    n += add(stock, 0x000000, 0x5f4c10, pal, lambda b, c: b in (0x8b, 0xab, 0xaa))
    n += add(stock, 0x56f4a0, 0x7c1f80, pal, lambda b, c: b in (0x8b, 0xab, 0x44, 0x4f, 0x0))
    n += add(stock, 0x67bc40, 0x7fbdf0, pal)
    print("elegy interior tris", n)
else:
    MATC = {0x2d: (120, 90, 60), 0x2c: (150, 60, 60)}
    for vb, ib in ((0x423d60, 0x734f50), (0x647430, 0x809e40), (0x7a28b0, 0x82a740), (0x791160, 0x832d00), (0x56f4a0, 0x7c1f80), (0x67bc40, 0x7fbdf0)):
        add(pk, vb, ib, lambda m: MATC.get(m, (70, 70, 70)))
T = np.array(T); C = np.array(C, float)
render(T, C, look((0.95, -0.9, 1.25), (-0.2, 0.3, 0.45)), f"{O}/int_{mode}_34.png", fov=42)
render(T, C, look((-0.37, -0.35, 0.62), (-0.30, 0.8, 0.45)), f"{O}/int_{mode}_driver.png", fov=70)
render(T, C, look((1.6, 0.25, 0.45), (0.0, 0.25, 0.45)), f"{O}/int_{mode}_side.png", fov=50)
