"""Art-deco observation carriage. Metres, Y up, train travels along positive X."""
import numpy as np,trimesh
from scipy.spatial.transform import Rotation as R
from actor import norm
# Color, metalness, roughness, procedural finish index
M={'enamel':('#386963',.32,.37,0),'cream':('#e5d5ae',.05,.52,0),'brass':('#d4ac67',.76,.32,0),'base':('#1a3134',.34,.49,0),'wood':('#c4a889',.04,.52,1),'velvet':('#30716c',.03,.79,2),'piping':('#a4b3a0',.18,.53,0),'plate':('#f2dfb0',.35,.35,0),'dark':('#243d40',.25,.69,0),'window':('#88968e',.44,.34,0),'support':('#526963',.38,.47,0),'concrete':('#b4aca0',0,.84,0),'tile':('#807a6c',.03,.76,0),'orange':('#ff6b1a',.04,.39,3),'seam':('#a94717',.01,.55,0),'white':('#fff3d6',.25,.32,4),'dot':('#ffb051',.18,.25,4),'cyan':('#a9fff3',.06,.26,4),'light':('#ffe5a4',.08,.26,4),'skyback':('#b8bead',0,.8,0)}
def col(m):return np.array([int(m[i:i+2],16)/255 for i in (1,3,5)])
def meshgeo(mesh,mat,smooth=False):
    p=mesh.vertices[mesh.faces].reshape(-1,3);n=mesh.vertex_normals[mesh.faces].reshape(-1,3) if smooth else np.repeat(mesh.face_normals,3,axis=0)
    uv=np.column_stack([p[:,0]*.52+p[:,2]*.06,p[:,2]*.52+p[:,1]*.8])
    color,metal,rough,kind=M[mat]
    return np.column_stack([p,n,uv,np.tile(np.r_[col(color),metal,rough,kind],(len(p),1))]).astype('f')
def box(p,size,mat,angle=None):
    mesh=trimesh.creation.box(extents=size)
    if angle is not None:mesh.vertices=mesh.vertices@R.from_euler('xyz',angle,degrees=True).as_matrix().T
    mesh.apply_translation(p);return meshgeo(mesh,mat)
def rounded(p,size,r,mat,angle=None):
    # Rounded cuboid via six gridded faces projected onto a filleted core.
    d=np.array(size)/2;r=min(r,min(d)*.95);v=[];n=[];faces=[]
    for axis in range(3):
        a,b=(axis+1)%3,(axis+2)%3
        for side in [-1,1]:
            av=np.unique(np.r_[np.linspace(-d[a],-d[a]+r,4),np.linspace(d[a]-r,d[a],4)])
            bv=np.unique(np.r_[np.linspace(-d[b],-d[b]+r,4),np.linspace(d[b]-r,d[b],4)])
            start=len(v)
            for x in av:
                for y in bv:
                    pos=np.zeros(3);pos[axis]=d[axis]*side;pos[a]=x;pos[b]=y
                    inner=np.clip(pos,-d+r,d-r);nd=norm(pos-inner);v.append(inner+r*nd);n.append(nd)
            for i in range(len(av)-1):
                for j in range(len(bv)-1):
                    off=start+i*len(bv)+j;k=len(bv);faces.extend([[off,off+k,off+k+1],[off,off+k+1,off+1]] if side>0 else [[off,off+k+1,off+k],[off,off+1,off+k+1]])
    v=np.array(v);n=np.array(n)
    if angle is not None:
        rot=R.from_euler('xyz',angle,degrees=True).as_matrix().T;v=v@rot;n=n@rot
    v+=p;idx=np.ravel(faces);v=v[idx];n=n[idx];color,metal,rough,kind=M[mat]
    return np.column_stack([v,n,v[:,[0,2]]*.6,np.tile(np.r_[col(color),metal,rough,kind],(len(v),1))]).astype('f')
def rod(a,b,r,mat,sections=12):
    a=np.array(a);b=np.array(b);m=trimesh.creation.cylinder(radius=r,segment=(a,b),sections=sections);return meshgeo(m,mat,True)
def bead(p,r,mat,scale=(1,1,1)):
    m=trimesh.creation.icosphere(subdivisions=2,radius=r);m.vertices*=scale;m.apply_translation(p);return meshgeo(m,mat,True)
def hoop(p,r,thick,mat):
    m=trimesh.creation.torus(r,thick,major_sections=64,minor_sections=8)
    m.vertices=m.vertices[:,[0,2,1]];m.invert();m.apply_translation(p);return meshgeo(m,mat,True)
