import math, struct
from pathlib import Path

buf = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin").read_bytes()
def p5(off):
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

drw = p5(0x30)
sg = p5(drw + 0x10)
sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
sh_off = sh_ptr & 0x0fffffff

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
    "vehicle_paint1","vehicle_paint2","vehicle_paint3","vehicle_paint4","vehicle_paint5","vehicle_paint6","vehicle_paint7",
    "vehicle_vehglass","vehicle_vehglass_inner","vehicle_mesh","vehicle_interior","vehicle_interior2",
    "vehicle_lights","vehicle_lightsemissive","vehicle_tire","vehicle_chrome","vehicle_badges",
    "vehicle_dash_emissive","vehicle_decal","vehicle_licenseplate","vehicle_shuts","vehicle_metalgrey",
]}
sh_map = {}
for si in range(sh_cnt):
    so = p5(sh_off + si * 8)
    u = struct.unpack_from("<8I", buf, so)
    found = [known_sh[x] for x in u if x in known_sh]
    sh_map[si] = found[0] if found else f"sh_{si}"

lod0 = p5(drw + 0x50)
ml_ptr, ml_cnt, _ = struct.unpack_from("<QHH", buf, lod0)
m_off = p5(ml_ptr & 0x0fffffff)
g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
g_off = g_ptr & 0x0fffffff
sm_off = p5(m_off + 0x20)

# Group all 51 geometries by shader type and check normal offsets for every stride!
by_type = {}
for gi in range(g_cnt):
    go = p5(g_off + gi * 8)
    vb_off = p5(go + 0x18)
    ib_off = p5(go + 0x38)
    stride = struct.unpack_from("<H", buf, vb_off + 0x08)[0]
    vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
    vd = p5(vb_off + 0x10)
    ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
    id_ = p5(ib_off + 0x10)
    sh_idx = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
    sname = sh_map[sh_idx]
    # Find normal offset for this geometry by checking tri 0..10
    n_off = None
    for off in range(12, stride - 11, 4):
        dots = []
        for ti in range(min(20, ic // 3)):
            v0, v1, v2 = struct.unpack_from("<3H", buf, id_ + ti * 6)
            p0 = struct.unpack_from("<3f", buf, vd + v0*stride)
            p1 = struct.unpack_from("<3f", buf, vd + v1*stride)
            p2 = struct.unpack_from("<3f", buf, vd + v2*stride)
            e1 = tuple(p1[k]-p0[k] for k in range(3))
            e2 = tuple(p2[k]-p0[k] for k in range(3))
            fn = (e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0])
            fl = math.sqrt(sum(c*c for c in fn))
            if fl < 1e-9: continue
            fn = tuple(c/fl for c in fn)
            n = struct.unpack_from("<3f", buf, vd + v0*stride + off)
            nl = math.sqrt(sum(c*c for c in n))
            if 0.9 < nl < 1.1:
                dots.append(sum(a*b for a,b in zip(fn, n)))
        if len(dots) >= 5 and sum(dots)/len(dots) > 0.7:
            n_off = off
            break
    by_type.setdefault(sname, []).append((gi, vc, ic // 3, stride, n_off))

print("=== R34 GEOMETRIES BY SHADER ===")
for sname, items in sorted(by_type.items(), key=lambda kv: -sum(x[2] for x in kv[1])):
    tv = sum(x[1] for x in items)
    tf = sum(x[2] for x in items)
    strides = sorted(set((x[3], x[4]) for x in items))
    print(f"  {sname:24s}: {len(items):2d} geoms | {tv:6,d} verts | {tf:6,d} tris | (stride,norm_off)={strides}")
