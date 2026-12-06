from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent/'base'))
from actor import norm,smooth,R,np,basis
# time, shot target, angle, field height at arrival, mode
SHOTS=[
(0,'snake','ground',.76,'strike'),(1.85,'reaction','front',1.50,'react'),(3.85,'helper','side',2.28,'rush'),(5.58,'belt','desk',1.0,'belt'),(7.58,'pair','wide',3.25,'call'),(9.13,'callhand','shoulder',.72,'call'),(11.30,'phone','insert',.21,'dial'),(14.47,'phone','insert2',.17,'dial'),(18.78,'snake','top',1.27,'exit'),(22.48,'snake','side',1.06,'exit'),(25.17,'helper','shoulder',1.24,'call'),(28.08,'pair','wide',2.9,'aid'),(31.30,'callhand','side',.82,'call'),(34.25,'helper','front',.80,'call'),(36.83,'face','over',.83,'aid'),(39.55,'pair','high',2.38,'aid'),(42.62,'limb','side',1.03,'aid'),(45.68,'ankle','top',.70,'aid'),(48.33,'van','road',5.0,'drive'),(51.34,'van','side',3.9,'drive'),(54.43,'helper','over',1.48,'aid'),(56.08,'ankle','ground',.58,'shoe'),(59.83,'ankle','top',.53,'shoe'),(63.06,'ankle','side',.55,'shoe'),(65.40,'ring','desk',.5,'ring'),(68.40,'limb','over',.96,'aid'),(70.62,'support','side',.71,'aid'),(73.74,'limb','top',.78,'aid'),(76.42,'belt','desk2',.96,'belt'),(79.07,'belt','desk',.77,'belt'),(82.07,'face','over',.76,'aid'),(84.90,'ice','desk2',.42,'ice'),(86.48,'herbs','desk',.46,'herbs'),(88.39,'van','road',4.8,'drive'),(91.22,'face','side',.64,'ward'),(93.72,'pair','over',2.52,'ward'),(96.63,'face','front',.79,'ward'),(99.01,'wardwide','wide',2.86,'ward'),(101.7,'monitor','monitor',.89,'ward'),(103.5,'vial','desk2',.43,'vial'),(105.98,'chest','over',.96,'ward'),(108.91,'helper','side',.99,'ward'),(111.54,'face','over',.80,'ward'),(113.55,'pair','high',2.38,'ward'),(115.94,'snake','side',1.12,'exit'),(117.05,'limb','top',.91,'aid'),(118.16,'wardwide','wide',3.35,'ward')]
def shot(t):return max(i for i,s in enumerate(SHOTS) if s[0]<=max(0,t))
def transform(w,rot,offset):
    w[:,:3,3]=w[:,:3,3]@rot.T+offset;w[:,:3,:3]=rot@w[:,:3,:3];return w
def v(*x):return np.array(x,dtype=float)
def poses(A,H,t,mode,test=None):
    s=t-SHOTS[shot(t)][0];out={}
    if test:
        n=test
        if n=='walk':w=A.pose('Walk',t);transform(w,np.eye(3),v(0,0,.65*(t-.6)))
        elif n=='run':w=A.native_pose('f_run_neutral',t%1.0);transform(w,np.eye(3),v(0,0,.77*(t-.6)))
        elif n=='pickup':
            w=A.native_pose('f_crouch_in',min(1.3,t));y=.38+.33*smooth((t-.55)/.6);A.grip(w,v(-.26,y,.30),.15)
        else:w=A.native_pose('f_crouch_in',min(1.45,t))
        return w,None,{}
    floor=.63 if mode=='ward' else .028
    if mode in ('strike','react','rush'):
        if mode=='strike':
            w=A.pose('Idle',.9+.38*t);A.face(w,20,-12)
        else:
            w=A.native_pose('f_crouch_in',1.0+.65*smooth(s/.62));A.swivel(w,'Spine',R.from_euler('x',21,degrees=True).as_matrix());A.face(w,21,-13)
            if mode=='react':
                A.plant(w,'Left',v(.20,.115,.32),A.pose('Idle',0)[A.ids['LeftFoot'],:3,:3],0)
                A.armik(w,'Left',A.xyz(w,'LeftFoot')+v(.025,.073,.006),v(.33,.46,.41))
        transform(w,np.eye(3),v(-.12,0,0))
    else:
        w=A.pose('Idle',1.1+t*.23);A.face(w,-2+1.2*np.sin(t*1.35),8*np.sin(.37*t))
        # Bring forearms alongside the abdomen; preserve finger posture from the source clip.
        A.armik(w,'Right',v(-.13,.99,.166),v(-.36,.93,-.03));A.armik(w,'Left',v(.15,1.03,.17),v(.36,1,-.04))
        rx=R.from_euler('x',-90,degrees=True).as_matrix();transform(w,rx,v(-.16,floor+.137,.89))
    if mode in ('call','dial','rush','strike','exit'):
        hw=H.pose('Phone' if mode in ('call','dial') else ('Walk' if mode=='rush' else 'Idle'),.81+t*(.95 if mode=='rush' else .55))
        if mode in ('call','dial'):
            head=H.xyz(hw,'Head');H.armik(hw,'Right',head+v(-.145,-.045,.054),v(-.44,1.22,.10))
            palm=H.xyz(hw,'RightHand');kn=H.xyz(hw,'RightHandMiddle1')-palm
            spread=H.xyz(hw,'RightHandPinky1')-H.xyz(hw,'RightHandIndex1')
            H.swivel(hw,'RightHand',basis(v(0,-.09,-1),v(.045,1,.105))@basis(spread,kn).T)
            for finger in ['Index','Middle','Ring','Pinky']:
                H.aim(hw,'RightHand'+finger+'1','RightHand'+finger+'2',v(.40,.92,.08))
                H.aim(hw,'RightHand'+finger+'2','RightHand'+finger+'3',v(.88,.44,-.03))
            H.aim(hw,'RightHandThumb1','RightHandThumb2',v(.49,.26,.83))
        H.face(hw,9,-12)
        pos=v(.65,0,-.04+.35*(s-1) if mode=='rush' else -.28);rr=R.from_euler('y',-24,degrees=True).as_matrix()
    else:
        hw=H.native_pose('f_crouch_idle',.11+(t*.39)%1.2) if mode!='ward' else H.pose('Idle',.9+t*.4)
        H.face(hw,18,8)
        if mode=='ward':
            H.armik(hw,'Right',v(-.29,1.04,.24),v(-.41,1.19,0))
        else:
            H.armik(hw,'Right',v(-.19,.33,.37),v(-.38,.55,.05))
        pos=v(.48,0,-.04);rr=R.from_euler('y',-68,degrees=True).as_matrix()
    if mode=='shoe':pos=v(.45,0,.71);rr=R.from_euler('y',-93,degrees=True).as_matrix()
    transform(hw,rr,pos)
    if mode=='shoe':
        rem=float(smooth((t-63.06)/1.18)) if t>=63.06 else 0
        hand=A.xyz(w,'LeftFoot')+v(.06+.17*rem,.025+.11*np.sin(np.pi*rem)+.045*rem,.012+.13*rem)
        H.armik(hw,'Right',hand,v(.54,.43,.62))
    return w,hw,{}
