import sys
sys.path.insert(0, r"D:\Games\CarWork\claude\slots")
from collections import Counter
from stockdraw import decode_draw, W
gpu = (W / "elegy_hi_gpu0.bin").read_bytes()
for name, vb, ib in (("k15", 0x340880, 0x70ef50), ("k24", 0x000000, 0x5f4c10), ("k0", 0x6afa20, 0x7e4570)):
    d = decode_draw(gpu, vb, ib)
    idx = [i for i, r in enumerate(d["raw"]) if r[1][3] == 0x00]
    print(f"== {name}: {len(idx)} paint verts")
    for s in (1, 3, 4, 11, 12, 13, 14, 15):
        if s not in d["raw"][0]: continue
        c = Counter(d["raw"][i][s].hex() for i in idx)
        print(f"  slot {s:2d}: {len(c):5d} distinct; top {c.most_common(4)}")
