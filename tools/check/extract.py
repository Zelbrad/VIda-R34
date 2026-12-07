import zlib, sys
from pathlib import Path
lvl = Path(r"D:\Games\XXX\levels.rpf")
out = Path(sys.argv[1]); off = int(sys.argv[2], 16)
with lvl.open("rb") as f:
    f.seek(off); buf = f.read(12_000_000)
d = zlib.decompressobj(15); data = d.decompress(buf)
assert d.eof
out.write_bytes(data); print(out, len(data), "src", len(buf) - len(d.unused_data))
