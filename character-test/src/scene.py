"""Courtyard, urgent-care bay and teaching props. Metres, Y up."""
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from setting import M,box,rounded,rod,bead,hoop,meshgeo
import trimesh
ROOT=Path(__file__).resolve().parents[1]
M.update({k:(v,0,.77,0) for k,v in dict(earth='#b48662',border='#aa6945',leaf='#39745b',leaf2='#74975b',leaf3='#537d42',grass='#8f9858',bark='#78714e',plaster='#ebd6ac',stripe='#338878',road='#7a7770',linen='#a5d5c4',mint='#d1e5d4',ox='#a64037',navy='#233c48',rubber='#242e32',amber='#ffb04f',steel='#94aaa9',glass='#54818a',blue='#368d9c',red='#da6159').items()})
def join(items):return np.concatenate(items)
def sign(path,top,bottom,bg='#175e58',fg='#fff7dc',size=(640,240)):
    im=Image.new('RGB',size,bg);d=ImageDraw.Draw(im);w,h=size;F='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    for label,frac,y in [(top,.33,.36),(bottom,.15,.74)]:
        sz=int(h*frac);font=ImageFont.truetype(F,sz)
        while d.textlength(label,font=font)>w*.9:sz-=1;font=ImageFont.truetype(F,sz)
        d.text((w*.5,h*y),label,anchor='mm',font=font,fill=fg)
    im.save(path)
def plane(cx,cy,cz,w,h):
    pts=np.array([[-.5,.5],[.5,.5],[.5,-.5],[-.5,.5],[.5,-.5],[-.5,-.5]])
    return np.column_stack([cx+pts[:,0]*w,cy+pts[:,1]*h,np.full(6,cz),np.tile([0,0,1],(6,1)),pts[:,0]+.5,.5-pts[:,1],np.tile([1,1,1,0,.75,0],(6,1))]).astype('f')
