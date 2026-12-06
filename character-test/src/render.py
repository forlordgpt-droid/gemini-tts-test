"""Headless skinned 3D renderer. Default sources are editable world geometry, rigs, and camera tracks."""
import os
os.environ.setdefault('LP_NUM_THREADS','2');os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,time,math,json,subprocess,argparse
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src/base'))
from actor import Actor,norm,np,R
from shaders import *
from scene import assets,sign
from field_snake import surface
from direction import poses,camera,shot,SHOTS,snakepoint,vanpoint,v
from PIL import Image,ImageDraw,ImageFont
def textures():
    dest=ROOT/'assets';sign(dest/'courtsign.png','COMMUNITY CLINIC','EMERGENCY ENTRANCE');sign(dest/'wardsign.png','URGENT CARE','ASSESSMENT BAY')
    F='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    im=Image.new('RGB',(320,640),'#123c3b');d=ImageDraw.Draw(im)
    def pt(y,label,size,color):d.text((160,y),label,anchor='mm',font=ImageFont.truetype(F,size),fill=color)
    pt(65,'NIGERIA',30,'#b0dfc8');pt(132,'Emergency',34,'#ffffff');pt(177,'call',34,'#ffffff');pt(320,'112',112,'#fff0ca')
    d.ellipse((124,440,196,512),fill='#72c58e');d.arc((140,459,180,490),0,158,fill='#103c3b',width=7);im.save(dest/'phone.png')
    im=Image.new('RGB',(400,210),'#143733');d=ImageDraw.Draw(im)
    for k in range(0,400,20):d.line((k,0,k,209),fill='#225249')
    for k in range(0,210,20):d.line((0,k,399,k),fill='#225249')
    d.text((15,8),'OBSERVATIONS',font=ImageFont.truetype(F,20),fill='#cbeed5');wave=[]
    for k in range(400):
        phase=k%95;wave.append((k,115-48*np.exp(-((phase-32)/2.5)**2)+20*np.exp(-((phase-38)/3)**2)-8*np.exp(-((phase-59)/8)**2)))
    d.line(wave,fill='#a9eaa9',width=3);im.save(dest/'monitor.png')
