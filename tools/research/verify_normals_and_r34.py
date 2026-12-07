import math, struct
from pathlib import Path

# 1. Check signed dot product of s2_oct10u_0_10 vs geometric face normal on ganado_hi
gpu = Path(r"D:\Games\CarWork\ganado\ganado_hi_gpu0.bin").read_bytes()
bias = struct.unpack_from("<3f", gpu, 0x60)
scale = struct.unpack_from("<3f", gpu, 0x70)
def get_pos(vi):
    w0, w1 = struct.unpack_from("<2I", gpu, 0x80 + vi*8)
    return (scale[0]*(w0>>8)+bias[0], scale[1]*(((w1&0xffff)<<8)|(w0&0xff))+bias[1], scale[2]*(w1>>16)+bias[2])
def norm(v):
    l = math.sqrt(sum(c*c for c in v))
    return tuple(c/l for c in v) if l > 1e-9 else (0,0,0)
def oct_dec(u):
    x = ((u & 0x3ff) / 1023.0) * 2.0 - 1.0
    y = (((u >> 10) & 0x3ff) / 1023.0) * 2.0 - 1.0
    z = 1.0 - abs(x) - abs(y)
    if z < 0:
        x, y = (1.0 - abs(y)) * (1 if x >= 0 else -1), (1.0 - abs(x)) * (1 if y >= 0 else -1)
    return norm((x, y, z))

ib = 0x5170a0
nm = struct.unpack_from("<I", gpu, ib)[0] & 0x1ffff
nt = struct.unpack_from("<I", gpu, ib + 4)[0]
pt_off = ib + 12 + nm * 16
vi_off = pt_off + nt * 4

sdots = []
for t in range(0, nt, 100):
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
    n = oct_dec(u2)
    sdots.append(sum(a*b for a,b in zip(fn, n)))
print(f"ganado_hi signed dot(cross(p1-p0,p2-p0), oct10u): mean={sum(sdots)/len(sdots):+.4f} (pos={sum(d>0 for d in sdots)}/{len(sdots)})")

# 2. Check R34 skyline_hi.yft vertex declaration (normal offset & triangle winding!)
buf = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin").read_bytes()
def p5(off):
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

drw = p5(0x30)
lod0 = p5(drw + 0x50)
ml_ptr, _, _ = struct.unpack_from("<QHH", buf, lod0)
m_off = p5(ml_ptr & 0x0fffffff)
g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
g_off = g_ptr & 0x0fffffff

# Check g[3] (stride=52, painted body!) vertex fields
g3 = p5(g_off + 3 * 8)
vb3 = p5(g3 + 0x18)
ib3 = p5(g3 + 0x38)
stride = struct.unpack_from("<H", buf, vb3 + 0x08)[0]
vd = p5(vb3 + 0x10)
id_ = p5(ib3 + 0x10)
v0, v1, v2 = struct.unpack_from("<3H", buf, id_)
p0 = struct.unpack_from("<3f", buf, vd + v0*stride)
p1 = struct.unpack_from("<3f", buf, vd + v1*stride)
p2 = struct.unpack_from("<3f", buf, vd + v2*stride)
e1 = tuple(p1[k]-p0[k] for k in range(3))
e2 = tuple(p2[k]-p0[k] for k in range(3))
fn = norm((e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0]))
print(f"\nR34 g[3] stride={stride} tri0 face_n=({fn[0]:+.3f},{fn[1]:+.3f},{fn[2]:+.3f})")
# Check which 12-byte float3 offset in stride=52 is the normal (length ~ 1.0 and aligned with fn)
for off in range(0, stride - 11, 4):
    f3 = struct.unpack_from("<3f", buf, vd + v0*stride + off)
    l = math.sqrt(sum(c*c for c in f3))
    if 0.9 < l < 1.1:
        dp = sum(a*b for a,b in zip(fn, f3))
        print(f"  candidate normal @ +{off:2d}: ({f3[0]:+.3f},{f3[1]:+.3f},{f3[2]:+.3f}) len={l:.3f} dot(fn)={dp:+.3f}")
# Also check R34 shader names from ShaderGroup to know which g[i] is body vs glass vs chrome vs trim vs interior!
sg = p5(drw + 0x10)
sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
sh_off = sh_ptr & 0x0fffffff
# In GTA 5 grmShaderFX: +0x00 = Params ptr, +0x08 = NameHash, +0x10 = FileNameHash (or strings in shader params)
# Let's check what GTA 5 shader hashes match common vehicle shaders!
def joaat(s):
    h = 0
    for b in s.lower().encode():
        h = (h + b) & 0xffffffff
        h = (h + ((h << 10) & 0xffffffff)) & 0xffffffff
        h ^= (h >> 6)
    h = (h + ((h << 3) & 0xffffffff)) & 0xffffffff
    h ^= (h >> 11)
    h = (h + ((h << 15) & 0xffffffff)) & 0xffffffff
    return h
known_sh = {joaat(s): s for s in [
    "vehicle_paint1", "vehicle_paint2", "vehicle_paint3", "vehicle_paint4", "vehicle_paint5", "vehicle_paint6", "vehicle_paint7",
    "vehicle_vehglass", "vehicle_vehglass_inner", "vehicle_mesh", "vehicle_mesh2_enveff", "vehicle_interior", "vehicle_interior2",
    "vehicle_lights", "vehicle_lightsemissive", "vehicle_tire", "vehicle_generic_smallspecmap", "vehicle_chrome", "vehicle_badges",
    "vehicle_dash_emissive", "vehicle_decal", "vehicle_decal2", "vehicle_licenseplate", "vehicle_shuts", "vehicle_metalgrey",
    "vehicle_paint1_enveff", "vehicle_paint3_enveff", "vehicle_generic_detail2", "vehicle_mesh_enveff", "vehicle_track"
]}
print(f"\nR34 ShaderGroup ({sh_cnt} shaders):")
for si in range(sh_cnt):
    so = p5(sh_off + si * 8)
    u = struct.unpack_from("<8I", buf, so)
    found = [known_sh[x] for x in u if x in known_sh]
    if found or si < 16:
        print(f"  sh[{si:2d}]: {found if found else [hex(x) for x in u[:6]]}")
