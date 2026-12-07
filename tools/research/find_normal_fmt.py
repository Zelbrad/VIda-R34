import math, struct
from pathlib import Path

gpu = Path(r"D:\Games\CarWork\ganado\ganado_hi_gpu0.bin").read_bytes()
bias = struct.unpack_from("<3f", gpu, 0x60)
scale = struct.unpack_from("<3f", gpu, 0x70)
def get_pos(vi):
    w0, w1 = struct.unpack_from("<2I", gpu, 0x80 + vi*8)
    return (scale[0]*(w0>>8)+bias[0], scale[1]*(((w1&0xffff)<<8)|(w0&0xff))+bias[1], scale[2]*(w1>>16)+bias[2])
def norm(v):
    l = math.sqrt(sum(c*c for c in v))
    return tuple(c/l for c in v) if l > 1e-9 else (0,0,0)

ib = 0x5170a0
nm = struct.unpack_from("<I", gpu, ib)[0] & 0x1ffff
nt = struct.unpack_from("<I", gpu, ib + 4)[0]
pt_off = ib + 12 + nm * 16
vi_off = pt_off + nt * 4

samples = []
for t in range(0, nt, 150):
    packed, = struct.unpack_from("<I", gpu, pt_off + t*4)
    i0, i1, i2 = packed & 0x7f, (packed >> 7) & 0x7f, (packed >> 14) & 0x7f
    mid = (packed >> 21) & 0x7ff
    m0, m1 = struct.unpack_from("<2I", gpu, ib + 12 + mid*16)
    bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
    v0, v1, v2 = [struct.unpack_from("<H", gpu, vi_off + (bvi + k)*2)[0] for k in (i0, i1, i2)]
    p0, p1, p2 = get_pos(v0), get_pos(v1), get_pos(v2)
    e1 = tuple(p1[k]-p0[k] for k in range(3))
    e2 = tuple(p2[k]-p0[k] for k in range(3))
    fn = norm((e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0]))
    if fn == (0,0,0): continue
    u2, = struct.unpack_from("<I", gpu, 0x048950 + v0*4)
    u11, = struct.unpack_from("<I", gpu, 0x06cdb8 + v0*4)
    samples.append((fn, u2, u11))

def oct_dec(x, y):
    z = 1.0 - abs(x) - abs(y)
    if z < 0:
        x, y = (1.0 - abs(y)) * (1 if x >= 0 else -1), (1.0 - abs(x)) * (1 if y >= 0 else -1)
    return norm((x, y, z))

def s_bits(val, bits):
    m = 1 << (bits - 1)
    return (val - (1 << bits) if val >= m else val) / float(m - 1)

def u_bits(val, bits):
    return (val / float((1 << bits) - 1)) * 2.0 - 1.0