class Film:
    def __init__(self,W,H):
        self.W,self.H=W,H;self.ctx=c=gl.create_standalone_context(backend='egl')
        self.p=c.program(vertex_shader=VERT,fragment_shader=FRAG);self.s=c.program(vertex_shader=SHVERT,fragment_shader=SHFRAG);self.sky=c.program(vertex_shader=SKYV,fragment_shader=SKYF)
        self.p['diffuse']=0;self.p['normalmap']=1;self.p['shade']=2;self.s['diffuse']=0;self.sky['sky']=3
        tri=c.buffer(np.array([[-1,-1],[3,-1],[-1,3]],'f').tobytes());self.skyvao=c.vertex_array(self.sky,[(tri,'2f','xy')])
        self.rgb=c.texture((W,H),4);self.zbuf=c.depth_texture((W,H));self.zbuf.compare_func='';self.fbo=c.framebuffer([self.rgb],self.zbuf)
        self.final=c.framebuffer([c.renderbuffer((W,H),components=4)]);self.post=c.program(vertex_shader=SKYV,fragment_shader=POST);self.post['source']=4;self.post['depths']=5;self.post['pixel'].value=(1/W,1/H);self.postvao=c.vertex_array(self.post,[(tri,'2f','xy')])
        self.shadow=c.depth_texture((1024,1024));self.shadow.repeat_x=False;self.shadow.repeat_y=False;self.shadow.filter=(gl.LINEAR,gl.LINEAR);self.shf=c.framebuffer(depth_attachment=self.shadow)
        self.flat=uvtex(c,Image.new('RGBA',(2,2),(128,128,255,255)));self.wood=uvtex(c,Image.open(ROOT/'assets/CarriageWood.jpg'));self.skytex=uvtex(c,Image.open(ROOT/'assets/SkyDisplay.jpg'))
        self.meshes={};self.tex={};self.actor=[Actor(),Actor('Helper.glb')];self.chars=[[],[]]
        for name,data in assets().items():self.add(name,data)
        for name,img in [('clinicSign','courtsign'),('wardSign','wardsign'),('screen','phone'),('monitor','monitor')]:self.tex[name]=(uvtex(c,Image.open(ROOT/f'assets/{img}.png')),self.flat,2)
        self.add('snake',self.snake(0))
        for ai,A in enumerate(self.actor):
            for node in A.j['nodes']:
                nm=node['name'];name=f'{ai}-{nm}'
                if nm not in ('Body','Hair','Outfit_original','Skin_original') :continue
                mesh=A.j['meshes'][node['mesh']]
                for prim in mesh['primitives']:
                    att=prim['attributes'];acc=A.acc;p=acc(att['POSITION']);n=acc(att['NORMAL']);uv=acc(att['TEXCOORD_0']);idx=acc(prim['indices']).ravel();mat=A.j['materials'][prim['material']]
                    di=uvtex(c,A.texture(mat['pbrMetallicRoughness']['baseColorTexture']['index']));no=uvtex(c,A.texture(mat['normalTexture']['index'])) if 'normalTexture' in mat else self.flat
                    if nm=='Shoes':
                        tri=idx.reshape(-1,3);idx=tri[p[tri][:,:,0].mean(1)>0].ravel();name='patientsock'
                    dat=np.column_stack([p[idx],n[idx],uv[idx],np.tile([1,1,1,0,.70,0],(len(idx),1))]).astype('f');self.add(name,dat);self.tex[name]=(di,no,2 if nm=='Hair' else 1)
                    morph={k:acc(tar['POSITION']) for k,tar in zip(mesh.get('extras',{}).get('targetNames',[]),prim.get('targets',[])) if k in ('eyeBlinkLeft','eyeBlinkRight','browInnerUp','jawOpen','eyeWideLeft','eyeWideRight') and 'POSITION' in tar}
                    if ai==0 and nm=='Outfit_original':
                        tri=idx.reshape(-1,3);centers=p[tri].mean(1);self.bootmask=np.repeat((centers[:,0]>0)&(centers[:,1]<.122),3)
                        boot=dat[self.bootmask].copy();self.add('boot',boot);self.tex['boot']=(di,no,1)
                    self.chars[ai].append((name,p,n,idx,acc(att['JOINTS_0']).astype(int),acc(att['WEIGHTS_0']),dat,morph))
        l=np.eye(4);l[0,0]=l[1,1]=1/3.5;l[2,2]=-2/17;l[2,3]=-1.001;self.light=l@look(v(-.62,.94,.83)*6+v(0,.6,0),v(0,.6,0))
    def add(self,n,data):
        c=self.ctx;b=c.buffer(np.ascontiguousarray(data,'f').tobytes());self.meshes[n]=(c.vertex_array(self.p,[(b,'3f 3f 2f 3f 3f','pos','normal','tex','colour','params')]),c.vertex_array(self.s,[(b,'3f 12x 2f 24x','pos','tex')]),b)
    def snake(self,t):
        return surface(t)
    def frame(self,t,test=None):
        i=shot(t);start,key,angle,height,mode=SHOTS[i];A,H=self.actor;w,hw,_=poses(A,H,t,mode,test);eye,target,fov=camera(A,H,w,hw,t,test);vp=proj(fov,self.W/self.H)@look(eye,target);ct=self.ctx
        objs=[];zero=(0,0,0)
        def add(n,o=zero,scale=1):objs.append((n,o,scale))
        studio=mode in ('belt','ice','herbs','vial','dial','ring') and not test
        if studio:
            add('desk',(0,-.002,0))
            if mode=='dial':add('phone',(0,.12,0));add('screen',(0,.12,0))
            elif mode!='ring':add(mode)
        else:
            if mode=='ward' and not test:
                for k in ['ward','monitor','wardSign','cot']:add(k)
            else:
                add('court');add('clinicSign')
                if mode not in ('strike','react','rush','exit','drive') and not test:add('mat')
                if mode in ('drive','call','aid','shoe'):add('van',vanpoint(t) if mode=='drive' else (2.9,-.105,-3.72))
            if mode in ('strike','react','exit') and not test:
                self.meshes['snake'][2].write(self.snake(t).tobytes());add('snake',snakepoint(t,mode),.81)
            for ai,world in enumerate((w,hw)):
                if world is None or (mode=='drive' and not test) or (mode=='exit') or (mode in ('strike','react') and ai==1):continue
                A0=self.actor[ai];skin=world[A0.skin]@A0.inv
                blink=max(0.,1-abs((t+ai*.8)%(3.4+ai*.36)-.25)/.085)
                expr={'eyeBlinkLeft':blink,'eyeBlinkRight':blink,'browInnerUp':.40 if mode in ('react','call') else .16,'jawOpen':.085+(.15*abs(np.sin(t*7.3)) if ai and mode=='call' else .0),'eyeWideLeft':.25 if mode=='react' else .04,'eyeWideRight':.25 if mode=='react' else .04}
                for name,p,n,idx,j,wt,data,morph in self.chars[ai]:
                    if name=='patientsock' and (t<63.14 or test or mode in ('strike','react','rush','exit')):continue
                    mat=(skin[j]*wt[:,:,None,None]).sum(1);po=p
                    if morph:
                        po=p.copy()
                        for k,d in morph.items():po+=d*expr.get(k,0)
                    xyz=np.einsum('nij,nj->ni',mat[:,:3,:3],po)+mat[:,:3,3];nor=np.einsum('nij,nj->ni',mat[:,:3,:3],n);data[:,:3]=xyz[idx];data[:,3:6]=nor[idx]
                    if name=='patientsock':
                        foot=A0.xyz(world,'LeftFoot');data[:,:3]=foot+(data[:,:3]-foot)*v(.89,.93,.98);data[:,13]=-1
                    if ai==0 and name.endswith('Outfit_original') and (t>=63.06 or mode=='ward') and not test and mode not in ('strike','react','rush'):
                        progress=float(np.clip((t-63.06)/1.18,0,1));amount=progress*progress*(3-2*progress);mask=self.bootmask
                        # Original footwear slides along the long axis of the foot; reveal a neutral fabric underlayer.
                        boot=data[mask].copy();boot[:,13]=0;shift=v(.17*amount,.11*np.sin(np.pi*amount)+.045*amount,.13*amount);boot[:,:3]+=shift
                        if amount>.001:
                            foot=A0.xyz(world,'LeftFoot')
                            if t>=63.14:
                                original=p[idx[mask]].copy()
                                lift=np.clip((.015-original[:,2])/.065,0,1)*np.clip((.07-original[:,1])/.053,0,1)
                                original[:,1]+=.045*lift;original[:,2]+=.030*lift
                                mm=mat[idx[mask]]
                                data[mask,:3]=np.einsum('nij,nj->ni',mm[:,:3,:3],original)+mm[:,:3,3]
                                data[mask,13]=-1
                            if mode in ('shoe','aid') and t<74: self.meshes['boot'][2].write(boot.tobytes());add('boot')
                    elif ai==0 and name.endswith('Outfit_original'):data[:,13]=0
                    self.meshes[name][2].write(data.tobytes());add(name)
            if mode=='call' and hw is not None:
                o=H.xyz(hw,'RightHand')+v(.025,.053,.028);add('phone',o);add('screen',o)
            if test=='pickup':
                o=A.xyz(w,'RightHandMiddle1')+v(0,-.024,-.009);add('phone',o);add('screen',o)
        ct.enable(gl.DEPTH_TEST);self.wood.use(0);self.shf.use();self.shf.clear(depth=1);matval(self.s,'vp',self.light)
        for name,o,k in objs:
            if name in ('court','ward','desk','clinicSign','wardSign','monitor'):continue
            self.s['offset'].value=tuple(o);self.s['scale'].value=k;self.s['mask'].value=int(name.endswith('Hair'))
            if name.endswith('Hair'):self.tex[name][0].use(0)
            self.meshes[name][1].render()
        self.fbo.use();self.fbo.clear(.45,.61,.60,1,depth=1);ct.disable(gl.DEPTH_TEST);self.skytex.use(3);self.sky['eye'].value=tuple(eye);matval(self.sky,'inverseVP',np.linalg.inv(vp));self.skyvao.render()
        ct.enable(gl.DEPTH_TEST);self.shadow.use(2);self.flat.use(1);matval(self.p,'vp',vp);matval(self.p,'lightvp',self.light);self.p['eye'].value=tuple(eye)
        for name,o,k in objs:
            di,no,m=self.tex.get(name,(self.wood,self.flat,0));di.use(0);no.use(1);self.p['mode'].value=m;self.p['offset'].value=tuple(o);self.p['scale'].value=k;self.meshes[name][0].render()
        self.final.use();ct.disable(gl.DEPTH_TEST);self.rgb.use(4);self.zbuf.use(5);self.post['focus'].value=float(np.linalg.norm(eye-target));self.post['aperture'].value=2.15;self.postvao.render()
        return self.final.read(components=3,alignment=1)
