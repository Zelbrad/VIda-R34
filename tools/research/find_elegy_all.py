import re, struct, zlib
from pathlib import Path

lvl = Path(r"D:\Games\XXX\levels.rpf")

# Earlier we saw:
#   elegy base/mid/hi live around 0x1139500000 .. 0x113b200000!
#   Specifically:
#     0x11395bff30: 7,602,176 B GPU page (42 40 00 00)!
#     0x1139c36e30: elegy CPU?
#     0x113a3d4010: elegy_mid (458,752 + 21,152 CPU, 8,781,824 GPU @ 0x113a3f2be0)
#     0x113ad76a00: 7,077,888 B GPU page (42 40 00 00)!
# Let's scan 0x1139000000 .. 0x113b500000 (37 MB) for ALL chunks > 10 KB that mention 'elegy' or are large (> 500 KB) GPU/CPU pages!
start = 0x1139000000
end   = 0x113b500000
zhdr = re.compile(rb"\x78[\x01\x5e\x9c\xda]")

with lvl.open("rb") as f:
    f.seek(start)
    buf = f.read(end - start)

pos = 0
print(f"Scanning levels.rpf {start:#012x}..{end:#012x} ({(end-start)/1048576:.1f} MB):")
while pos < len(buf):
    m = zhdr.search(buf, pos)
    if not m: break
    s = m.start()
    d = zlib.decompressobj(15)
    try:
        out = d.decompress(buf[s:s+6500000])
        if d.eof and len(out) >= 4096:
            used = min(6500000, len(buf) - s) - len(d.unused_data)
            abs_off = start + s
            is_big = len(out) >= 100000
            names = list(dict.fromkeys(w.decode("ascii") for w in re.findall(rb"elegy[A-Za-z0-9_]*", out, re.I)))
            # Only print big chunks (>= 100 KB) OR exact 'elegy'/'elegy_hi'/'elegy_mid' (skip tiny mod parts)
            if is_big or any(n.lower() in ("elegy", "elegy_hi", "elegy_mid", "elegy_lo") for n in names):
                head = out[:8].hex()
                # Also grab any car/model name inside big CPU chunks
                extra = ""
                if len(out) >= 100000 and out[:4] != b"\x42\x40\x00\x00":
                    car_names = list(dict.fromkeys(w.decode("ascii") for w in re.findall(rb"[a-z][a-z0-9_]{2,24}_(?:hi|mid|lo)\x00", out)))
                    if car_names: extra = f" model={car_names[:4]}"
                print(f"  off={abs_off:#012x} src={used:7d} dst={len(out):7d} head={head} names={names[:4]}{extra}")
            pos = s + max(1, used)
            continue
    except Exception:
        pass
    pos = s + 1
