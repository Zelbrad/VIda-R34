"""Per stock draw: VB location, vert bbox, bones, mats (VB only; IB may be in gpu1)."""
import struct, sys
from collections import Counter
from pathlib import Path
W = Path(r"D:\Games\CarWork\elegy")
name = sys.argv[1]
cpu = (W / f"{name}_cpu0.bin").read_bytes() + (W / f"{name}_cpu1.bin").read_bytes()
gpu = (W / f"{name}_gpu0.bin").read_bytes()
VBT, IBT, N = {"elegy_hi": (0x59338, 0x4fd28, 35), "elegy_mid": (0x67e98, 0x58fb8, 66)}[name]
def p6(c):
    v, = struct.unpack_from("<Q", cpu, c); return v & 0x0fffffff if v >> 28 == 6 else None
for k in range(N):
    vb, ib = p6(VBT + k * 0xa0), p6(IBT + k * 0x60)
    if vb is None or vb + 0x80 > len(gpu) or gpu[vb:vb + 4] != b"\x42\x40\x00\x00":
        print(f"k{k:2d} VB in gpu1"); continue
    hdr = struct.unpack_from("<20I", gpu, vb)
    sl = sorted([(i, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[1])
    nv = (sl[1][1] - 0x80) // 8
    st = {}
    for j, (idx, o) in enumerate(sl):
        st[idx] = (o, (sl[j + 1][1] - o) // nv if j + 1 < len(sl) else (8 if idx == 17 else 4))
    end = max(o + nv * s for o, s in st.values())
    bias = struct.unpack_from("<3f", gpu, vb + 0x60); swz, = struct.unpack_from("<I", gpu, vb + 0x6c); sc = struct.unpack_from("<3f", gpu, vb + 0x70)
    P = []
    for v in range(nv):
        pw0, pw1 = struct.unpack_from("<2I", gpu, vb + 0x80 + v * 8)
        a = sc[0] * (pw0 >> 8) + bias[0]; b = sc[1] * (((pw1 & 0xffff) << 8) | (pw0 & 0xff)) + bias[1]; c = sc[2] * (pw1 >> 16) + bias[2]
        P.append((c, b, a) if swz == 0 else ((b, c, a) if swz == 1 else (a, b, c)))
    xs, ys, zs = zip(*P)
    bones = Counter()
    if 8 in st:
        o, s_ = st[8]
        for v in range(nv): bones[gpu[vb + o + v] if s_ == 1 else struct.unpack_from("<H", gpu, vb + o + v * s_)[0]] += 1
    mats = Counter(gpu[vb + st[1][0] + v * st[1][1] + 3] for v in range(nv)) if 1 in st else Counter()
    ibloc = "gpu0" if ib is not None and ib + 12 <= len(gpu) else "gpu1"
    print(f"k{k:2d} VB {vb:#08x} size {end:#x} nv {nv:5d} IB {ibloc} X[{min(xs):+.2f},{max(xs):+.2f}] Y[{min(ys):+.2f},{max(ys):+.2f}] Z[{min(zs):+.2f},{max(zs):+.2f}] bones {[hex(b) for b, _ in bones.most_common(4)]} mats {[hex(m) for m, _ in mats.most_common(3)]}")
