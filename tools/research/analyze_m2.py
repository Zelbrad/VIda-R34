import struct
from pathlib import Path

# === PART 1: Decode ALL 51 geometries + vertex buffers of R34 skyline_hi.yft ===
buf = Path(r"D:\Games\CarWork\r34\unpacked\skyline_hi.yft.sys.bin").read_bytes()
def p5(off):
    v, = struct.unpack_from("<Q", buf, off)
    return (v & 0x0fffffff) if (v >> 28) == 5 else None

drw = p5(0x30)
lod0 = p5(drw + 0x50)
ml_ptr, ml_cnt, _ = struct.unpack_from("<QHH", buf, lod0)
m_off = p5(ml_ptr & 0x0fffffff)
g_ptr, g_cnt, _ = struct.unpack_from("<QHH", buf, m_off + 0x08)
g_off = g_ptr & 0x0fffffff

g0 = p5(g_off)
vb0 = p5(g0 + 0x18)
ib0 = p5(g0 + 0x38)
print("=== R34 grmVertexBuffer[0] raw u32s ===")
for i in range(0, 0x40, 16):
    print(f"  vb+{i:02x}: " + " ".join(f"{x:08x}" for x in struct.unpack_from("<4I", buf, vb0 + i)))
print("=== R34 grmIndexBuffer[0] raw u32s ===")
for i in range(0, 0x30, 16):
    print(f"  ib+{i:02x}: " + " ".join(f"{x:08x}" for x in struct.unpack_from("<4I", buf, ib0 + i)))
print("=== R34 grmGeometryQB[0] raw u32s (+0x50..+0x80) ===")
for i in range(0x50, 0x80, 16):
    print(f"  g0+{i:02x}: " + " ".join(f"{x:08x}" for x in struct.unpack_from("<4I", buf, g0 + i)))

# === PART 2: Decode RAGE9 16-byte meshlet headers in ganado_hi_gpu0.bin @ 0x5170a0 ===
gpu = Path(r"D:\Games\CarWork\ganado\ganado_hi_gpu0.bin").read_bytes()
ib = 0x5170a0
w0, w1, w2 = struct.unpack_from("<3I", gpu, ib)
nm = w0 & 0x1ffff
nt = w1
print(f"\n=== RAGE9 MESHLET IB @ gpu+{ib:#x}: w0={w0:#010x} (nm={nm}, hi={w0>>17:#x}) w1={w1} (tris) w2={w2} (vi_cnt?) ===")
m_off_g = ib + 12
pt_off_g = m_off_g + nm * 16
vi_off_g = pt_off_g + nt * 4

tri_cnts = [0] * nm
first_tri = [999999] * nm
max_loc = [0] * nm
for t in range(nt):
    packed, = struct.unpack_from("<I", gpu, pt_off_g + t*4)
    i0, i1, i2 = packed & 0x7f, (packed >> 7) & 0x7f, (packed >> 14) & 0x7f
    mid = (packed >> 21) & 0x7ff
    tri_cnts[mid] += 1
    if t < first_tri[mid]:
        first_tri[mid] = t
    max_loc[mid] = max(max_loc[mid], i0, i1, i2)

print("First 15 meshlet headers (16 bytes: m0, m1, m2, m3):")
prev_bvi = 0
for mid in range(15):
    m0, m1, m2, m3 = struct.unpack_from("<4I", gpu, m_off_g + mid*16)
    base_vi = ((m0 << 2) & 0x10000) | (m1 & 0xffff)
    bvi_delta = base_vi - prev_bvi
    prev_bvi = base_vi
    # Also check how m0, m1, m2, m3 decompose into bitfields (prim_offset, prim_count, vert_count, culling cone/sphere!)
    print(f"  m[{mid:2d}]: m0={m0:08x} m1={m1:08x} m2={m2:08x} m3={m3:08x} | base_vi={base_vi:5d} (+{bvi_delta:3d}) | tri0={first_tri[mid]:5d} tris={tri_cnts[mid]:3d} verts={max_loc[mid]+1:3d}")

# Check last meshlet & total vertex_indices u16 count vs w2!
m0_l, m1_l, m2_l, m3_l = struct.unpack_from("<4I", gpu, m_off_g + (nm-1)*16)
last_bvi = ((m0_l << 2) & 0x10000) | (m1_l & 0xffff)
print(f"  LAST m[{nm-1}]: base_vi={last_bvi} + verts={max_loc[nm-1]+1} = {last_bvi + max_loc[nm-1] + 1} (w2={w2})")

# Also check how ganado_hi CPU links VB -> Meshlet IB (check all 18 meshlet IB CPU structs!)
cpu = Path(r"D:\Games\CarWork\ganado\ganado_hi_cpu0.bin").read_bytes() + Path(r"D:\Games\CarWork\ganado\ganado_hi_cpu1.bin").read_bytes()
print("\n=== CPU MESHLET IB STRUCT around cpu+0x4b6c8 (main 35,771-tri mesh) ===")
for off in range(0x4b6a0, 0x4b720, 16):
    print(f"  cpu+{off:#07x}: " + " ".join(f"{x:08x}" for x in struct.unpack_from("<4I", cpu, off)))
