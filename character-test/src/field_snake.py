"""Original articulated surface, shaded scale pattern and a low travelling S-shaped gait."""
import numpy as np
def surface(t):
    u=np.linspace(0,1,105);theta=np.linspace(0,np.pi*2,21)[:-1];phase=t*4.5
    x=.120*np.sin(2*np.pi*(1.22*u)-phase+.50)*(.65+.35*np.sin(u*np.pi));z=(u-.49)*1.04
    y=.030+.07*np.exp(-((u-.914)/.075)**2);pos=np.stack([x,y,z],1)
    tang=np.gradient(pos,axis=0);tang/=np.linalg.norm(tang,axis=1)[:,None];lat=np.cross(np.array([0,1,0]),tang);lat/=np.linalg.norm(lat,axis=1)[:,None];up=np.cross(tang,lat)
    width=.037*(1-np.exp(-u*8))*(1-.43*np.exp(-((u-.83)/.115)**2))+.028*np.exp(-((u-.937)/.038)**2)
    width*=np.maximum(.028,np.minimum(1,(1-u)/.033));width[0]=.0012
    ring=lat[:,None]*np.cos(theta)[None,:,None]+.80*up[:,None]*np.sin(theta)[None,:,None]
    verts=pos[:,None,:]+width[:,None,None]*ring; normals=ring/np.maximum(.001,np.linalg.norm(ring,axis=2)[...,None])
    u2,th=np.meshgrid(u,theta,indexing='ij');base=np.zeros(verts.shape,float)
    mark=np.clip((np.cos(2*np.pi*(u2*13.2+.19*np.cos(2*th)))+.15)*2.0,0,1);edge=np.clip((np.cos(2*np.pi*(u2*13.2+.19*np.cos(2*th)))+.43)*2.8,0,1)
    base[:]=[.44,.38,.224];base=base*(1-edge[...,None]*.58)+mark[...,None]*[.12,.083,.033];belly=np.clip(-np.sin(th)*2.4,0,1)[...,None];base=base*(1-belly)+belly*[.73,.65,.42];base*=.978+.022*np.cos(th[...,None]*11+u2[...,None]*492)
    nq=verts.shape[1];ix=np.arange((len(u)-1)*nq);j=ix//nq;h=ix%nq;k=j*nq+(h+1)%nq;indices=np.stack([ix,k,ix+nq,k,k+nq,ix+nq],1).ravel()
    data=np.column_stack([verts.reshape(-1,3),normals.reshape(-1,3),u2.ravel(),th.ravel(),base.reshape(-1,3),np.tile([.045,.43,3],(verts.shape[0]*nq,1))])[indices]
    result=[data]
    # Two textured-looking eyes sit in the sides of the head, on a glossy spherical cornea.
    for side in [-1,1]:
        q=98;c=pos[q]+side*lat[q]*width[q]*.91+up[q]*.009
        la=np.linspace(-np.pi/2,np.pi/2,7);lo=np.linspace(0,np.pi*2,11)
        lal,lol=np.meshgrid(la,lo,indexing='ij');no=np.stack([np.cos(lal)*np.cos(lol),np.sin(lal),np.cos(lal)*np.sin(lol)],-1)
        vv=c+.0056*no;col=np.tile([.76,.59,.23],(*lal.shape,1));col[np.abs(no[:,:,2])<.28]=[.09,.095,.07]
        ids=np.array([[a*11+b,a*11+b+1,(a+1)*11+b,a*11+b+1,(a+1)*11+b+1,(a+1)*11+b] for a in range(6) for b in range(10)]).ravel()
        result.append(np.column_stack([vv.reshape(-1,3),no.reshape(-1,3),lal.ravel(),lol.ravel(),col.reshape(-1,3),np.tile([.23,.21,0],(lal.size,1))])[ids])
    return np.concatenate(result).astype('f')
