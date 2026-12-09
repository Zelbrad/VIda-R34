import sys, paths
import numpy as np
from PIL import Image, ImageDraw
import alib
def rot(az, el):
    a=np.radians(az); e=np.radians(el)
    Rz=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
    Rx=np.array([[1,0,0],[0,np.cos(e),-np.sin(e)],[0,np.sin(e),np.cos(e)]])
    return Rx@Rz
def render(meshes, out, views=((35,20),(145,20),(90,0),(0,89)), size=520, scale=None):
    """meshes: list of (P, tris, rgb)"""
    W=size*len(views); img=Image.new('RGB',(W,size),(238,238,240))
    for vi,(az,el) in enumerate(views):
        R=rot(az,el); dr=ImageDraw.Draw(img)
        allP=[]; items=[]
        for P,T,col in meshes:
            if len(T)==0: continue
            Q=P@R.T
            tri=Q[T]                                # (n,3,3) view coords: x right, y depth(forward), z up
            n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); l=np.linalg.norm(n,axis=1,keepdims=True); n=n/np.maximum(l,1e-12)
            light=np.array([0.3,-0.6,0.75]); sh=np.abs(n@light)*0.7+0.3
            depth=tri[:,:,1].mean(1)
            items.append((depth,tri,sh,col))
        D=np.concatenate([i[0] for i in items]); order=np.argsort(-D)
        TRI=np.concatenate([i[1] for i in items]); SH=np.concatenate([i[2] for i in items]); COL=np.concatenate([np.tile(np.array(i[3],float),(len(i[0]),1)) for i in items])
        s=scale or (size*0.42/2.6)
        cx,cy=size/2+vi*size,size*0.55
        X=cx+TRI[:,:,0]*s; Y=cy-TRI[:,:,2]*s
        for k in order:
            c=tuple(int(v) for v in np.clip(COL[k]*SH[k],0,255))
            dr.polygon([(X[k,0],Y[k,0]),(X[k,1],Y[k,1]),(X[k,2],Y[k,2])],fill=c)
    img.save(out)
ROLE_COL={}
def page_meshes(gpu, tab, cfg, role_of):
    out=[]
    for r in tab:
        gi=r['gi']
        try: P,T=alib.draw_mesh(gpu,r['vb'],r['ib'])
        except Exception as e: continue
        if gi in role_of: out.append((P,T,role_of[gi]))
    return out
