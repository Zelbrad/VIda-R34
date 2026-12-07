import sys, struct
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from stockdraw import decode_draw
A = Path(r"D:\Games\CarWork\allander")
gpu = (A / "allander_hi_gpu0.bin").read_bytes()
cpu = (A / "allander_hi_cpu0.bin").read_bytes() + (A / "allander_hi_cpu1.bin").read_bytes()
VBT, IBT, N = 0x6a028, 0x62188, 35
def p6(c):
    v, = struct.unpack_from("<Q", cpu, c); return v & 0x0fffffff if v >> 28 == 6 else None
res = {}
for k in range(N):
    vb, ib = p6(VBT + k * 0xa0), p6(IBT + k * 0x60)
    if vb is None or ib is None or vb + 0x80 > len(gpu) or ib + 12 > len(gpu) or gpu[vb:vb + 4] != b"\x42\x40\x00\x00": continue
    d = decode_draw(gpu, vb, ib)
    cnt = Counter(); bb = defaultdict(list)
    for t in d["tris"]:
        if len(set(t)) < 3: continue
        c = np.mean([d["pos"][i] for i in t], 0)
        b = d["bones"][t[0]]
        if 0x76 <= b <= 0x7f or (c[1] < -1.95 and c[2] < 0.15 and 0.2 < abs(c[0]) < 0.8):
            mat = d["raw"][t[0]][1][3]
            cnt[(b, mat)] += 1; bb[(b, mat)].append(c)
    if cnt:
        print(f"k{k} VB {vb:#x} IB {ib:#x}")
        for key, n in cnt.most_common(12):
            P_ = np.array(bb[key])
            print(f"   bone {key[0]:#05x} mat {key[1]:#04x} t={n:5d} X[{P_[:,0].min():+.3f},{P_[:,0].max():+.3f}] Y[{P_[:,1].min():+.3f},{P_[:,1].max():+.3f}] Z[{P_[:,2].min():+.3f},{P_[:,2].max():+.3f}]")
