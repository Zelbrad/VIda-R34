import re, zlib, sys
from pathlib import Path
lvl = Path(r"D:\Games\XXX\levels.rpf")
start, end = int(sys.argv[1], 16), int(sys.argv[2], 16)
want = [Path(p).read_bytes() for p in sys.argv[3].split(";")] if sys.argv[3] != "-" else []
needle = sys.argv[4].encode() if len(sys.argv) > 4 else None
zh = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
with lvl.open("rb") as f:
    f.seek(start); buf = f.read(end - start)
pos = 0
while pos < len(buf):
    m = zh.search(buf, pos)
    if not m: break
    s = m.start(); d = zlib.decompressobj(15)
    try:
        out = d.decompress(buf[s:s + 12_000_000])
        if d.eof and len(out) >= 1024:
            used = min(12_000_000, len(buf) - s) - len(d.unused_data)
            tag = []
            for k, w in enumerate(want):
                if out == w: tag.append(f"== file{k}")
            if needle and needle in out: tag.append(f"has {needle.decode()} @ {out.find(needle):#x}")
            if tag or len(out) >= 300_000:
                print(f"off={start + s:#012x} src={used:8d} dst={len(out):8d} head={out[:8].hex()} {' '.join(tag)}")
            pos = s + max(1, used); continue
    except Exception:
        pass
    pos = s + 1
