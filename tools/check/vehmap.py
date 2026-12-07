"""Sampled map of vehicle names in levels.rpf: read 1 MB every STEP bytes in [start, end), print names found."""
import re, zlib, sys
from pathlib import Path
lvl = Path(r"D:\Games\XXX\levels.rpf")
start, end, step = int(sys.argv[1], 16), int(sys.argv[2], 16), int(sys.argv[3], 16)
zhdr = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
pat = re.compile(rb"([a-z][a-z0-9_]{2,20})_(?:hi|mid|lo)\x00")
want = sys.argv[4].encode() if len(sys.argv) > 4 else None
with lvl.open("rb") as f:
    for off in range(start, min(lvl.stat().st_size, end), step):
        f.seek(off); buf = f.read(0x100000)
        pos = 0; found = set(); hit = []
        while pos < len(buf) and len(found) < 6:
            m = zhdr.search(buf, pos)
            if not m: break
            s = m.start()
            try:
                d = zlib.decompressobj(15); out = d.decompress(buf[s:s + 500000])
                if d.eof and len(out) >= 4096 and out[:4] != b"\x42\x40\x00\x00":
                    for w in pat.findall(out): found.add(w.decode())
                    if want and want in out: hit.append(off + s)
                    pos = s + max(1, min(500000, len(buf) - s) - len(d.unused_data)); continue
            except Exception:
                pass
            pos = s + 1
        if found or hit:
            print(f"{off:#012x}: {sorted(found)[:6]} {'HIT ' + ' '.join(hex(h) for h in hit) if hit else ''}", flush=True)