def assets():
    rng=np.random.RandomState(323);g={};a=[];add=a.append
    add(box((0,-.15,0),(65,.28,60),'earth'));add(box((0,-.014,-4.5),(50,.024,3.4),'road'))
    for x in np.arange(-12,13,2):add(box((x,.002,-4.8),(.8,.007,.055),'cream'))
    # Low courtyard wall, shaded courtyard gallery and wayfinding.
    add(box((-2,1.19,-7),(13,2.5,2),'plaster'));add(box((-2,.29,-5.97),(13,.58,.08),'stripe'))
    add(box((-2,2.66,-6.0),(13.5,.15,3.5),'stripe'))
    for x in np.arange(-7.8,5,2.2):
        add(box((x,1.22,-5.935),(1.10,.84,.08),'glass'))
        for dx in [-.51,0,.51]:add(box((x+dx,1.22,-5.874),(.045,.88,.04),'cream'))
        add(box((x,1.22,-5.875),(1.1,.045,.04),'cream'))
        add(box((x-1.0,1.25,-4.95),(.13,2.5,.13),'plaster'))
    for x,z,scale in [(-3,-1,1),(3.8,-2,.95),(-5,1,1.3),(6.3,-4,1.3),(1.8,-8,1.4),(-5,-8,1.7),(9,-8,1.5)]:
        add(rod((x,0,z),(x-.08,2.8*scale,z),.115*scale,'bark',9))
        for i in range(4):
            angle=i*1.57+rng.uniform(-.3,.3);dx=np.cos(angle)*.9*scale;dz=np.sin(angle)*.65*scale
            add(rod((x,1.75*scale,z),(x+dx,2.72*scale,z+dz),.053*scale,'bark',7))
            add(bead((x+dx,2.95*scale,z+dz),.75*scale,['leaf','leaf2','leaf3'][i%3],(1.25,.68,1)))
    # Edge vegetation made of pointed blades. Keep the centre clear for floor-level shots.
    leaves=[]
    for j in range(340):
        x,z=rng.uniform(-5,5),rng.uniform(-3,3)
        if abs(x)<1.45 and z>-.98:continue
        for i in range(3):
            xx=x+rng.uniform(-.04,.04);zz=z+rng.uniform(-.04,.04);h=rng.uniform(.08,.35);dx=rng.uniform(-.11,.11)
            leaves += [[xx-.022,.0,zz],[xx+.022,0,zz+.006],[xx+dx,h,zz+.035]]
    v=np.array(leaves);f=np.arange(len(v)).reshape(-1,3);add(meshgeo(trimesh.Trimesh(v,f,process=False),'grass'))
    for _ in range(115):
        x,z=rng.uniform(-3.7,3.7),rng.uniform(-2,2)
        if abs(x)<.55 and -.9<z<1:continue
        s=rng.uniform(.01,.045);add(box((x,.003,z),(s*2,.009,s),'border',[0,rng.uniform(0,180),0]))
    g['court']=join(a);g['clinicSign']=plane(-1.75,2.22,-5.875,2.15,.51)
    # Patient litter aligned with the body. Soft padding under the calf, clear of the ankle.
    for name,height in [('mat',.028),('cot',.63)]:
        a=[rounded((-.16,height-.025,.02),(.69,.059,1.97),.027,'linen')]
        for side in [-1,1]:
            a.append(rod((-.16+side*.365,height-.04,-1.13),(-.16+side*.365,height-.04,1.16),.019,'support',12))
        a.extend([rounded((-.16,height+.053,-.66),(.46,.10,.29),.044,'mint'),rounded((-.11,height+.047,.48),(.40,.092,.23),.042,'mint')])
        if name=='cot':
            for x in [-.44,.12]:
                for z in [-.71,.71]:
                    a.append(rod((x,.12,z),(x,height,z),.026,'steel',12));a.append(rod((x-.037,.09,z),(x+.037,.09,z),.084,'rubber',16))
            a.append(box((-.16,.28,.04),(.59,.045,1.4),'steel'))
        g[name]=join(a)
    a=[box((0,-.11,0),(15,.2,14),'mint'),box((0,1.6,-3.6),(11,3.4,.14),'cream'),box((0,.48,-3.51),(10,1.,.05),'stripe')]
    for x in [-3.3,-2.1,-.9,.3,1.5,2.7]:
        a.extend([box((x,2.0,-3.48),(1.,.9,.045),'glass'),box((x,2.0,-3.43),(.035,.9,.032),'cream')])
    a.extend([rounded((1.25,1.5,-1.65),(.55,.37,.08),.03,'base'),rod((1.25,.09,-1.65),(1.25,1.34,-1.65),.022,'steel')])
    for x in np.arange(-5,6):a.append(box((x,.001,0),(.006,.002,12),'steel'))
    for z in np.arange(-5,6):a.append(box((0,.002,z),(12,.002,.006),'steel'))
    g['ward']=join(a);g['monitor']=plane(1.25,1.51,-1.6,.49,.28);g['wardSign']=plane(-1.15,1.46,-3.39,1.6,.45)
    # Ambulance in three-quarter view with cab windows, panel seam, lights and wheels.
    a=[rounded((0,.75,0),(2.54,.73,1.0),.15,'cream'),rounded((-.32,1.19,0),(1.78,.59,.99),.10,'cream'),rounded((.76,1.03,0),(.68,.45,.91),.10,'glass')]
    for z in [-.51,.51]:
        a.append(box((-.05,.76,z),(2.31,.13,.016),'stripe'))
        a.append(box((-.52,1.19,z),(.42,.11,.025),'blue'));a.append(box((-.52,1.19,z),(.12,.36,.025),'blue'))
        a.append(box((.13,1.19,z),(.38,.32,.016),'glass'));a.append(box((.42,.91,z),(.22,.035,.032),'steel'))
        for x in [-.81,.84]:
            a.append(rod((x,.39,z-.065),(x,.39,z+.065),.266,'rubber',20));a.append(rod((x,.39,z-.076),(x,.39,z+.076),.145,'steel',16))
    a.extend([rounded((.05,1.53,0),(.34,.105,.56),.035,'blue'),box((1.25,.71,.28),(.07,.118,.23),'light')]);g['van']=join(a)
    # Belt remains off the person at all times. The buckle and holes identify the prop.
    a=[rounded((0,.015,0),(.72,.026,.075),.010,'bark')]
    for x in np.linspace(-.29,-.08,6):a.append(bead((x,.029,.003),.007,'rubber',(1,.22,1)))
    for x in [.26,.38]:a.append(rod((x,.041,-.052),(x,.041,.052),.009,'brass'))
    for z in [-.052,.052]:a.append(rod((.26,.041,z),(.38,.041,z),.009,'brass'))
    a.append(rod((.28,.044,0),(.37,.044,0),.006,'brass'));g['belt']=join(a)
    receiver=join([rounded((0,0,0),(.073,.15,.012),.006,'navy'),bead((-.018,.052,-.007),.008,'glass',(1,1,.37)),bead((-.017,.032,-.007),.005,'glass',(1,1,.37))])
    from scipy.spatial.transform import Rotation as R
    side=R.from_euler('y',66,degrees=True).as_matrix();receiver[:,:3]=receiver[:,:3]@side.T;receiver[:,3:6]=receiver[:,3:6]@side.T;g['receiver']=receiver
    g['phone']=rounded((0,0,0),(.072,.141,.012),.006,'navy');g['screen']=plane(0,0,.0068,.064,.126)
    # First-aid items on a separate blue demonstration surface.
    g['desk']=rounded((0,-.125,0),(2.5,.25,1.8),.06,'stripe')
    g['ice']=join([rounded((x,.04,z),(.082,.074,.079),.014,'mint',[0,ang,0]) for x,z,ang in [(-.04,0,10),(.048,.06,38),(.012,-.065,27)]])
    g['herbs']=join([bead((np.sin(i)*.082,.028,np.cos(i)*.086),.065,'leaf2',(1,.18,.50)) for i in range(7)])
    a=[rod((0,.034,-.095),(0,.034,.095),.049,'glass',24),rod((0,.034,-.115),(0,.034,-.071),.052,'steel',20)];g['vial']=join(a)
    return g
