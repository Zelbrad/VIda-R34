"""Decode a stock Elegy draw (VB + meshlet IB) into triangles with per-vertex pos, normal, bones, raw slots."""
import struct, math
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
W = Path(r"D:\Games\CarWork\elegy")

def oct10u_decode(w):
    u = (w & 0x3ff) / 1023.0 * 2 - 1; v = ((w >> 10) & 0x3ff) / 1023.0 * 2 - 1
    z = 1 - abs(u) - abs(v)
    if z < 0:
        u, v = (1 - abs(v)) * (1 if u >= 0 else -1), (1 - abs(u)) * (1 if v >= 0 else -1)
    l = math.sqrt(u * u + v * v + z * z) or 1
    return (u / l, v / l, z / l)

def decode_draw(gpu, vb, ib):
    hdr = struct.unpack_from("<20I", gpu, vb)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    st = {}
    for j, (idx, tag, o) in enumerate(slots):
        st[idx] = (o, (slots[j + 1][2] - o) // nv if j + 1 < len(slots) else (8 if idx == 17 else 4))
    bias = struct.unpack_from("<3f", gpu, vb + 0x60); swz, = struct.unpack_from("<I", gpu, vb + 0x6c); sc = struct.unpack_from("<3f", gpu, vb + 0x70)
    pos, raw, bones = [], [], []
    for v in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + v * 8)
        a = sc[0] * (pw0 >> 8) + bias[0]; bb = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
        pos.append((c, bb, a) if swz == 0 else ((bb, c, a) if swz == 1 else (a, bb, c)))
        r = {idx: bytes(gpu[vb + o + v * s: vb + o + (v + 1) * s]) for idx, (o, s) in st.items()}
        raw.append(r)
        if 8 in st:
            o, s = st[8]
            bones.append(gpu[vb + o + v] if s == 1 else struct.unpack_from("<H", gpu, vb + o + v * s)[0])
        else:
            bones.append(0)
    norms = [oct10u_decode(struct.unpack("<I", r[2])[0]) if 2 in r else (0.0, 0.0, 1.0) for r in raw]
    w0, nt, vi = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    m_base = ib + 12; pt_base = m_base + nm * 16; vi_base = pt_base + nt * 4
    tris = []
    for t in range(nt):
        p, = struct.unpack_from("<I", gpu, pt_base + t * 4)
        i0, i1, i2, mid = p & 0x7f, (p >> 7) & 0x7f, (p >> 14) & 0x7f, (p >> 21) & 0x7ff
        m0, m1 = struct.unpack_from("<2I", gpu, m_base + mid * 16)
        bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        tri = tuple(struct.unpack_from("<H", gpu, vi_base + (bvi + l) * 2)[0] for l in (i0, i1, i2))
        tris.append(tri)
    return dict(pos=pos, norms=norms, raw=raw, bones=bones, tris=tris, slots=st, nv=nv)
