import math, struct
from pathlib import Path

work = Path(r"D:\Games\CarWork\ganado")
cpu = (work / "ganado_hi_cpu0.bin").read_bytes() + (work / "ganado_hi_cpu1.bin").read_bytes()
gpu = (work / "ganado_hi_gpu0.bin").read_bytes()

# 1. Pair EVERY meshlet IB to its VB by checking max_vertex_index vs VB vertex counts!
vbs = {}
for coff in range(0, len(cpu) - 8, 8):
    v, = struct.unpack_from("<Q", cpu, coff)
    if (v >> 28) == 6 and (v & 0x0fffffff) < len(gpu):
        goff = v & 0x0fffffff
        if gpu[goff:goff+4] == b"\x42\x40\x00\x00":
            hdr = struct.unpack_from("<20I", gpu, goff)
            offs = sorted((x >> 8) * 2 for x in hdr[1:18] if x != 0)
            nv = (offs[0] - 0x80) // 8 if offs and offs[0] > 0x80 else 0
            vbs[goff] = (coff, nv)

print("=== VB <-> MESHLET IB PAIRING ===")
for coff in range(0, len(cpu) - 8, 8):
    v, = struct.unpack_from("<Q", cpu, coff)
    if (v >> 28) == 6 and (v & 0x0fffffff) < len(gpu):
        ib = v & 0x0fffffff
        if gpu[ib:ib+4] == b"\x42\x40\x00\x00": continue
        w0, w1, w2 = struct.unpack_from("<3I", gpu, ib)
        nm, nt = w0 & 0x1ffff, w1
        if nt == 0 or nm == 0 or nm > 4096: continue
        m_off = ib + 12
        pt_off = m_off + nm * 16
        vi_off = pt_off + nt * 4
        # Scan vertex indices up to w2
        max_vi = max(struct.unpack_from(f"<{w2}H", gpu, vi_off))
        # Find VB whose nv == max_vi + 1 (or closest >= max_vi + 1)
        exact = [g for g, (_, nv) in vbs.items() if nv == max_vi + 1]
        close = [g for g, (_, nv) in vbs.items() if max_vi < nv <= max_vi + 32]
        # Total size of IB blob: 12 + nm*16 + nt*4 + w2*2
        ib_bytes = 12 + nm*16 + nt*4 + w2*2
        print(f"  IB gpu+{ib:#08x} ({ib_bytes:7d} B, nm={nm:3d}, tris={nt:5d}, vi={w2:5d}, max_v={max_vi:5d}) -> VB exact={[hex(x) for x in exact]} close={[hex(x) for x in close]}")

# 2. Decode exact normal encoding in slot[2] (0x21 @ 0x48950) and slot[11] (0x27 @ 0x6cdb8)
# Compute real geometric face normals for first 20 triangles of gpu+0x000000 / gpu+0x5170a0!
bias = struct.unpack_from("<3f", gpu, 0x60)
scale = struct.unpack_from("<3f", gpu, 0x70)
def get_pos(vi):
    w0, w1 = struct.unpack_from("<2I", gpu, 0x80 + vi*8)
    q0 = w0 >> 8
    q1 = ((w1 & 0xffff) << 8) | (w0 & 0xff)
    q2 = w1 >> 16
    return (scale[0]*q0 + bias[0], scale[1]*q1 + bias[1], scale[2]*q2 + bias[2])

def norm(v):
    l = math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
    return (v[0]/l, v[1]/l, v[2]/l) if l > 1e-9 else (0,0,0)

def dec_r10g10b10a2_snorm(u):
    def s10(x): return (x - 1024 if x >= 512 else x) / 511.0
    return (s10(u & 0x3ff), s10((u >> 10) & 0x3ff), s10((u >> 20) & 0x3ff), u >> 30)

def dec_r10g10b10a2_unorm(u):
    return ((u & 0x3ff)/511.5 - 1.0, ((u >> 10) & 0x3ff)/511.5 - 1.0, ((u >> 20) & 0x3ff)/511.5 - 1.0, u >> 30)

def dec_oct16_snorm(u):
    a = struct.unpack("<h", struct.pack("<H", u & 0xffff))[0] / 32767.0
    b = struct.unpack("<h", struct.pack("<H", u >> 16))[0] / 32767.0
    z = 1.0 - abs(a) - abs(b)
    if z < 0:
        a, b = (1.0 - abs(b)) * (1 if a >= 0 else -1), (1.0 - abs(a)) * (1 if b >= 0 else -1)
    return norm((a, b, z))

def dec_oct16_unorm(u):
    a = (u & 0xffff) / 32767.5 - 1.0
    b = (u >> 16) / 32767.5 - 1.0
    z = 1.0 - abs(a) - abs(b)
    if z < 0:
        a, b = (1.0 - abs(b)) * (1 if a >= 0 else -1), (1.0 - abs(a)) * (1 if b >= 0 else -1)
    return norm((a, b, z))

def dec_r11g11b10_snorm(u):
    def s(x, bits):
        m = 1 << (bits - 1)
        return (x - (1 << bits) if x >= m else x) / float(m - 1)
    return (s(u & 0x7ff, 11), s((u >> 11) & 0x7ff, 11), s((u >> 22) & 0x3ff, 10))

ib = 0x5170a0
nm = struct.unpack_from("<I", gpu, ib)[0] & 0x1ffff
nt = struct.unpack_from("<I", gpu, ib + 4)[0]
pt_off = ib + 12 + nm * 16
vi_off = pt_off + nt * 4

print("\n=== NORMAL ENCODING CHECK (first 10 non-degenerate tris of gpu+0x000000) ===")
shown = 0
for t in range(0, nt, 500):
    packed, = struct.unpack_from("<I", gpu, pt_off + t*4)
    i0, i1, i2 = packed & 0x7f, (packed >> 7) & 0x7f, (packed >> 14) & 0x7f
    mid = (packed >> 21) & 0x7ff
    m0, m1 = struct.unpack_from("<2I", gpu, ib + 12 + mid*16)
    bvi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
    v0, v1, v2 = [struct.unpack_from("<H", gpu, vi_off + (bvi + k)*2)[0] for k in (i0, i1, i2)]
    p0, p1, p2 = get_pos(v0), get_pos(v1), get_pos(v2)
    e1 = (p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2])
    e2 = (p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2])
    fn = norm((e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0]))
    if fn == (0,0,0): continue
    u_s2, = struct.unpack_from("<I", gpu, 0x048950 + v0*4)
    u_s11, = struct.unpack_from("<I", gpu, 0x06cdb8 + v0*4)
    print(f"  v={v0:5d} face_n=({fn[0]:+.2f},{fn[1]:+.2f},{fn[2]:+.2f})")
    print(f"    s2={u_s2:08x} | 10sn={tuple(round(x,2) for x in dec_r10g10b10a2_snorm(u_s2)[:3])} | 10un={tuple(round(x,2) for x in dec_r10g10b10a2_unorm(u_s2)[:3])} | octU={tuple(round(x,2) for x in dec_oct16_unorm(u_s2))} | 11sn={tuple(round(x,2) for x in dec_r11g11b10_snorm(u_s2))}")
    print(f"    s11={u_s11:08x} | 10sn={tuple(round(x,2) for x in dec_r10g10b10a2_snorm(u_s11)[:3])} | 10un={tuple(round(x,2) for x in dec_r10g10b10a2_unorm(u_s11)[:3])} | octU={tuple(round(x,2) for x in dec_oct16_unorm(u_s11))}")
    shown += 1
    if shown >= 8: break
