"""Stock Elegy lamp bones: how attribute slots vary per vertex (distinct counts, sample by position)."""
import struct, sys
from collections import Counter, defaultdict
from pathlib import Path
gpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()
def load(g):
    hdr = struct.unpack_from("<20I", gpu, g)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    st = {}
    for j, (idx, tag, o) in enumerate(slots):
        st[idx] = (o, (slots[j + 1][2] - o) // nv if j + 1 < len(slots) else (8 if idx == 17 else 4))
    bias = struct.unpack_from("<3f", gpu, g + 0x60); swz, = struct.unpack_from("<I", gpu, g + 0x6c); sc = struct.unpack_from("<3f", gpu, g + 0x70)
    out = []
    for v in range(nv):
        o, s = st[8]
        b = struct.unpack_from("<H", gpu, g + o + v * s)[0]
        pw0, pw1 = struct.unpack_from("<2I", gpu, g + 0x80 + v * 8)
        a = sc[0] * (pw0 >> 8) + bias[0]; bb = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
        p = (c, bb, a) if swz == 0 else ((bb, c, a) if swz == 1 else (a, bb, c))
        at = {idx: gpu[g + o_ + v * s_: g + o_ + (v + 1) * s_] for idx, (o_, s_) in st.items() if idx not in (0, 8)}
        out.append((b, p, at))
    return out
if __name__ == "__main__":
    for vb, bones in ((0x6e00b0, (0x140, 0x142)), (0x767840, (0x141, 0x143))):
        vs = load(vb)
        for bone in bones:
            L = [x for x in vs if x[0] == bone]
            print(f"== VB {vb:#x} bone {bone:#x} n={len(L)}")
            for idx in (1, 2, 11, 12, 13, 3, 4, 14, 15):
                c = Counter(x[2][idx].hex() for x in L)
                print(f"  slot {idx:2d}: {len(c):4d} distinct  top {c.most_common(4)}")
            # u16 decode of slot 3 vs position
            for x in sorted(L, key=lambda x: x[1][2])[::max(1, len(L)//12)]:
                u0, u1 = struct.unpack("<2H", x[2][3]); w0, w1 = struct.unpack("<2H", x[2][4])
                print(f"   p=({x[1][0]:+.3f},{x[1][1]:+.3f},{x[1][2]:+.3f}) s3={x[2][3].hex()} ({u0},{u1}) s4={x[2][4].hex()} s14={x[2][14].hex()} s15={x[2][15].hex()}")
