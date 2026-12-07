"""Packed v7 R34 non-interior draws (colour by draw) + stock Elegy GTA 6 interior (grey): clash check."""
import sys
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
from stockdraw import decode_draw, W
from render import render, look
O = r"renders"
stock = (W / "elegy_hi_gpu0.bin").read_bytes(); pk = (W / "elegy_hi_gpu0_r34.bin").read_bytes()
INTERIOR = {139, 141, 144, 146, 152, 170, 171, 173, 175}
T, C = [], []
def add(gpu, vb, ib, col, keep=lambda b, c: True):
    d = decode_draw(gpu, vb, ib)
    for t in d["tris"]:
        if len(set(t)) < 3: continue
        P = np.array([d["pos"][i] for i in t]); c = P.mean(0)
        if keep(d["bones"][t[0]], c): T.append(P); C.append(col)
R = [(230, 60, 60), (60, 200, 60), (60, 90, 230), (230, 200, 40), (200, 60, 200), (40, 200, 200)]
add(pk, 0x340880, 0x70ef50, R[0]); add(pk, 0x000000, 0x5f4c10, R[1], lambda b, c: b in (0x6, 0x17))
add(pk, 0x4ddc90, 0x77f180, R[2]); add(pk, 0x6afa20, 0x7e4570, R[3]); add(pk, 0x56f4a0, 0x7c1f80, R[4], lambda b, c: b in (0x43, 0x4e))
add(pk, 0x74e880, 0x8223c0, (150, 200, 240), lambda b, c: c[2] < 0.55)
g = (175, 175, 175)
for vb, ib in ((0x423d60, 0x734f50), (0x647430, 0x809e40), (0x7a28b0, 0x82a740), (0x791160, 0x832d00), (0x67bc40, 0x7fbdf0)):
    add(stock, vb, ib, g)
add(stock, 0x000000, 0x5f4c10, g, lambda b, c: b in INTERIOR)
T = np.array(T); C = np.array(C, float)
c = T.mean(1); m = (c[:, 2] < 0.86) & (np.abs(c[:, 0]) < 1.0) & (c[:, 1] > -1.9) & (c[:, 1] < 1.0)
for nm, cam in (("drv", look((-0.37, -0.35, 0.62), (-0.30, 0.8, 0.45))), ("pas", look((0.40, -0.30, 0.62), (0.2, 0.8, 0.40))),
                ("rear", look((0.0, 0.45, 0.70), (0.0, -1.5, 0.35))), ("top", look((0.0, -0.4, 2.2), (0.0, -0.4, 0.2), up=(0, 1, 0)))):
    render(T[m], C[m], cam, f"{O}/clash_{nm}.png", fov=70 if nm != "top" else 50)
