"""For given stock VBs: per (bone, material) group, count, AABB and the most common bytes of each attribute slot."""
import struct, sys
from collections import Counter, defaultdict
from pathlib import Path
name = sys.argv[1]; vbs = [int(x, 16) for x in sys.argv[2:]]
gpu = Path(rf"D:\Games\CarWork\elegy\{name}_gpu0.bin").read_bytes()
for g in vbs:
    hdr = struct.unpack_from("<20I", gpu, g)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    st = {}
    for j, (idx, tag, o) in enumerate(slots):
        st[idx] = (o, (slots[j + 1][2] - o) // nv if j + 1 < len(slots) else (8 if idx == 17 else 4))
    bias = struct.unpack_from("<3f", gpu, g + 0x60); swz, = struct.unpack_from("<I", gpu, g + 0x6c); sc = struct.unpack_from("<3f", gpu, g + 0x70)
    groups = defaultdict(list)
    for v in range(nv):
        o, s = st[8] if 8 in st else (None, None)
        b = -1 if o is None else (gpu[g + o + v] if s == 1 else struct.unpack_from("<H", gpu, g + o + v * s)[0])
        m = gpu[g + st[1][0] + v * 4 + 3]
        groups[(b, m)].append(v)
    print(f"== VB {g:#x} nv={nv} slot strides { {k: s for k, (o, s) in st.items()} }")
    for (b, m), vl in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:12]:
        mn = [9, 9, 9]; mx = [-9, -9, -9]
        for v in vl:
            pw0, pw1 = struct.unpack_from("<2I", gpu, g + 0x80 + v * 8)
            a = sc[0] * (pw0 >> 8) + bias[0]; bb = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
            p = (c, bb, a) if swz == 0 else ((bb, c, a) if swz == 1 else (a, bb, c))
            for k in range(3): mn[k] = min(mn[k], p[k]); mx[k] = max(mx[k], p[k])
        attrs = []
        for idx in (1, 11, 12, 13, 3, 4, 14, 15, 6):
            if idx in st:
                o, s = st[idx]
                cnt = Counter(gpu[g + o + v * s: g + o + (v + 1) * s].hex() for v in vl)
                attrs.append(f"{idx}:{cnt.most_common(1)[0][0]}")
        print(f"  bone {b:#06x} mat {m:#04x} n={len(vl):5d} X[{mn[0]:+.2f},{mx[0]:+.2f}] Y[{mn[1]:+.2f},{mx[1]:+.2f}] Z[{mn[2]:+.2f},{mx[2]:+.2f}] {' '.join(attrs)}")