def anchor(A,H,w,hw,t,key,mode):
    if key=='snake':return snakepoint(t,mode)+v(0,.065,.29 if mode=='strike' else .10)
    if key=='reaction':return (A.xyz(w,'Head')+A.xyz(w,'LeftFoot'))/2
    if key=='belt':return v(.19,.034,0)
    if key in ('ice','herbs','vial','ring'):return v(0,.044,0)
    if key=='phone':return v(0,.12,0)
    if key=='van':return vanpoint(t)+v(0,.88,0)
    if key=='monitor':return v(1.25,1.50,-1.60)
    if key=='wardwide':return v(-.08,.99,-.15)
    if key=='pair':return v(.06,.75 if mode=='ward' else (.82 if mode=='call' else .51),-.05)
    if key=='helper':return H.xyz(hw,'Head')+v(0,-.10,0)
    if key=='callhand':return (H.xyz(hw,'Head')+H.xyz(hw,'RightHand'))/2
    if key=='face':return A.xyz(w,'Head')+v(0,.055,0)
    if key=='chest':return (A.xyz(w,'Neck')+A.xyz(w,'Spine1'))/2
    if key=='support':return v(-.11,.158,.51)
    if key=='limb':return (A.xyz(w,'LeftLeg')+A.xyz(w,'LeftFoot'))/2
    return A.xyz(w,'LeftFoot')+v(0,.025,.008)
def snakepoint(t,mode):
    s=t-SHOTS[shot(t)][0];return v(.25+(.30 if mode=='exit' else .19)*s,.008,.24+.27*s)
def vanpoint(t):
    s=t-SHOTS[shot(t)][0];return v(-2.9+1.03*min(s,3.9),-.105,-3.73)
angles={'ground':(.95,.33,1.3),'drop':(.56,1.12,.85),'side':(1.35,.57,.85),'shoulder':(-.63,.36,.88),'front':(-.15,.85,1.35),'over':(-.69,1.35,.71),'top':(.05,2,.40),'high':(-.85,1.55,.9),'wide':(.5,.75,1.94),'road':(.64,.25,1.66),'desk':(.83,1.45,1.27),'desk2':(-.52,.73,1.22),'monitor':(-.20,.10,1.),'insert':(-.2,.12,1.),'insert2':(.35,.0,1.)}
def camera(A,H,w,hw,t,test=None):
    i=shot(t);start,key,angle,height,mode=SHOTS[i];s=t-start
    if test:
        target=v(0,.85,.13);return target+v(.42,.13,3.2),target,39.
    target=anchor(A,H,w,hw,t,key,mode);vec=np.array(angles[angle],float)
    if key in ('face','chest') and mode in ('aid','ward'):vec=v(.30,1.42,.92) if angle!='side' else v(1.00,1.06,.62)
    if key in ('helper','callhand') and mode=='call':vec=v(-.72,.28,1.26) if angle!='front' else v(.25,.22,1.36)
    if key=='reaction':vec=v(.63,.36,1.52)
    if key=='snake' and mode=='strike':vec=v(.67,.47,1.62)
    if key=='wardwide':vec=v(.32,1.0,1.55)
    # 0.24–0.58 second acceleration into the focal point, followed by slow lateral drift.
    rapidly=smooth(s/(.31+.075*(i%4)));settle=1-np.exp(-s*.76)
    arc=(1-rapidly)*(-.27 if i%2 else .30)+.15*settle*(-1 if i%3==0 else 1)
    vec=R.from_euler('y',arc).as_matrix()@vec
    if angle in ('drop','top','high'):vec[1]+=(1-rapidly)*.8
    h=height*((.67+.33*rapidly) if i%4==2 else (1.52-.52*rapidly))*(1-.035*settle)
    fov=36 if key not in ('wardwide','pair','van') else 43.;dist=h/(2*np.tan(np.deg2rad(fov)/2))
    return target+norm(vec)*dist,target,fov
