"""Step 2: build the RAV4 pages for the Allander (hi, both mid sets, lo) and its three patched skeletons into work/out/car."""
import time, runpy
import paths
from interior import *

SPLIT = {'hi': ('allander_hi', 10354688), 'mid': ('allander_mid', 9502720), 'lo': ('allander', 262144)}


def main():
    t0 = time.time()
    car = paths.OUT / 'car'; car.mkdir(parents=True, exist_ok=True)
    geoms = load_rav4(); G = rav4_groups(geoms); set_heightmap(G); GI = interior_groups(geoms)
    post = lambda name, gpu, stock, tab: build_interior(name, GI, gpu, stock, tab)
    outs = {}
    gpu, _, _ = build('hi', G, str(paths.WORK / 'out_hi.bin'), post=post); outs['hi'] = bytes(gpu)
    d = open(CFG['mid0']['file'], 'rb').read(); gm = bytearray(d[CFG['mid0']['virt']:])
    gm, _, _ = build('mid0', G, str(paths.WORK / 'out_mid0.bin'), gpu=gm, post=post)
    gm, _, _ = build('mid1', G, str(paths.WORK / 'out_mid1.bin'), gpu=gm, post=post); outs['mid'] = bytes(gm)
    build_lo(G, str(paths.WORK / 'out_lo.bin')); outs['lo'] = open(paths.WORK / 'out_lo.bin', 'rb').read()
    for k, (stem, n0) in SPLIT.items():
        (car / f'{stem}_gpu0_rav4.bin').write_bytes(outs[k][:n0]); (car / f'{stem}_gpu1_rav4.bin').write_bytes(outs[k][n0:])
    runpy.run_path(str(paths.HERE / 'skelpatch.py'), run_name='__main__')
    log('done', round(time.time() - t0), 's ->', car)


if __name__ == '__main__':
    main()
