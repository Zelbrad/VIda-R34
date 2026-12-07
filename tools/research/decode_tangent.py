"""Test encodings of slot 11 (tangent) against slot 2 (oct10u normal) on stock Elegy vertices: a tangent is unit and perpendicular to the normal."""
import struct, math, sys
from pathlib import Path
gpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()
vb = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0x340880
hdr = struct.unpack_from("<20I", gpu, vb)
slots = sorted([(i, x & 0xff, (x >> 8) * 2) for i, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
nv = (slots[1][2] - 0x80) // 8
off = {i: o for i, t, o in slots}
def oct_dec(ux, uy):
    ox = ux / 1023 * 2 - 1; oy = uy / 1023 * 2 - 1; oz = 1 - abs(ox) - abs(oy)
    if oz < 0: ox, oy = (1 - abs(oy)) * (1 if ox >= 0 else -1), (1 - abs(ox)) * (1 if oy >= 0 else -1)
    l = math.sqrt(ox * ox + oy * oy + oz * oz) or 1
    return (ox / l, oy / l, oz / l)
def normal(v):
    w, = struct.unpack_from("<I", gpu, vb + off[2] + v * 4)
    return oct_dec(w & 0x3ff, (w >> 10) & 0x3ff)
def cands(w):
    out = {}
    out["oct10 lo"] = oct_dec(w & 0x3ff, (w >> 10) & 0x3ff)
    sn = lambda x: (x - 1024 if x >= 512 else x) / 511.0
    out["snorm101010"] = tuple(sn((w >> s) & 0x3ff) for s in (0, 10, 20))
    un = lambda x: x / 1023 * 2 - 1
    out["unorm101010"] = tuple(un((w >> s) & 0x3ff) for s in (0, 10, 20))
    out["oct10 hi"] = oct_dec((w >> 20) & 0x3ff, (w >> 10) & 0x3ff)
    return out
stats = {}
import random
random.seed(1)
for v in random.sample(range(nv), min(400, nv)):
    n = normal(v)
    w, = struct.unpack_from("<I", gpu, vb + off[11] + v * 4)
    for k, t in cands(w).items():
        l = math.sqrt(sum(x * x for x in t)) or 1
        d = abs(sum(a * b for a, b in zip(n, t))) / l
        s = stats.setdefault(k, [0, 0, 0.0])
        s[0] += 1; s[1] += d < 0.08; s[2] += abs(l - 1)
for k, (n_, ok, dl) in stats.items():
    print(f"{k:12s}: perpendicular to the normal in {ok}/{n_}, mean |len-1| {dl / n_:.3f}")
w, = struct.unpack_from("<I", gpu, vb + off[11]); print("example word", hex(w), "top 2 bits", w >> 30)
from collections import Counter
print("top-2-bit histogram:", Counter(struct.unpack_from("<I", gpu, vb + off[11] + v * 4)[0] >> 30 for v in range(nv)))
