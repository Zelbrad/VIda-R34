import sys
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
from stockdraw import *
gpu = (W / "elegy_hi_gpu0.bin").read_bytes()
d = decode_draw(gpu, 0x000000, 0x5f4c10)
print("k24 nv", d["nv"], "nt", len(d["tris"]))
cnt = Counter(); bb = defaultdict(lambda: [[9, 9, 9], [-9, -9, -9]])
for t in d["tris"]:
    b = d["bones"][t[0]]
    c = [sum(d["pos"][i][k] for i in t) / 3 for k in range(3)]
    inbay = abs(c[0]) < 0.75 and 0.85 < c[1] < 2.1 and c[2] > -0.15
    cnt[(b, inbay)] += 1
    if inbay:
        for k in range(3):
            bb[b][0][k] = min(bb[b][0][k], c[k]); bb[b][1][k] = max(bb[b][1][k], c[k])
for (b, inb), n in sorted(cnt.items(), key=lambda kv: -kv[1])[:50]:
    if inb:
        lo, hi = bb[b]
        print(f"bone {b:4d} {b:#05x} inbay {n:6d}  X[{lo[0]:+.2f},{hi[0]:+.2f}] Y[{lo[1]:+.2f},{hi[1]:+.2f}] Z[{lo[2]:+.2f},{hi[2]:+.2f}]")