decoders = {
    "s2_oct12u_0_12":     lambda u2, u11: oct_dec(u_bits(u2 & 0xfff, 12), u_bits((u2 >> 12) & 0xfff, 12)),
    "s2_oct12s_0_12":     lambda u2, u11: oct_dec(s_bits(u2 & 0xfff, 12), s_bits((u2 >> 12) & 0xfff, 12)),
    "s2_oct11u_0_11":     lambda u2, u11: oct_dec(u_bits(u2 & 0x7ff, 11), u_bits((u2 >> 11) & 0x7ff, 11)),
    "s2_oct10u_0_10":     lambda u2, u11: oct_dec(u_bits(u2 & 0x3ff, 10), u_bits((u2 >> 10) & 0x3ff, 10)),
    "s2_oct10u_10_20":    lambda u2, u11: oct_dec(u_bits((u2 >> 10) & 0x3ff, 10), u_bits((u2 >> 20) & 0x3ff, 10)),
    "s2_10u_zyx":         lambda u2, u11: norm((u_bits((u2>>20)&0x3ff,10), u_bits((u2>>10)&0x3ff,10), u_bits(u2&0x3ff,10))),
    "s2_10s_xyz":         lambda u2, u11: norm((s_bits(u2&0x3ff,10), s_bits((u2>>10)&0x3ff,10), s_bits((u2>>20)&0x3ff,10))),
    "s2_10s_zyx":         lambda u2, u11: norm((s_bits((u2>>20)&0x3ff,10), s_bits((u2>>10)&0x3ff,10), s_bits(u2&0x3ff,10))),
    "s2_11_11_10u":       lambda u2, u11: norm((u_bits(u2&0x7ff,11), u_bits((u2>>11)&0x7ff,11), u_bits((u2>>22)&0x3ff,10))),
    "s2_11_11_10s":       lambda u2, u11: norm((s_bits(u2&0x7ff,11), s_bits((u2>>11)&0x7ff,11), s_bits((u2>>22)&0x3ff,10))),
    "s2_10_11_11u":       lambda u2, u11: norm((u_bits(u2&0x3ff,10), u_bits((u2>>10)&0x7ff,11), u_bits((u2>>21)&0x7ff,11))),
    "s2_8s_xyz":          lambda u2, u11: norm((s_bits(u2&0xff,8), s_bits((u2>>8)&0xff,8), s_bits((u2>>16)&0xff,8))),
    "s2_8u_xyz":          lambda u2, u11: norm((u_bits(u2&0xff,8), u_bits((u2>>8)&0xff,8), u_bits((u2>>16)&0xff,8))),
    "s2_10u_xzy":         lambda u2, u11: norm((u_bits(u2&0x3ff,10), u_bits((u2>>20)&0x3ff,10), u_bits((u2>>10)&0x3ff,10))),
    "s2_10u_yxz":         lambda u2, u11: norm((u_bits((u2>>10)&0x3ff,10), u_bits(u2&0x3ff,10), u_bits((u2>>20)&0x3ff,10))),
    "s2_10u_zxy":         lambda u2, u11: norm((u_bits((u2>>20)&0x3ff,10), u_bits(u2&0x3ff,10), u_bits((u2>>10)&0x3ff,10))),
    "s2_10u_yzx":         lambda u2, u11: norm((u_bits((u2>>10)&0x3ff,10), u_bits((u2>>20)&0x3ff,10), u_bits(u2&0x3ff,10))),
    "s11_oct12u_0_12":    lambda u2, u11: oct_dec(u_bits(u11 & 0xfff, 12), u_bits((u11 >> 12) & 0xfff, 12)),
    "s11_10u_zyx":        lambda u2, u11: norm((u_bits((u11>>20)&0x3ff,10), u_bits((u11>>10)&0x3ff,10), u_bits(u11&0x3ff,10))),
    "s11_10s_xyz":        lambda u2, u11: norm((s_bits(u11&0x3ff,10), s_bits((u11>>10)&0x3ff,10), s_bits((u11>>20)&0x3ff,10))),
    "s11_11_11_10s":      lambda u2, u11: norm((s_bits(u11&0x7ff,11), s_bits((u11>>11)&0x7ff,11), s_bits((u11>>22)&0x3ff,10))),
}

# Also test Q-tangent with all 4 quaternion conventions (xyzw vs wxyz, signed vs unsigned, col0/1/2)
inv_s2 = 1.0 / math.sqrt(2.0)
def test_qt(u, signed, mode, col):
    fn_bit = (lambda x: s_bits(x, 10) * inv_s2) if signed else (lambda x: u_bits(x, 10) * inv_s2)
    a, b, c = fn_bit(u & 0x3ff), fn_bit((u >> 10) & 0x3ff), fn_bit((u >> 20) & 0x3ff)
    idx = (u >> 30) & 3
    w = math.sqrt(max(0.0, 1.0 - a*a - b*b - c*c))
    q = [a, b, c]
    if mode == 0: q.insert(idx, w)
    else: q.insert(3 - idx, w)
    qx, qy, qz, qw = q
    if col == 0: return (1-2*(qy*qy+qz*qz), 2*(qx*qy+qz*qw), 2*(qx*qz-qy*qw))
    if col == 1: return (2*(qx*qy-qz*qw), 1-2*(qx*qx+qz*qz), 2*(qy*qz+qx*qw))
    return (2*(qx*qz+qy*qw), 2*(qy*qz-qx*qw), 1-2*(qx*qx+qy*qy))

for name, fn in decoders.items():
    ds = [abs(sum(a*b for a,b in zip(f, fn(u2, u11)))) for f, u2, u11 in samples]
    m = sum(ds)/len(ds)
    if m > 0.72:
        print(f"  STRONG {name:20s}: mean |dot| = {m:.4f}")

best_qt = []
for src_i, sname in ((1, "s2"), (2, "s11")):
    for signed in (False, True):
        for mode in (0, 1):
            for col in (0, 1, 2):
                ds = [abs(sum(a*b for a,b in zip(s[0], test_qt(s[src_i], signed, mode, col)))) for s in samples]
                m = sum(ds)/len(ds)
                if m > 0.75:
                    best_qt.append((m, f"{sname}_qt(signed={signed},mode={mode},col={col})"))
for m, nm in sorted(best_qt, reverse=True)[:8]:
    print(f"  QT     {nm:42s}: mean |dot| = {m:.4f}")

# Print bit-value histograms of top bits of s2 and s11 to see exact packing!
from collections import Counter
print("s2  bits[30..31]:", Counter((s[1] >> 30) & 3 for s in samples))
print("s2  bits[28..31]:", Counter((s[1] >> 28) & 15 for s in samples))
print("s11 bits[28..31]:", Counter((s[2] >> 28) & 15 for s in samples))