def pil(p,w,h):return Image.frombytes('RGB',(w,h),p).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
def check():
    W,H=180,320;d=Film(W,H);times=[s[0]+.65 for s in SHOTS]
    for g in range(0,len(times),16):
        page=Image.new('RGB',(8*W,2*(H+23)));dr=ImageDraw.Draw(page)
        for n,t in enumerate(times[g:g+16]):
            x=n%8*W;y=n//8*(H+23);page.paste(pil(d.frame(t),W,H),(x,y));dr.text((x+3,y+H),f'{t:.2f} {SHOTS[g+n][1]}',fill='white')
        page.save(ROOT/f'qa/board{g//16}.jpg',quality=88)
    out=Image.new('RGB',(8*115,5*180));dr=ImageDraw.Draw(out)
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','18','-i','-','-vf','vflip','-c:v','libx264','-pix_fmt','yuv420p',str(ROOT/'qa/Motion_validation.mp4')];proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for row,act in enumerate(('walk','run','pickup','bend','react')):
        for n in range(24):
            t=n/18
            pic=d.frame(t,act if act!='react' else None) if act!='react' else d.frame(1.85+t)
            proc.stdin.write(pic)
            if n%3==0:out.paste(pil(pic,W,H).resize((100,176)),(n//3*115,row*180))
    proc.stdin.close();assert proc.wait()==0;out.save(ROOT/'qa/motionboard.jpg',quality=84)
def batch(groups):
    W,H=1080,1920;d=Film(W,H)
    for i in groups:
        a=round(SHOTS[i][0]*30);b=round(SHOTS[i+1][0]*30) if i+1<len(SHOTS) else 3600;dest=ROOT/f'segments/{i:02}.mp4'
        if dest.exists() or SHOTS[i][4]=='ring':continue
        start=time.time();tmp=dest.with_suffix('.partial.mp4')
        proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-vf','vflip','-c:v','libx264','-threads','2','-preset','ultrafast','-crf','18','-pix_fmt','yuv420p',str(tmp)],stdin=subprocess.PIPE)
        for idx in range(a,b):proc.stdin.write(d.frame(idx/30+.000001))
        proc.stdin.close();assert proc.wait()==0;tmp.replace(dest)
        (ROOT/f'logs/shot{i:02}.json').write_text(json.dumps(dict(shot=i,start=start,end=time.time(),frames=b-a)))
        print(f'Shot {i:02} finished in {time.time()-start:.2f}s',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('task',choices=['check','render','textures']);p.add_argument('--jobs',type=int,default=4);p.add_argument('--shots',nargs='+',type=int);o=p.parse_args();textures()
    if o.task=='check':check()
    if o.task=='render':
        ids=list(range(len(SHOTS))) if not o.shots else o.shots
        with ProcessPoolExecutor(o.jobs) as ex:list(ex.map(batch,[ids[i::o.jobs] for i in range(o.jobs)]))
