import struct, re
from pathlib import Path

# === 1. Check skyline.yft (base LOD) triangle counts by shader + wheel mesh! ===
buf = Path(r"D:\Games\CarWork\r34\unpacked\skyline.yft.sys.bin").read_bytes()
def p5(off):
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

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

KNOWN_SH = {joaat(s): s for s in [
    "vehicle_paint1","vehicle_paint2","vehicle_paint3","vehicle_paint4","vehicle_paint5","vehicle_paint6","vehicle_paint7",
    "vehicle_vehglass","vehicle_vehglass_inner","vehicle_mesh","vehicle_interior","vehicle_interior2",
    "vehicle_lights","vehicle_lightsemissive","vehicle_tire","vehicle_chrome","vehicle_badges",
    "vehicle_dash_emissive","vehicle_decal","vehicle_licenseplate","vehicle_shuts","vehicle_metalgrey",
]}

drw = p5(0x30)
sg = p5(drw + 0x10)
sh_ptr, sh_cnt, _ = struct.unpack_from("<QHH", buf, sg + 0x10)
sh_off = sh_ptr & 0x0fffffff
sh_map = {}
for si in range(sh_cnt):
    so = p5(sh_off + si * 8)
    u = struct.unpack_from("<8I", buf, so)
    found = [KNOWN_SH[x] for x in u if x in KNOWN_SH]
    sh_map[si] = found[0] if found else f"sh_{si}"

print("=== skyline.yft (BASE/MED/LOW LODs) ===")
for lod_i in range(4):
    lod = p5(drw + 0x50 + lod_i * 8)
    if not lod: continue
    ml_ptr, ml_cnt, _ = struct.unpack_from("<QHH", buf, lod)
    m_off = p5(ml_ptr & 0x0fffffff)
    g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
    g_off = g_ptr & 0x0fffffff
    sm_off = p5(m_off + 0x20)
    by_sh = {}
    for gi in range(g_cnt):
        go = p5(g_off + gi * 8)
        vb_off = p5(go + 0x18); ib_off = p5(go + 0x38)
        vc = struct.unpack_from("<I", buf, vb_off + 0x18)[0]
        ic = struct.unpack_from("<I", buf, ib_off + 0x08)[0]
        si = struct.unpack_from("<H", buf, sm_off + gi * 2)[0]
        sn = sh_map[si]
        by_sh.setdefault(sn, [0, 0])
        by_sh[sn][0] += vc; by_sh[sn][1] += ic // 3
    tot_t = sum(v[1] for v in by_sh.values())
    print(f"  LOD{lod_i}: {g_cnt:2d} geoms, {tot_t:6,d} tris | paint={by_sh.get('vehicle_paint3',[0,0])} glass={by_sh.get('vehicle_vehglass',[0,0])} mesh={by_sh.get('vehicle_mesh',[0,0])} lights={by_sh.get('vehicle_lightsemissive',[0,0])} tire={by_sh.get('vehicle_tire',[0,0])}")

# === 2. Check elegy_hi_cpu0.bin: which VBs have which shader/vertex-color/stream layout! ===
ecpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_cpu0.bin").read_bytes() + Path(r"D:\Games\CarWork\elegy\elegy_hi_cpu1.bin").read_bytes()
egpu = Path(r"D:\Games\CarWork\elegy\elegy_hi_gpu0.bin").read_bytes()

# Check known RAGE9 shader hashes/names in ecpu!
print("\n=== elegy_hi shader/material strings & hashes in CPU ===")
for m in re.finditer(rb"[a-z][a-z0-9_]{4,35}\x00", ecpu):
    s = m.group(0)[:-1].decode("ascii")
    if any(k in s for k in ("vehicle_", "paint", "glass", "light", "mesh", "chrome", "tire", "rim", "interior", "emissive", "decal", "badge", "plate")):
        print(f"  cpu+{m.start():#07x}: {s}")

# Inspect the 12 streams of the top 6 VBs of elegy_hi (compare slot[1] vertex color & slot counts & draw sub-ranges!)
print("\n=== elegy_hi TOP 10 VBs STREAM SIGNATURES ===")
for vb_off, ib_off, label in [
    (0x000000, 0x5f4c10, "VB0 (53k t, 56.8k v)"),
    (0x340880, 0x70ef50, "VB1 (26.8k t, 18.6k v)"),
    (0x423d60, 0x734f50, "VB2 (17.1k t, 15.5k v)"),
    (0x4ddc90, 0x77f180, "VB3 (11.8k t, 11.9k v)"),
    (0x56f4a0, 0x7c1f80, "VB4 ( 8.4k t,  9.1k v)"),
    (0x6afa20, 0x7e4570, "VB5 ( 5.7k t,  4.0k v)"),
    (0x67bc40, 0x7fbdf0, "VB6 ( 4.9k t,  4.3k v)"),
    (0x6e00b0, 0x8109d0, "VB8 ( 3.4k t,  3.5k v)"),
    (0x74e880, 0x8223c0, "VB9 ( 1.9k t,  1.7k v)"),
    (0x767840, 0x8251b0, "VB10( 1.8k t,  1.7k v)"),
]:
    hdr = struct.unpack_from("<20I", egpu, vb_off)
    slots = sorted([(idx, x & 0xff, (x >> 8)*2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
    slot_ids = [s[0] for s in slots]
    nv = (slots[1][2] - 0x80) // 8
    # Count unique bone indices in slot 8 if present!
    bones = set()
    for idx, tag, off in slots:
        if idx == 8:
            for i in range(0, nv, max(1, nv // 500)):
                b0 = egpu[vb_off + off + i*8]
                bones.add(b0)
    print(f"  {label}: slots={slot_ids} has_damage={17 in slot_ids} bones_sample={sorted(bones)[:8]}")
