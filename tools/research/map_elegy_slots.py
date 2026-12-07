import struct
from pathlib import Path

out = Path(r"D:\Games\CarWork\elegy")

def inspect_elegy_vbs(name, pairs):
    cpu = (out / f"{name}_cpu0.bin").read_bytes() + (out / f"{name}_cpu1.bin").read_bytes()
    gpu = (out / f"{name}_gpu0.bin").read_bytes()
    print(f"\n=== {name} STREAM STRIDES & VERTEX COLORS (to ID paint vs trim vs glass) ===")
    for vb_off, ib_off in pairs:
        hdr = struct.unpack_from("<20I", gpu, vb_off)
        slots = sorted([(idx, x & 0xff, (x >> 8)*2) for idx, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
        nv = (slots[1][2] - 0x80) // 8
        w0, nt, vi = struct.unpack_from("<3I", gpu, ib_off)
        nm = w0 & 0x1ffff
        # Compute exact stride of each slot
        info = []
        # Find next VB or end of gpu
        s_strs = []
        for k, (idx, tag, off) in enumerate(slots):
            if k + 1 < len(slots):
                st = (slots[k+1][2] - off) // nv
            else:
                st = 8 if idx == 17 else 4
            s_strs.append(f"{idx}:{st}B")
        # Sample slot[1] (vertex color/flags) & slot[12] (material/spec?) if present
        c1 = ""
        for k, (idx, tag, off) in enumerate(slots):
            if idx == 1:
                vals = [gpu[vb_off+off+i*4:vb_off+off+(i+1)*4].hex() for i in range(0, min(nv, 200), 40)]
                c1 = f" s1={vals[:3]}"
        # Also sample vertices near roof (Z > 0.88) and hood (Y > 1.2, Z > 0.35) to see which VB holds the actual painted roof/hood!
        bias = struct.unpack_from("<3f", gpu, vb_off + 0x60)
        swiz, = struct.unpack_from("<I", gpu, vb_off + 0x6c)
        scale = struct.unpack_from("<3f", gpu, vb_off + 0x70)
        roof_cnt = hood_cnt = door_cnt = bumper_cnt = 0
        step = max(1, nv // 2000)
        for i in range(0, nv, step):
            pw0, pw1 = struct.unpack_from("<2I", gpu, vb_off + 0x80 + i*8)
            a = scale[0]*(pw0>>8) + bias[0]
            b = scale[1]*(((pw1&0xffff)<<8)|(pw0&0xff)) + bias[1]
            c = scale[2]*(pw1>>16) + bias[2]
            x, y, z = (c,b,a) if swiz==0 else ((b,c,a) if swiz==1 else (a,b,c))
            if z > 0.88 and -0.7 < x < 0.7 and -1.0 < y < 0.3: roof_cnt += 1
            if y > 1.0 and z > 0.35 and abs(x) < 0.75: hood_cnt += 1
            if abs(x) > 0.80 and -0.8 < y < 0.7 and 0.0 < z < 0.6: door_cnt += 1
            if abs(y) > 2.05 and abs(x) < 0.85: bumper_cnt += 1
        print(f"  VB {vb_off:#08x} ({nv:5d}v,{nt:5d}t,{nm:3d}m,{vi:5d}vi) | roof={roof_cnt:3d} hood={hood_cnt:3d} door={door_cnt:3d} bmp={bumper_cnt:3d} | slots=[{' '.join(s_strs)}]{c1}")

inspect_elegy_vbs("elegy_hi", [
    (0x000000, 0x5f4c10), (0x340880, 0x70ef50), (0x423d60, 0x734f50),
    (0x4ddc90, 0x77f180), (0x56f4a0, 0x7c1f80), (0x6afa20, 0x7e4570),
    (0x67bc40, 0x7fbdf0), (0x647430, 0x809e40), (0x6e00b0, 0x8109d0),
    (0x74e880, 0x8223c0), (0x767840, 0x8251b0), (0x7a28b0, 0x82a740),
    (0x791160, 0x832d00), (0x7b3ef0, 0x83ca60),
])
inspect_elegy_vbs("elegy_mid", [
    (0x000000, 0x59c070), (0x3a48b0, 0x6e3610), (0x2b47b0, 0x73b080),
    (0x45d6d0, 0x75fa80), (0x4da140, 0x78b4a0), (0x5dd840, 0x800db0),
    (0x74d7c0, 0x833970), (0x713590, 0x835b80), (0x76eb00, 0x849730),
])
inspect_elegy_vbs("elegy_lo", [
    (0x000000, 0x027330), (0x02aa20, 0x02cb20), (0x02c230, 0x02cd30),
])
