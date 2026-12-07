"""Preview of the four-ray vote on the stock HI interior draws (red = would be culled)."""
import sys
sys.path.insert(0, r"D:\Games\CarWork"); sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
import numpy as np
import pack_r34_into_elegy as P
from stockdraw import decode_draw, W
from render import render, look
O = r"renders"
pk = (W / "elegy_hi_gpu0_r34.bin").read_bytes(); st = (W / "elegy_hi_gpu0.bin").read_bytes()
shell = np.concatenate([P.draw_tris(pk, vb, ib) for vb, ib in P.HI_SHELL])
T, C = [], []
for vb, ib in P.HI_INTERIOR_CULL:
    d = decode_draw(st, vb, ib); pos = np.array(d["pos"], dtype=np.float64)
    out = P.outside_shell(pos, shell)
    n = 0
    for t in d["tris"]:
        if len(set(t)) < 3: continue
        tp = pos[list(t)]
        cut = tp[:, 2].max() > P.INT_CUT_Z; o = out[list(t)].any()
        n += o and not cut
        T.append(tp); C.append((230, 40, 40) if (cut or o) else (170, 170, 175))
    print(hex(vb), "outside (below the cut):", n)
T = np.array(T); C = np.array(C, float)
render(T, C, look((0.35, -0.05, 0.62), (-0.75, 0.05, 0.42)), f"{O}/vote_door_l.png", fov=60, bg=(255, 0, 255))
render(T, C, look((0.30, -0.35, 0.68), (-0.62, 0.55, 0.72)), f"{O}/vote_apil_l.png", fov=50, bg=(255, 0, 255))
# kept-only, with the R34 shell, from outside: anything poking out shows
K = T[(C[:, 0] < 200)]
allT = np.concatenate([shell, K]); allC = np.concatenate([np.tile([200, 200, 205], (len(shell), 1)), np.tile([40, 200, 60], (len(K), 1))]).astype(float)
render(allT, allC, look((3.2, 0.2, 0.9), (0.0, -0.1, 0.4)), f"{O}/vote_out_side.png", fov=55, bg=(255, 0, 255))
render(allT, allC, look((-1.4, 0.9, 1.05), (-0.2, -0.2, 0.45)), f"{O}/vote_out_window.png", fov=50, bg=(255, 0, 255))
render(allT, allC, look((-2.4, -3.4, 1.3), (0.0, -0.6, 0.45)), f"{O}/vote_out_rear34.png", fov=45, bg=(255, 0, 255))
