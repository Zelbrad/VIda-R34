import struct
from pathlib import Path

# === 1. Inspect ALL 12 streams of ganado_hi gpu+0x000000 (first 6 vertices of each stream) ===
gpu = Path(r"D:\Games\CarWork\ganado\ganado_hi_gpu0.bin").read_bytes()
hdr = struct.unpack_from("<20I", gpu, 0)
slots = [(idx, x & 0xff, (x >> 8) * 2) for idx, x in enumerate(hdr[:18]) if x]
slots_by_off = sorted(slots, key=lambda t: t[2])
nverts = (slots_by_off[1][2] - 0x80) // 8
print(f"=== ganado_hi gpu+0x000000 ({nverts:,} verts): {len(slots_by_off)} streams ===")
for k, (idx, tag, off) in enumerate(slots_by_off):
    nxt = slots_by_off[k+1][2] if k+1 < len(slots_by_off) else 0x2202a0
    stride = (nxt - off) // nverts
    samples = [gpu[off + i*stride : off + (i+1)*stride].hex() for i in range(6)]
    # Check unique values across first 1000 verts (e.g. bone indices or vertex colors have low cardinality!)
    uniq = len(set(gpu[off + i*stride : off + (i+1)*stride] for i in range(min(2000, nverts))))
    print(f"  slot[{idx:2d}] tag={tag:#04x} off={off:#08x} stride={stride} uniq2k={uniq:4d} | v0..v5={samples}")

# === 2. Catalog ALL 51 meshes of R34 skyline_hi.yft (with shader index, verts, tris, AABB, bone) ===
buf = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin").read_bytes()
def p5(off):
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

drw = p5(0x30)
sg = p5(drw + 0x10)
# ShaderGroup: +0x10 = Shaders pgObjectArray (ptr, cnt, cap)
sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
sh_off = sh_ptr & 0x0fffffff
sh_names = []
for si in range(sh_cnt):
    so = p5(sh_off + si * 8)
    # In GTA 5 grmShaderFX: +0x18 = Hash/NameHash, or let's print hash at +0x10/+0x18
    h1, h2 = struct.unpack_from("<II", buf, so + 0x10)
    sh_names.append((si, hex(h1), hex(h2)))

lod0 = p5(drw + 0x50)
ml_ptr, ml_cnt, _ = struct.unpack_from("<QHH", buf, lod0)
m_off = p5(ml_ptr & 0x0fffffff)
g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
g_off = g_ptr & 0x0fffffff
# ShaderMapping at m_off + 0x20 (ptr to u16[g_cnt])
sm_off = p5(m_off + 0x20)

print(f"\n=== R34 skyline_hi.yft: {g_cnt} geometries, {sh_cnt} shaders ===")
tot_v = tot_f = 0
for gi in range(g_cnt):
    go = p5(g_off + gi * 8)
    vb_off = p5(go + 0x18)
    ib_off = p5(go + 0x38)
    stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
    vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
    vd = p5(vb_off + 0x10)
    ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
    id_ = p5(ib_off + 0x10)
    sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0] if sm_off else -1
    # Compute AABB of this geometry
    xs, ys, zs = [], [], []
    for vi in range(vc):
        x, y, z = struct.unpack_from("<3f", buf, vd + vi * stride)
        xs.append(x); ys.append(y); zs.append(z)
    tot_v += vc; tot_f += ic // 3
    if ic // 3 >= 500 or gi < 10:
        print(f"  g[{gi:2d}] sh={sh_idx:2d} verts={vc:5d} tris={ic//3:5d} st={stride:2d} | X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}]")
print(f"R34 TOTAL: {tot_v:,} verts, {tot_f:,} tris")
