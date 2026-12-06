"""Deterministic CPU ray intersection and frame-sharding test. One removed band on teal fabric."""
import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
from PIL import Image

def unit(x):
    return x / np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)

def frame(idx, width, height):
    u=idx/89
    phase=1-(1-min(1,u/.32))**3
    eye=np.array([2.25-u*1.14,1.55+.22*u,3.8-.9*phase])
    target=np.array([0,.12,0]); f=unit(target-eye); r=unit(np.cross(f,[0.,1.,0.])); up=np.cross(r,f)
    yy,xx=np.mgrid[:height,:width].astype('f'); factor=.43-.095*phase
    d=unit(f+factor*((2*(xx[...,None]+.5)/width-1)*(width/height)*r+(1-2*(yy[...,None]+.5)/height)*up))
    # A broad flat wedding band with beveled edges, sampled as 80 capsule segments.
    floor=(-eye[1])/d[...,1]; floor=np.where(floor>0,floor,1e3)
    point=eye+d*floor[...,None]; x,y,z=point.transpose(2,0,1)
    weave=.98+.022*np.sin(170*x)*np.sin(183*z)+.018*np.cos(x*67-z*29)
    shadow=1-.34*np.exp(-((x-.09)**2+(z+.13)**2)*2.4)
    c=weave[...,None]*shadow[...,None]*np.array([.103,.293,.285])
    # A box bound limits the iterative SDF to the small area occupied by the ring.
    lo=(-np.array([.77,-.001,.77])-eye)/np.where(abs(d)>1e-8,d,1e-8)
    hi=(np.array([.77,.28,.77])-eye)/np.where(abs(d)>1e-8,d,1e-8)
    t=np.maximum(np.minimum(lo,hi).max(2),0); end=np.maximum(lo,hi).min(2)
    iy,ix=np.nonzero(end>t); ds=d[iy,ix]; ts=t[iy,ix].copy(); ends=end[iy,ix]
    def sdf(p):
        q=np.stack([abs(np.sqrt(p[:,0]**2+p[:,2]**2)-.588)-.043,abs(p[:,1]-.118)-.093],1)
        return np.linalg.norm(np.maximum(q,0),axis=1)+np.minimum(q.max(1),0)-.020
    for _ in range(50):
        active=(ts<ends+.0005)
        if not active.any():break
        dist=sdf(eye+ds*ts[:,None]); active &= dist>.00038
        if not active.any():break
        ts[active]+=dist[active]*.96
    p=eye+ds*ts[:,None]; mask=(sdf(p)<.00065)&(ts<=ends+.001)
    p=p[mask]; ds=ds[mask]
    if len(p):
        eps=.00025; n=unit(np.stack([sdf(p+v)-sdf(p-v) for v in np.eye(3)*eps],1)); ref=ds-2*(ds*n).sum(1)[:,None]*n
        value=.17+.55*np.clip(ref[:,1]*.5+.5,0,1)+.65*np.exp(-((ref[:,0]-.45)/.18)**2)+.72*np.exp(-((ref[:,2]+.46)/.25)**2)
        detail=.975+.025*np.sin(np.arctan2(p[:,0],p[:,2])*134+p[:,1]*25)
        c[iy[mask],ix[mask]]=np.minimum(1,(value*detail)[:,None]*np.array([1.,.72,.32]))
    c*=np.clip(1.02-.095*((xx/width-.5)**2+1.7*(yy/height-.46)**2),0,1)[...,None]
    return Image.fromarray((np.clip(c,0,1)**.91*255+.5).astype('uint8'))

def main():
    a=argparse.ArgumentParser();a.add_argument('lane',type=int);a.add_argument('lanes',type=int);a.add_argument('out',type=Path);a.add_argument('--save',action='store_true');a.add_argument('--width',type=int,default=360);a.add_argument('--height',type=int,default=640);a.add_argument('--frames',type=int,default=90);v=a.parse_args();v.out.mkdir(exist_ok=True,parents=True)
    rows={};start=time.time()
    for i in range(v.frames*v.lane//v.lanes,v.frames*(v.lane+1)//v.lanes):
        im=frame(i,v.width,v.height);rows[str(i)]=hashlib.sha256(im.tobytes()).hexdigest()
        if v.save:im.save(v.out/f'{i:04}.png',compress_level=2)
    receipt=dict(lane=v.lane,lanes=v.lanes,start=start,end=time.time(),hashes=rows)
    (v.out/f'run-{v.lane}.json').write_text(json.dumps(receipt))
    print(f'{len(rows)} frames in {receipt["end"]-start:.2f}s')
if __name__=='__main__':main()
