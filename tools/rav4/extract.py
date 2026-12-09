"""Step 1: the inputs. The Allander's three pages from levels.rpf (read only), and the RAV4's hi model from the mod.
    set GTA6_LEVELS_RPF=...\\levels.rpf   and   set RAV4_DLC_RPF=...\\rav4sport\\dlc.rpf   then   python extract.py"""
import json, sys
import paths, lvl


def donors():
    if not paths.LEVELS: raise SystemExit('set GTA6_LEVELS_RPF to the game\'s levels.rpf')
    paths.DONOR.mkdir(parents=True, exist_ok=True)
    table = json.load(open(paths.HERE / 'data' / 'chunks.json'))
    with open(paths.LEVELS, 'rb') as f:
        for name in ('allander_hi', 'allander_mid', 'allander'):
            data = b''.join(lvl.chunk(f, off, size) for off, size in table[name])
            (paths.DONOR / f'{name}.zft').write_bytes(data)
            print(f'{name}.zft  {len(data):,} bytes')


def rav4():
    if paths.RAV4_YFT.exists(): print(f'{paths.RAV4_YFT.name} already there'); return
    if not paths.RAV4_DLC_RPF: raise SystemExit('set RAV4_DLC_RPF to the mod\'s dlc.rpf (or put rav4sport_hi.yft.sys.bin in the work folder)')
    from miami_car_importer.gta5.rpf import Rpf
    data = open(paths.RAV4_DLC_RPF, 'rb').read()
    def walk(r):
        for e in r.files:
            if e.name.endswith('.rpf'): yield from walk(r.nested(e))
            else: yield r, e
    for r, e in walk(Rpf(data, 'dlc.rpf')):
        if e.name == 'rav4sport_hi.yft':
            paths.WORK.mkdir(parents=True, exist_ok=True)
            paths.RAV4_YFT.write_bytes(r.read(e).sys); print(f'{e.path} -> {paths.RAV4_YFT.name}'); return
    raise SystemExit('rav4sport_hi.yft not found in the mod')


if __name__ == '__main__':
    donors(); rav4()
