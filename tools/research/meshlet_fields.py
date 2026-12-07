"""Stock elegy_hi draws: relate meshlet header fields to the meshlet's bone and to its vertex bounds."""
import struct, sys
from collections import Counter, defaultdict
from pathlib import Path
gpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()
def f16(h): return struct.unpack("<e", struct.pack("<H", h))[0]
def run(vb, ib, label):
    hdr = struct.unpack_from("<20I", gpu, vb)
    slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    nv = (slots[1][2] - 0x80) // 8
    st = {idx: (o, (slots[j + 1][2] - o) // nv if j + 1 < len(slots) else 4) for j, (idx, tag, o) in enumerate(slots)}
    bo, bs = st[8]
    bias = struct.unpack_from("<3f", gpu, vb + 0x60); swz, = struct.unpack_from("<I", gpu, vb + 0x6c); sc = struct.unpack_from("<3f", gpu, vb + 0x70)
    def pos(v):
        pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + v * 8)
        a = sc[0] * (pw0 >> 8) + bias[0]; b = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
        return (c, b, a) if swz == 0 else ((b, c, a) if swz == 1 else (a, b, c))
    bone = lambda v: gpu[vb + bo + v] if bs == 1 else struct.unpack_from("<H", gpu, vb + bo + v * bs)[0]
    w0, nt, vi = struct.unpack_from("<3I", gpu, ib); nm = w0 & 0x1ffff
    mb = ib + 12; vib = mb + nm * 16 + nt * 4
    print(f"== {label} VB {vb:#x} swz={swz} bias={tuple(round(x,3) for x in bias)} w0={w0:#x}")
    bylow = defaultdict(Counter)
    for m in range(nm):
        m0, m1, m2, m3 = struct.unpack_from("<4I", gpu, mb + m * 16)
        nvm = (m0 & 0x7f) + 1; bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
        vs = [struct.unpack_from("<H", gpu, vib + (bvi + k) * 2)[0] for k in range(nvm)]
        bones = Counter(bone(v) for v in vs); P = [pos(v) for v in vs]
        lo = [min(p[k] for p in P) for k in range(3)]; hi = [max(p[k] for p in P) for k in range(3)]
        ctr = [(lo[k] + hi[k]) / 2 for k in range(3)]; rad = max(sum((p[k] - ctr[k]) ** 2 for k in range(3)) ** 0.5 for p in P)
        b = bones.most_common(1)[0][0]
        bylow[b][m3 & 0xfff] += 1
        if m < 6:
            print(f"  m{m:3d} bone={b:#x} ctr=({ctr[0]:+.2f},{ctr[1]:+.2f},{ctr[2]:+.2f}) r={rad:.3f} m0hi={m0>>16:#06x}(f16 {f16(m0>>16):.3f}) "
                  f"m2={m2:#010x} [{m2&0x3ff},{(m2>>10)&0x3ff},{(m2>>20)&0x3ff},{m2>>30}] m3={m3:#010x} [lo12 {m3&0xfff:#x}, hi {m3>>12:#x}]")
    print("  bone -> m3 low12 counts:", {hex(b): dict(c) for b, c in bylow.items()})
run(0x6afa20, 0x7e4570, "HI k0 door panels")
run(0x67bc40, 0x7fbdf0, "HI k3 door cards")
run(0x423d60, 0x734f50, "HI k26 interior (steering 0xab)")
run(0x340880, 0x70ef50, "HI paint (hood 0xb / boot 0x17)")
