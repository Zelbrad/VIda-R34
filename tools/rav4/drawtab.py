import sys, struct, numpy as np, json
from collections import Counter
import paths
import pk
from miami_car_importer.zft.resource import Resource, geometries
from miami_car_importer.zft.geometry import Geometry
def table(path, virt, cpu_len):
    d=open(path,'rb').read(); r=Resource(d,virt); gs=geometries(r)
    gpu=d[virt:]
    rows=[]
    for gi,(o,g,vd,decl,nv,vb) in enumerate(gs):
        G=Geometry(r,g)
        vbo=G.vd-virt; ibo=G.md-virt
        assert gpu[vbo:vbo+4]==b'\x42\x40\x00\x00', (gi,hex(vbo))
        nvc,slots=pk.parse_vb_info(gpu,vbo)
        w0,nt,vi=struct.unpack_from('<3I',gpu,ibo)
        nm=w0&0x1ffff; flag=(w0>>16)&0x7fff
        sl={idx:(off,) for idx,tag,off in slots}
        offs=[(idx,off) for idx,tag,off in slots]
        st={}
        for k,(idx,tag,off) in enumerate(slots):
            st[idx]=((slots[k+1][2]-off)//nvc if k+1<len(slots) else (8 if idx==17 else 4))
        mats=Counter(); m17=Counter()
        if 1 in st and st[1]==4:
            o=[off for idx,tag,off in slots if idx==1][0]
            a=np.frombuffer(gpu,np.uint8,nvc*4,vbo+o).reshape(-1,4); mats=Counter(a[:,3].tolist())
        if 17 in st and st[17]==8:
            o=[off for idx,tag,off in slots if idx==17][0]
            a=np.frombuffer(gpu,'<u2',nvc*4,vbo+o).reshape(-1,4); m17=Counter(((a[:,0]&0x8000)!=0).tolist())
        rows.append(dict(gi=gi,vb=vbo,ib=ibo,nv=nvc,nt=nt,nm=nm,vi=vi,flag=hex(flag),slots=sorted(st.items()),mats=mats.most_common(6),m17=dict(m17)))
    return rows
if __name__=='__main__':
    rows=table(sys.argv[1],int(sys.argv[2]),0)
    for r in rows: print(f"g{r['gi']:2d} vb={r['vb']:#8x} ib={r['ib']:#8x} nv={r['nv']:6d} nt={r['nt']:6d} nm={r['nm']:4d} vi={r['vi']:6d} fl={r['flag']} st={dict(r['slots'])} mats={r['mats']} m17={r['m17']}")
