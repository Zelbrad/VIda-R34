"""Step 3: the car pack as VIda ships cars: cars\\VIda-RAV4\\ (patches.txt, README.txt, car\\, car\\mods\\) and its zip.
The Allander's tuning parts (bumpers, splitters, ...) are collapsed so none shows on the RAV4: read from levels.rpf."""
import struct, zipfile, json
import paths, lvl

NAME, VERSION = 'VIda-RAV4', '1.0'
MAIN = [('allander_hi', 0), ('allander_hi', 2), ('allander_hi', 3), ('allander_mid', 0), ('allander_mid', 2), ('allander_mid', 3),
        ('allander', 0), ('allander', 2), ('allander', 3)]
PART = {0: 'cpu0', 2: 'gpu0', 3: 'gpu1'}

README = f"""{NAME} {VERSION}: the 2026 Toyota RAV4 GR Sport on the Karin Allander, for VIda LARP (1.3 or later) / larp with LARP_RPF_PATCH.

Install: unzip into the VIda folder, set  car = cars\\{NAME}  in options.ini (car = off to turn it off). The game must be closed.
Nothing on disk is changed: the game reads these files in place of the Allander's pages in levels.rpf.
A pack replaces one car; to run it with another pack (the R34 on the Elegy), merge both patches.txt into one folder.

Credits
- Model: "2026 Toyota RAV4 GR Sport" GTA 5 mod by Edik (libertycity.net, files/gta-5/242241). Its rights stay with its author.
- Method and packer: Zelbrad, VIda-R34 and GTA6_VEHICLE_MODDING_GUIDE.md.
- Conversion: phroeix (miami-car-importer), tools in VIda-R34 tools/rav4.
You need your own copy of the game.
"""


def collapse(gpu):
    """Every vertex buffer in this chunk: positions to one point, deformation stream zeroed (from the R34 pack's method)."""
    n = pos = 0
    while True:
        i = gpu.find(b'\x42\x40\x00\x00', pos)
        if i == -1: break
        pos = i + 4
        if i & 0xF or i + 0x80 >= len(gpu): continue
        hdr = struct.unpack_from('<20I', gpu, i)
        slots = sorted([(k, x & 0xFF, (x >> 8) * 2) for k, x in enumerate(hdr[:18]) if x], key=lambda t: t[2])
        if len(slots) < 2 or slots[0][2] != 0x80: continue
        nv = (slots[1][2] - 0x80) // 8
        swz = struct.unpack_from('<I', gpu, i + 0x6C)[0]
        if not (1 <= nv <= 200000 and swz in (0, 1, 2) and i + 0x80 + nv * 8 <= len(gpu)): continue
        struct.pack_into('<3fI3f', gpu, i + 0x60, 0.0, 0.0, 0.0, 2, 1e-6, 1e-6, 1e-6)
        gpu[i + 0x80:i + 0x80 + nv * 8] = bytes(nv * 8)
        for k, tag, off in slots:
            if k == 17 and i + off + nv * 8 <= len(gpu): gpu[i + off:i + off + nv * 8] = bytes(nv * 8)
        n += 1
    return n


def main():
    if not paths.LEVELS: raise SystemExit('set GTA6_LEVELS_RPF to the game\'s levels.rpf')
    root = paths.WORK / 'pack' / 'cars' / NAME; car = root / 'car'; mods = car / 'mods'
    mods.mkdir(parents=True, exist_ok=True)
    table = json.load(open(paths.HERE / 'data' / 'chunks.json'))
    lines = [f'# {NAME} {VERSION}: 2026 Toyota RAV4 GR Sport (GTA 5 mod by Edik) on the Karin Allander, Zelbrad\'s page method.',
             f'# Read by VIda (options.ini: car = cars\\{NAME}). Tab-separated: archive, offset, size, file (from this folder).',
             '# The game\'s files on disk are not touched: VIda serves these files when the game reads those places.']
    built = paths.OUT / 'car'
    for stem, ci in MAIN:
        off, size = table[stem][ci]
        fn = f'{stem}_{PART[ci]}_rav4.bin'
        b = (built / fn).read_bytes()
        assert len(b) == size, (fn, len(b), size)
        (car / fn).write_bytes(b)
        lines.append(f'levels.rpf\t{off}\t{size}\tcar\\{fn}')
    n = 0
    with open(paths.LEVELS, 'rb') as f:
        for row in open(paths.HERE / 'data' / 'mods_lines.txt'):
            row = row.rstrip('\n')
            if not row or row.startswith('#'): continue
            arc, off, size, fn = row.split('\t')
            chunk = bytearray(lvl.chunk(f, off, int(size)))
            collapse(chunk)
            (root / fn.replace('\\', '/')).write_bytes(chunk); lines.append(row); n += 1
    (root / 'patches.txt').write_text('\n'.join(lines) + '\n')
    (root / 'README.txt').write_text(README)
    z = paths.WORK / 'pack' / f'{NAME}-{VERSION}.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(root.rglob('*')):
            if p.is_file(): zf.write(p, str(p.relative_to(paths.WORK / 'pack')))
    print(f'{root}: {len(MAIN)} pages + {n} collapsed tuning parts; {z.name} {z.stat().st_size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
