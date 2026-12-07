"""Stock interior triangles v9 culled (red) vs kept (grey), seen from inside: door cards, A-pillars."""
import sys
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
from stockdraw import decode_draw, W
from render import render, look
O = r"renders"
st = (W / "elegy_hi_gpu0.bin").read_bytes(); pk = (W / "elegy_hi_gpu0_r34.bin").read_bytes()
T, C, B = [], [], []
for vb, ib, name in ((0x423d60, 0x734f50, "int"), (0x7a28b0, 0x82a740, "int2"), (0x67bc40, 0x7fbdf0, "card")):
    a = decode_draw(st, vb, ib); b = decode_draw(pk, vb, ib)
    pa = np.array(a["pos"]); nk = nc = 0
    from collections import Counter; cb = Counter()
    for ta, tb in zip(a["tris"], b["tris"]):
        if len(set(ta)) < 3: continue
        culled = len(set(tb)) < 3
        T.append(pa[list(ta)]); C.append((230, 40, 40) if culled else (170, 170, 175)); B.append(a["bones"][ta[0]])
        if culled:
            nc += 1; c = pa[list(ta)].mean(0)
            if c[2] < 0.72: cb[(name, a["bones"][ta[0]], round(c[0], 1), round(c[1], 1), round(c[2], 1))] += 1
        else: nk += 1
    print(name, "kept", nk, "culled", nc)
    for k, n in cb.most_common(25): print("   ", k, n)
T = np.array(T); C = np.array(C, float)
render(T, C, look((0.35, -0.05, 0.62), (-0.75, 0.05, 0.42)), f"{O}/cull_door_l.png", fov=60, bg=(255, 0, 255))
render(T, C, look((-1.6, 0.0, 0.6), (-0.5, 0.05, 0.45)), f"{O}/cull_door_l_out.png", fov=50, bg=(255, 0, 255))
render(T, C, look((0.30, -0.35, 0.68), (-0.62, 0.55, 0.72)), f"{O}/cull_apil_l.png", fov=50, bg=(255, 0, 255))
