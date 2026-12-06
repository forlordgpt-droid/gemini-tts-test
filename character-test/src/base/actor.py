"""Read the licensed textured GLB and layer contact, gaze and gesture on mocap."""
from pathlib import Path
import json,struct,io
import numpy as np
from scipy.spatial.transform import Rotation as R
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
def norm(v):
    return v/max(1e-10,np.linalg.norm(v))
def rot(a,b):
    a,b=norm(a),norm(b); v=np.cross(a,b); c=np.clip(a@b,-1,1)
    if c<-.999999:return R.from_rotvec(norm(np.cross(a,[.01,.99,.05]))*np.pi).as_matrix()
    m=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]])
    return np.eye(3)+m+m@m/(1+c)
def basis(x,y):
    x=norm(x);z=norm(np.cross(x,y));return np.column_stack([x,np.cross(z,x),z])
def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)
class Actor:
    def __init__(self, filename="Passenger.glb"):
        f=(ROOT/'assets'/filename).read_bytes();n=struct.unpack_from('<I',f,12)[0]
        self.j=json.loads(f[20:20+n]);self.bin=f[28+n:]
        nodes=self.j['nodes'];self.count=len(nodes);self.names=[o['name'].replace('mixamorig:','') for o in nodes]
        self.ids={n:i for i,n in enumerate(self.names)}
        self.t=np.array([o.get('translation',[0,0,0]) for o in nodes]);self.q=np.array([o.get('rotation',[0,0,0,1]) for o in nodes])
        self.parent=np.full(len(nodes),-1);self.order=[];self.sub={}
        def visit(i):
            self.order.append(i);sub=[i]
            for ch in nodes[i].get('children',[]):
                self.parent[ch]=i;sub.extend(visit(ch))
            self.sub[i]=np.array(sub);return sub
        visit(self.j['scenes'][0]['nodes'][0]);self.skin=self.j['skins'][0]['joints'];self.inv=self.acc(self.j['skins'][0]['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
        self.moves={}
        for a in self.j['animations']:
            channels=[]
            for ch in a['channels']:
                s=a['samplers'][ch['sampler']];tag=ch['target']['path']
                if tag in ('translation','rotation'):
                    channels.append((tag,ch['target']['node'],self.acc(s['input']).ravel(),self.acc(s['output'])))
            self.moves[a['name']]=channels
        self.pose_cache={};self.native={}
        for f in (ROOT/'assets').glob('f_*.npz'):
            d=np.load(f);self.native[f.stem]=(list(d['names']),d['poses'])
    def acc(self,i):
        a=self.j['accessors'][i];k={'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1,'MAT4':16}[a['type']]
        types={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
        dt=np.dtype(types[a['componentType']])
        if 'bufferView' in a:
            v=self.j['bufferViews'][a['bufferView']];off=v.get('byteOffset',0)+a.get('byteOffset',0)
            ar=np.ndarray((a['count'],k),dtype=dt,buffer=self.bin,offset=off,strides=(v.get('byteStride',dt.itemsize*k),dt.itemsize))
        else:ar=np.zeros((a['count'],k),dtype=dt)
        if 'sparse' in a:
            sp=a['sparse'];idx=sp['indices'];val=sp['values'];idxoff=self.j['bufferViews'][idx['bufferView']].get('byteOffset',0)+idx.get('byteOffset',0);voff=self.j['bufferViews'][val['bufferView']].get('byteOffset',0)+val.get('byteOffset',0)
            ids=np.frombuffer(self.bin,dtype=types[idx['componentType']],count=sp['count'],offset=idxoff)
            ar=ar.copy();ar[ids]=np.frombuffer(self.bin,dtype=dt,count=sp['count']*k,offset=voff).reshape(-1,k)
        return ar.astype('f')/np.iinfo(dt).max if a.get('normalized') else ar
    def texture(self,i):
        tx=self.j['textures'][i];im=self.j['images'][tx.get('source',tx.get('extensions',{}).get('EXT_texture_webp',{}).get('source'))];v=self.j['bufferViews'][im['bufferView']]
        return Image.open(io.BytesIO(self.bin[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']])).convert('RGBA')
    def pose(self,name,t):
        ch=self.moves[name];t=t%max(c[2][-1] for c in ch);frame=round(float(t)*60);key=(name,frame)
        if key in self.pose_cache:return self.pose_cache[key].copy()
        q=self.q.copy();p=self.t.copy()
        for tag,i,times,vals in ch:
            k=np.clip(np.searchsorted(times,t,'right')-1,0,len(times)-1);k2=min(k+1,len(times)-1);u=np.clip((t-times[k])/max(.00001,times[k2]-times[k]),0,1);a,b=vals[k],vals[k2]
            if tag=='rotation':
                if a@b<0:b=-b
                q[i]=a*(1-u)+b*u
            else:p[i]=a*(1-u)+b*u
        w=np.tile(np.eye(4),(self.count,1,1));w[:,:3,:3]=R.from_quat(q).as_matrix();w[:,:3,3]=p
        for i in self.order:
            if self.parent[i]>=0:w[i]=w[self.parent[i]]@w[i]
        self.pose_cache[key]=w.copy();return w
    def xyz(self,w,n):return w[self.ids[n],:3,3].copy()
    def swivel(self,w,n,m):
        i=self.ids[n];idx=self.sub[i];p=w[i,:3,3].copy()
        w[idx,:3,3]=(w[idx,:3,3]-p)@m.T+p;w[idx,:3,:3]=m@w[idx,:3,:3]
    def aim(self,w,n,ch,v):
        self.swivel(w,n,rot(self.xyz(w,ch)-self.xyz(w,n),v))
    def armik(self,w,side,target,pole):
        a,b,c=[side+s for s in ('Arm','ForeArm','Hand')]
        p,e,h=[self.xyz(w,n) for n in (a,b,c)];a1=np.linalg.norm(e-p);a2=np.linalg.norm(h-e)
        d=norm(target-p);l=np.clip(np.linalg.norm(target-p),abs(a1-a2)+.001,a1+a2-.001)
        x=(l*l+a1*a1-a2*a2)/(2*l);v=norm(pole-p-d*np.dot(pole-p,d));ideal=p+x*d+np.sqrt(max(0,a1*a1-x*x))*v
        self.aim(w,a,b,ideal-p);self.aim(w,b,c,target-self.xyz(w,b))
    def plant(self,w,side,ankle,reference_rotation,step):
        hip,knee,foot=[side+s for s in ('UpLeg','Leg','Foot')]
        h,k,f=[self.xyz(w,n) for n in (hip,knee,foot)];l1=np.linalg.norm(k-h);l2=np.linalg.norm(f-k);axis=norm(ankle-h)
        dist=np.clip(np.linalg.norm(ankle-h),abs(l1-l2)+.001,l1+l2-.00015)
        along=(l1*l1-l2*l2+dist*dist)/(2*dist)
        pole=np.array([.06 if side=='Left' else -.06,-.04,1.]);perp=norm(pole-axis*(axis@pole))
        self.aim(w,hip,knee,axis*along+perp*np.sqrt(max(0,l1*l1-along*along)))
        self.aim(w,knee,foot,ankle-self.xyz(w,knee))
        self.swivel(w,foot,R.from_euler('x',-7.*step,degrees=True).as_matrix()@reference_rotation@w[self.ids[foot],:3,:3].T)
    def grip(self,w,target,opening):
        self.armik(w,'Right',target,np.array([-.47,1.04,-.11]))
        o=self.xyz(w,'RightHand'); kn=self.xyz(w,'RightHandMiddle1'); across=self.xyz(w,'RightHandPinky1')-self.xyz(w,'RightHandIndex1')
        src=basis(across,kn-o);dst=basis(np.array([-1.,.02,0.]),np.array([0.,-.20,1.]))
        axis=norm(o-self.xyz(w,'RightForeArm'));q=R.from_matrix(dst@src.T).as_quat();twist=2*np.arctan2(q[:3]@axis,q[3]);twist=(twist+np.pi)%(2*np.pi)-np.pi
        self.swivel(w,'RightForeArm',R.from_rotvec(axis*twist*.84).as_matrix())
        kn=self.xyz(w,'RightHandMiddle1');across=self.xyz(w,'RightHandPinky1')-self.xyz(w,'RightHandIndex1');src=basis(across,kn-o)
        self.swivel(w,'RightHand',dst@src.T)
        # Wrap the terminal phalanges around the front hemisphere; release uncurls the grip.
        for j,f in enumerate(['Index','Middle','Ring','Pinky']):
            for k,closed,opened in [(1,[.02,-.80,.62],[0,-.23,.98]),(2,[.02,-.99,-.22],[0,-.33,.94])]:
                n='RightHand'+f+str(k);ch='RightHand'+f+str(k+1)
                v=np.array(closed)*(1-opening)+np.array(opened)*opening
                v[0]+=(1.5-j)*.13*opening;self.aim(w,n,ch,v)
        for k,v in [(1,[.8,-.55,.34]),(2,[.15,-.8,.58])]:
            n='RightHandThumb'+str(k);self.aim(w,n,'RightHandThumb'+str(k+1),np.array(v)+[opening*.22,0,0])
        return self.xyz(w,'RightHandMiddle1')+np.array([-.003,-.050,-.034])
    def face(self,w,pitch,yaw):
        # On this converted Biped the shoulder roots are children of Neck. Isolate head and eyes.
        self.swivel(w,'Head',R.from_euler('yx',[yaw,pitch],degrees=True).as_matrix())
        for side in ('Left','Right'):
            self.swivel(w,side+'Eye',R.from_euler('yx',[yaw*.16,pitch*.10],degrees=True).as_matrix())
    def native_pose(self,name,t):
        names,poses=self.native[name];src=poses[min(len(poses)-1,max(0,round(t*30)))];w=self.pose('Idle',1.4)
        def pt(n):return src[names.index('Bip01 '+n),:3,3]
        # Convert the Biped performance by using measured joint positions. Preserve avatar proportions.
        hips=self.xyz(w,'Hips');hip=pt('Pelvis');sp=pt('Spine2');rb=pt('L Thigh')-pt('R Thigh')
        hframe=basis(self.xyz(w,'LeftUpLeg')-self.xyz(w,'RightUpLeg'),self.xyz(w,'Spine2')-hips)
        self.swivel(w,'Hips',basis(rb,sp-hip)@hframe.T)
        for b,ch,s1,s2 in [('Spine','Spine1','Spine','Spine1'),('Spine1','Spine2','Spine1','Spine2'),('Spine2','Neck','Spine2','Neck'),('Neck','Head','Neck','Head')]:
            self.aim(w,b,ch,pt(s2)-pt(s1))
        for side,s in [('Left','L '),('Right','R ')]:
            for n,ch,s1,s2 in [('Shoulder','Arm','Clavicle','UpperArm'),('Arm','ForeArm','UpperArm','Forearm'),('ForeArm','Hand','Forearm','Hand'),('Hand','HandMiddle1','Hand','Finger2'),('UpLeg','Leg','Thigh','Calf'),('Leg','Foot','Calf','Foot'),('Foot','ToeBase','Foot','Toe0')]:
                self.aim(w,side+n,side+ch,pt(s+s2)-pt(s+s1))
        # Reconstruct pelvis height from the support foot and keep the second foot's captured flight.
        minfoot=min(self.xyz(w,s+'ToeBase')[1] for s in ('Left','Right'))
        source_min=min(pt(s+' Toe0')[1] for s in ('L','R'))
        base=np.percentile(np.minimum(poses[:,names.index('Bip01 L Toe0'),1,3],poses[:,names.index('Bip01 R Toe0'),1,3]),10)
        w[self.sub[self.ids['Hips']],1,3]+=max(0,source_min-base)-minfoot+.012
        return w
