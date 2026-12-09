import * as T from 'three';
import {gsap} from 'gsap';
const W=1920,H=1080,cl=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)),mix=(a,b,t)=>a+(b-a)*t;
const E=(t,a,b)=>{let x=cl((t-a)/(b-a));return x*x*(3-2*x)};
const out=document.querySelector('#out'), ctx=out.getContext('2d',{alpha:false});
const R=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,alpha:false,powerPreference:'high-performance'});
R.setSize(W,H,false);R.setPixelRatio(1);R.outputColorSpace=T.SRGBColorSpace;R.toneMapping=T.NoToneMapping;
const scene=new T.Scene();scene.background=new T.Color('#e3eeeb');scene.fog=new T.Fog('#e3eeeb',45,115);
const camera=new T.PerspectiveCamera(38,W/H,.08,220);
scene.add(new T.HemisphereLight(0xffffff,0x9cb5bb,2.2));
const sun=new T.DirectionalLight(0xfff5e6,2.15);sun.position.set(-23,38,16);scene.add(sun);
const fill=new T.DirectionalLight(0xd7eaff,.45);fill.position.set(20,9,-22);scene.add(fill);
const mat=(color,extra={})=>new T.MeshStandardMaterial({color,roughness:.77,metalness:0,...extra});
const basic=(color,extra={})=>new T.MeshBasicMaterial({color,...extra});
const white=mat('#fafbf8'),trim=mat('#ffffff'),stone=mat('#d5e1dd'),glass=mat('#41687a',{roughness:.4,metalness:.2}),dark=mat('#203a41'),orange=mat('#ff884b'),blue=basic('#1671ff');
const boxGeo=new T.BoxGeometry(1,1,1);
function box(parent,x,y,z,w,h,d,material){const m=new T.Mesh(boxGeo,material);m.scale.set(w,h,d);m.position.set(x,y,z);parent.add(m);return m}
function plane(parent,x,y,z,w,h,material){let m=new T.Mesh(new T.PlaneGeometry(w,h),material);m.rotation.x=-Math.PI/2;m.position.set(x,y,z);parent.add(m);return m}
const ground=plane(scene,0,-.86,0,220,220,mat('#e3eeeb'));
const shadowCanvas=document.createElement('canvas');shadowCanvas.width=256;shadowCanvas.height=256;let sctx=shadowCanvas.getContext('2d');let sg=sctx.createRadialGradient(128,128,15,128,128,126);sg.addColorStop(0,'rgba(25,47,54,0.38)');sg.addColorStop(.55,'rgba(25,47,54,0.17)');sg.addColorStop(1,'rgba(25,47,54,0)');sctx.fillStyle=sg;sctx.fillRect(0,0,256,256);
const shadowTex=new T.CanvasTexture(shadowCanvas);
const sm=new T.MeshBasicMaterial({map:shadowTex,transparent:true,depthWrite:false});
plane(scene,1,-.84,2,34,54,sm);
function round(c,x,y,w,h,r){c.beginPath();c.roundRect(x,y,w,h,r)}
function rect(c,x,y,w,h,r,fill){round(c,x,y,w,h,r);c.fillStyle=fill;c.fill()}
function txt(c,s,x,y,size=30,color='#17323d',weight=600,align='left'){c.font=weight+' '+size+'px Arial, sans-serif';c.fillStyle=color;c.textAlign=align;c.textBaseline='middle';c.fillText(s,x,y)}
function line(c,pts,color,width){c.beginPath();pts.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));c.strokeStyle=color;c.lineWidth=width;c.lineJoin='round';c.lineCap='round';c.stroke()}
function dot(c,x,y,r,color){c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=color;c.fill()}
function pin2(c,x,y,size,color='#ff8347'){c.save();c.translate(x,y);c.scale(size/36,size/36);c.beginPath();c.moveTo(0,18);c.bezierCurveTo(-6,8,-17,-1,-17,-12);c.arc(0,-12,17,Math.PI,0);c.bezierCurveTo(17,-1,6,8,0,18);c.fillStyle=color;c.fill();dot(c,0,-12,6,'#fff');c.restore()}
const photo=new Image();photo.src='./steak.jpg';await new Promise(r=>{photo.onload=r;photo.onerror=r;if(photo.complete)r()});
function food(c,x,y,w,h,r=15){c.save();round(c,x,y,w,h,r);c.clip();if(photo.naturalWidth){const k=Math.max(w/photo.naturalWidth,h/photo.naturalHeight);c.drawImage(photo,x+(w-photo.naturalWidth*k)/2,y+(h-photo.naturalHeight*k)/2,photo.naturalWidth*k,photo.naturalHeight*k)}else{let g=c.createLinearGradient(x,y,x+w,y+h);g.addColorStop(0,'#2d211c');g.addColorStop(1,'#a15738');c.fillStyle=g;c.fillRect(x,y,w,h);c.save();c.translate(x+w*.5,y+h*.5);c.rotate(-.24);c.fillStyle='#e6d1b7';c.beginPath();c.ellipse(0,0,w*.43,h*.43,0,0,7);c.fill();c.fillStyle='#7b301c';c.beginPath();c.ellipse(0,0,w*.3,h*.26,0,0,7);c.fill();for(let i=-3;i<4;i++){c.strokeStyle='#341d17';c.lineWidth=h*.025;c.beginPath();c.moveTo(i*w*.072,-h*.2);c.lineTo(i*w*.072+w*.06,h*.2);c.stroke()}c.restore()}c.restore()}
const roadX=[-8,-2,4,10], roadZ=[-12,-4,4,12], roadW=1.72;
const route=[[-8,12],[-8,4],[4,4],[4,-4],[7.2,-4]];
let seglen=[],total=0;for(let i=1;i<route.length;i++){let l=Math.hypot(route[i][0]-route[i-1][0],route[i][1]-route[i-1][1]);seglen.push(l);total+=l}
function routeAt(p){let d=cl(p)*total;for(let i=0;i<seglen.length;i++){if(d<=seglen[i]||i===seglen.length-1){let k=cl(d/seglen[i]);return [mix(route[i][0],route[i+1][0],k),mix(route[i][1],route[i+1][1],k)]}d-=seglen[i]}return route.at(-1)}
function routePart(p){let d=cl(p)*total,a=[route[0]];for(let i=0;i<seglen.length;i++){if(d>=seglen[i]){a.push(route[i+1]);d-=seglen[i]}else{a.push([mix(route[i][0],route[i+1][0],d/seglen[i]),mix(route[i][1],route[i+1][1],d/seglen[i])]);break}}return a}
let seed=17;function rand(){seed=(seed*1664525+1013904223)>>>0;return seed/4294967296}
const blocks=[],trees=[];
for(let ix=0;ix<3;ix++)for(let iz=0;iz<3;iz++){
 let x=(roadX[ix]+roadX[ix+1])/2,z=(roadZ[iz]+roadZ[iz+1])/2;
 if(ix===2&&iz===0){blocks.push({x:7.1,z:-7.9,w:4.0,d:4.3,h:2.35,joe:true});trees.push([9.05,-10.35]);continue}
 if(ix===2&&iz===1){trees.push([9.5,2.0],[5.1,2.4],[9.5,-1.9]);continue}
 if(ix===0&&iz===1){trees.push([x-1.1,z-1.4],[x+1.1,z+.9],[x-.9,z+2.0]);continue}
 if(ix===1&&iz===2){trees.push([x-1.2,z-1.9],[x+1.15,z+1.1],[x-1.2,z+2]);continue}
 for(let k=0;k<2;k++){blocks.push({x:x+(.2-rand()*.4),z:z+(k?1.75:-1.75),w:3.5+rand()*.5,d:2.5+rand()*.35,h:2.8+rand()*3.8});}
}
for(let z of [-15,-9,-1,7,15]){trees.push([-9.45,z],[9.08,z]);}
for(let x of [-6.5,.0,5.4])trees.push([x,5.45],[x,-5.35]);
const MW=880,MH=1440, mapCanvas=document.createElement('canvas');mapCanvas.width=MW;mapCanvas.height=MH;const mc=mapCanvas.getContext('2d');
const mapTex=new T.CanvasTexture(mapCanvas);mapTex.colorSpace=T.SRGBColorSpace;mapTex.anisotropy=4;
const terrainCanvas=document.createElement('canvas');terrainCanvas.width=MW;terrainCanvas.height=MH;const tc=terrainCanvas.getContext('2d');
const mx=x=>(x+11)*40,mz=z=>(z+18)*40;
function mapBase(c,labels=true){c.fillStyle='#dce7de';c.fillRect(0,0,MW,MH);for(let i=0;i<roadX.length;i++){const x=mx(roadX[i]);c.fillStyle='#c5d4cc';c.fillRect(x-44,0,88,MH);c.fillStyle='#fcfdfa';c.fillRect(x-roadW*20,0,roadW*40,MH)}for(let z of roadZ){const y=mz(z);c.fillStyle='#c5d4cc';c.fillRect(0,y-44,MW,88);c.fillStyle='#fcfdfa';c.fillRect(0,y-roadW*20,MW,roadW*40)}for(let x of roadX)for(let z of roadZ){c.fillStyle='#fcfdfa';c.fillRect(mx(x)-roadW*20,mz(z)-roadW*20,roadW*40,roadW*40)}
 if(labels){for(const b of blocks){rect(c,mx(b.x-b.w/2),mz(b.z-b.d/2),b.w*40,b.d*40,9,b.joe?'#f5c5a8':'#bfcfca')}for(const tr of trees)dot(c,mx(tr[0]),mz(tr[1]),12,'#a2cba2');txt(c,'MAPLE PARK',mx(-5),mz(0),18,'#679480',700,'center');txt(c,'PARK AVE',mx(-.2),mz(4)+22,15,'#7d9993',700,'center');txt(c,'CEDAR ST',mx(-5.5),mz(-4)+20,15,'#7d9993',700,'center');txt(c,'MARKET ST',mx(1),mz(12)+20,15,'#7d9993',700,'center')}
}
mapBase(tc,false);const terrainTex=new T.CanvasTexture(terrainCanvas);terrainTex.colorSpace=T.SRGBColorSpace;terrainTex.anisotropy=8;
const city=new T.Group();scene.add(city);
plane(city,0,.060,0,22,36,new T.MeshBasicMaterial({map:terrainTex}));
box(city,0,-.36,0,22.25,.69,36.25,stone);
const rise=new T.Group();city.add(rise);
function facade(w,h,joe=false){let c=document.createElement('canvas');c.width=512;c.height=512;let q=c.getContext('2d');q.fillStyle=joe?'#f4f1e9':'#f6f8f6';q.fillRect(0,0,512,512);let cols=Math.max(2,Math.floor(w/.85)),rows=Math.max(1,Math.floor(h/1.15));for(let j=0;j<rows;j++){for(let i=0;i<cols;i++){let x=512*(i+.24)/cols,y=512*(j+.24)/rows,ww=512*.52/cols,hh=512*.53/rows;q.fillStyle='#c9d7d7';q.fillRect(x-5,y-5,ww+10,hh+10);let g=q.createLinearGradient(x,y,x+ww,y+hh);g.addColorStop(0,'#8cb4c2');g.addColorStop(1,'#406579');q.fillStyle=g;q.fillRect(x,y,ww,hh);q.fillStyle='rgba(255,255,255,.28)';q.fillRect(x+ww*.15,y,ww*.14,hh)}q.fillStyle='#e1e8e5';q.fillRect(0,512*(j+1)/rows-8,512,8)}let t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return mat('#ffffff',{map:t})}
function labelTex(s,fg,bg){let c=document.createElement('canvas');c.width=1024;c.height=256;let q=c.getContext('2d');q.fillStyle=bg;q.fillRect(0,0,1024,256);txt(q,s,512,130,132,fg,800,'center');let t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;return t}
for(const b of blocks){const g=new T.Group();g.position.set(b.x,.065,b.z);rise.add(g);plane(g,.22,.015,.25,b.w+1.5,b.d+1.5,sm);if(b.joe){box(g,0,b.h/2,0,b.w,b.h,b.d,white);box(g,0,b.h+.07,0,b.w+.18,.2,b.d+.18,trim);box(g,0,b.h+.2,0,b.w-.38,.13,b.d-.35,dark);box(g,0,.72,b.d/2+.018,b.w-.44,1.23,.025,dark);for(let i=-1;i<=1;i++){box(g,i*1.08,.75,b.d/2+.04,.89,1.03,.035,glass);box(g,i*1.08,.75,b.d/2+.065,.035,1.03,.035,trim)}box(g,0,1.52,b.d/2+.27,b.w+.18,.18,.53,orange);for(let i=-4;i<=4;i++){box(g,i*.42,1.51,b.d/2+.55,.21,.16,.055,i%2===0?trim:orange)}
 const sign=new T.Mesh(new T.PlaneGeometry(3.25,.68),new T.MeshBasicMaterial({map:labelTex("JOE'S",'#ffffff','#203b43')}));sign.position.set(0,1.97,b.d/2+.025);g.add(sign);box(g,-.97,.13,b.d/2+.48,1.15,.18,.65,stone);box(g,.97,.13,b.d/2+.48,1.15,.18,.65,stone);for(let i of [-1,1]){box(g,i*1.75,.15,b.d/2+.35,.42,.3,.42,stone);const plant=new T.Mesh(new T.IcosahedronGeometry(.26,1),mat('#4ca779'));plant.position.set(i*1.75,.47,b.d/2+.35);g.add(plant)}
 }else{const fw=facade(b.w,b.h),fd=facade(b.d,b.h);box(g,0,b.h/2,0,b.w,b.h,b.d,[fd,fd,trim,white,fw,fw]);box(g,0,b.h+.045,0,b.w+.16,.13,b.d+.16,trim);box(g,0,b.h+.14,0,b.w-.45,.14,b.d-.45,stone);box(g,0,.12,0,b.w+.16,.24,b.d+.16,stone)}
}
const trunk=mat('#ad8c65'),leafM=[mat('#72ba8e'),mat('#89c99a'),mat('#4c9e7d')];for(const [x,z] of trees){const g=new T.Group();g.position.set(x,.065,z);rise.add(g);plane(g,.09,.01,.12,1.8,1.8,sm);let h=.85+rand()*.4;box(g,0,h/2,0,.12,h,.12,trunk);for(let i=0;i<3;i++){const l=new T.Mesh(new T.IcosahedronGeometry(.36+rand()*.13,1),leafM[i]);l.position.set((i-1)*.18,h+.16+rand()*.26,(i%2)*.16);g.add(l)}}
const route3=new T.Group();city.add(route3);
function segment(p,q,width,material,y){let dx=q[0]-p[0],dz=q[1]-p[1],l=Math.hypot(dx,dz);let m=box(route3,(p[0]+q[0])/2,y,(p[1]+q[1])/2,width,.023,l,material);m.rotation.y=Math.atan2(dx,dz)}
const routeBorder=basic('#ffffff');for(let i=1;i<route.length;i++){segment(route[i-1],route[i],.43,routeBorder,.10);segment(route[i-1],route[i],.29,blue,.125)}for(let p of route){for(let [r,m,y] of [[.215,routeBorder,.105],[.145,blue,.131]]){let d=new T.Mesh(new T.CircleGeometry(r,32),m);d.rotation.x=-Math.PI/2;d.position.set(p[0],y,p[1]);route3.add(d)}}
const marker=new T.Group();marker.position.set(7.1,4.35,-7.9);rise.add(marker);
const pinShape=new T.Shape();pinShape.moveTo(0,-.62);pinShape.bezierCurveTo(-.3,-.2,-.67,.14,-.67,.58);pinShape.bezierCurveTo(-.67,1.48,.67,1.48,.67,.58);pinShape.bezierCurveTo(.67,.14,.3,-.2,0,-.62);
const hole=new T.Path();hole.absarc(0,.59,.24,0,Math.PI*2,true);pinShape.holes.push(hole);
const pinmesh=new T.Mesh(new T.ExtrudeGeometry(pinShape,{depth:.19,bevelEnabled:true,bevelSize:.065,bevelThickness:.065,bevelSegments:3,steps:1,curveSegments:32}),orange);marker.add(pinmesh);
const phone=new T.Group();scene.add(phone);
function roundedShape(w,h,r){let x=-w/2,y=-h/2,s=new T.Shape();s.moveTo(x+r,y);s.lineTo(x+w-r,y);s.quadraticCurveTo(x+w,y,x+w,y+r);s.lineTo(x+w,y+h-r);s.quadraticCurveTo(x+w,y+h,x+w-r,y+h);s.lineTo(x+r,y+h);s.quadraticCurveTo(x,y+h,x,y+h-r);s.lineTo(x,y+r);s.quadraticCurveTo(x,y,x+r,y);return s}
let shell=new T.Mesh(new T.ExtrudeGeometry(roundedShape(23.25,37.45,1.65),{depth:.62,bevelEnabled:true,bevelSize:.13,bevelThickness:.13,bevelSegments:4,curveSegments:24}),mat('#273c46',{metalness:.7,roughness:.29}));shell.rotation.x=-Math.PI/2;shell.position.y=-.71;phone.add(shell);
let bezel=new T.Mesh(new T.ShapeGeometry(roundedShape(22.85,37.05,1.45),24),basic('#111f25'));bezel.rotation.x=-Math.PI/2;bezel.position.y=.047;phone.add(bezel);
const screenMat=new T.MeshBasicMaterial({map:mapTex,transparent:true,depthWrite:false});plane(phone,0,.068,0,22,36,screenMat);
const gl=document.createElement('canvas');gl.width=256;gl.height=420;const gc=gl.getContext('2d');let gg=gc.createLinearGradient(0,0,256,420);gg.addColorStop(0,'rgba(255,255,255,.22)');gg.addColorStop(.37,'rgba(255,255,255,.02)');gg.addColorStop(.49,'rgba(255,255,255,.12)');gg.addColorStop(.55,'rgba(255,255,255,0)');gg.addColorStop(1,'rgba(255,255,255,.035)');round(gc,0,0,256,420,15);gc.fillStyle=gg;gc.fill();const gt=new T.CanvasTexture(gl);const gmat=new T.MeshBasicMaterial({map:gt,transparent:true,opacity:.75,depthWrite:false});plane(phone,0,.081,0,22,36,gmat);
box(phone,11.69,-.31,-5.5,.15,.28,3.5,mat('#75909a'));box(phone,-11.69,-.3,-3.9,.15,.25,2.1,mat('#75909a'));
const state={typing:0,tap:0,result:0,route:0,city:0,ui:1,arrive:0,card1:0,card2:0,brand:0};
const tl=gsap.timeline({paused:true});tl.to(state,{typing:23,duration:1.85,ease:'none'},.62).to(state,{tap:1,duration:.12,ease:'power2.out'},2.62).to(state,{tap:0,duration:.25,ease:'power2.out'},2.74).to(state,{result:1,duration:.62,ease:'back.out(1.45)'},2.96).to(state,{route:1,duration:1.48,ease:'power1.inOut'},4.38).to(state,{ui:0,duration:1.0,ease:'power2.inOut'},6.25).to(state,{city:1,duration:1.7,ease:'power3.out'},6.67).to(state,{arrive:1,duration:.5,ease:'power2.out'},15.5).to(state,{card1:1,duration:.58,ease:'back.out(1.25)'},16.27).to(state,{card2:1,duration:.55,ease:'back.out(1.2)'},16.89).to(state,{brand:1,duration:.65,ease:'power2.out'},18.22);
const query='steak restaurant nearby';
function screen(t){mc.clearRect(0,0,MW,MH);mc.save();round(mc,0,0,MW,MH,52);mc.clip();mapBase(mc,true);if(state.route>0){const pts=routePart(state.route).map(([x,z])=>[mx(x),mz(z)]);line(mc,pts,'#fff',25);line(mc,pts,'#1671ff',15);dot(mc,mx(-8),mz(12),25,'#fff');dot(mc,mx(-8),mz(12),18,'#1671ff');}if(state.result>.02)pin2(mc,mx(7.2),mz(-4),50);mc.globalAlpha=cl(state.ui);let bg=mc.createLinearGradient(0,0,0,352);bg.addColorStop(0,'#ffffff');bg.addColorStop(.82,'#ffffff');bg.addColorStop(1,'rgba(255,255,255,0)');mc.fillStyle=bg;mc.fillRect(0,0,MW,360);
txt(mc,'9:41',52,42,25,'#203a41',700);rect(mc,368,20,144,44,22,'#111e25');txt(mc,'●  ▰  ▮',830,42,23,'#213840',700,'right');
pin2(mc,72,123,39);txt(mc,'mappetite',108,113,47,'#153643',800);txt(mc,'Find your next bite.',108,161,24,'#73908d',500);
rect(mc,35,205,810,94,25,'#edf3f3');dot(mc,76,251,15,'#c0cfce');mc.strokeStyle='#55736f';mc.lineWidth=4;mc.beginPath();mc.arc(73,248,13,0,Math.PI*2);mc.stroke();line(mc,[[84,259],[95,270]],'#55736f',4);
const sub=query.slice(0,Math.floor(state.typing+.05));txt(mc,sub||'What are you craving?',112,252,31,sub?'#1a343e':'#839997',600);if(t>.55&&t<2.65&&Math.floor(t*5)%2===0){mc.font='600 31px Arial';let x=112+mc.measureText(sub).width+3;mc.fillStyle='#1875ff';mc.fillRect(x,233,3,37)}
rect(mc,663+state.tap*4,214+state.tap*5,171-state.tap*8,76-state.tap*10,22,state.tap>.4?'#0755cc':'#1671ff');txt(mc,'Search',748,252,29,'#fff',700,'center');if(t>2.6&&t<2.99){let v=E(t,2.6,2.99);mc.globalAlpha=(1-v)*.75*state.ui;mc.beginPath();mc.arc(748,252,25+v*56,0,7);mc.strokeStyle='#1671ff';mc.lineWidth=5;mc.stroke();mc.globalAlpha=cl(state.ui)}
if(state.result>0){let a=cl(state.result),y=1138+(1-a)*180;mc.globalAlpha=a*cl(state.ui);mc.save();mc.shadowColor='rgba(20,49,56,.22)';mc.shadowBlur=26;mc.shadowOffsetY=10;rect(mc,30,y,820,222,29,'#fff');mc.restore();food(mc,47,y+17,225,188,18);txt(mc,"Joe's Steakhouse",297,y+47,41,'#17343d',800);txt(mc,'★ 4.7  ·  $25–45',297,y+99,32,'#bf6c2b',700);txt(mc,'Open  ·  Closes 10:00 PM',297,y+146,27,'#397963',600);txt(mc,'1.2 mi  •  Steakhouse',297,y+184,24,'#72908f',500);mc.globalAlpha=cl(state.ui)}
rect(mc,334,1403,212,9,5,'#273c46');mc.restore();mapTex.needsUpdate=true}
function v(x,y,z){return new T.Vector3(x,y,z)}
function cam(a,b,k){return a.clone().lerp(b,k)}
const startP=v(-12,58,33),startL=v(0,0,0),endP=v(-8,2.35,14.7),endL=v(-8,1.2,5.0);
const finalP=v(8.2,2.9,1.25),finalL=v(9.35,2.05,-7.9);
function cameraPose(t){
 if(t<6.25){let k=E(t,0,5.9);camera.position.copy(cam(startP,v(-9,53,31),k));camera.lookAt(cam(startL,v(0,0,-.4),k));}
 else if(t<10.0){let k=E(t,6.25,10),m=E(t,6.25,8.1);let mid=v(-11,28,24),ml=v(0,.3,0);let a=cam(v(-9,53,31),mid,m),l=cam(v(0,0,-.4),ml,m);let d=E(t,8.1,10);camera.position.copy(cam(a,endP,d));camera.lookAt(cam(l,endL,d));}
 else if(t<14.9){let k=E(t,10,14.7);let p=routeAt(k*.88),ahead=routeAt(Math.min(1,k*.88+.15));let back=routeAt(Math.max(0,k*.88-.065));let x=p[0],z=p[1];let dirX=ahead[0]-back[0],dirZ=ahead[1]-back[1],len=Math.max(.001,Math.hypot(dirX,dirZ));let pos=v(x-dirX/len*.95,2.15,z-dirZ/len*.95);let target=v(ahead[0],1.38,ahead[1]);let join=E(t,10,10.55);let fin=E(t,13.6,14.9);camera.position.copy(cam(cam(endP,pos,join),finalP,fin));camera.lookAt(cam(cam(endL,target,join),finalL,fin));}
 else {let k=E(t,14.9,20);camera.position.copy(cam(finalP,v(8.06,2.85,1.05),k));camera.lookAt(finalL);}
}
function brandLogo(c,x,y,s,color='#17343d'){c.save();c.translate(x,y);pin2(c,0,2,s*.78);txt(c,'mappetite',s*.65,-4,s,color,800);c.restore()}
function cardBg(c,x,y,w,h,r=26){c.save();c.shadowColor='rgba(18,52,61,.20)';c.shadowBlur=34;c.shadowOffsetY=12;rect(c,x,y,w,h,r,'#ffffff');c.restore()}
function overlays(t){ctx.save();if(t<6.6){let a=1-E(t,5.85,6.6);ctx.globalAlpha=a;let k=E(t,0,1);let x=116-30*(1-k);brandLogo(ctx,x,145,53);txt(ctx,'Good food.',x,415,76,'#17343d',800);txt(ctx,'Closer than',x,504,76,'#17343d',800);txt(ctx,'you think.',x,593,76,'#1671ff',800);rect(ctx,x,680,81,6,3,'#ff884b');txt(ctx,'SEARCH  ·  DISCOVER  ·  GO',x,730,23,'#547776',700);ctx.globalAlpha=1}
if(t>6.9&&t<13.9){let a=E(t,7,7.6)*(1-E(t,12.9,13.9));ctx.globalAlpha=a;rect(ctx,68,57,280,64,32,'rgba(255,255,255,.94)');pin2(ctx,103,92,27);txt(ctx,'On your way',130,89,29,'#17343d',700);ctx.globalAlpha=1;}
if(state.arrive>0){let a=cl(state.arrive);ctx.globalAlpha=a;rect(ctx,64,58,295,65,32,'#fff');dot(ctx,101,90,17,'#37ad81');line(ctx,[[92,90],[99,97],[110,83]],'#fff',4);txt(ctx,'You’ve arrived',130,90,28,'#1d6550',700);ctx.globalAlpha=1}
if(state.card1>0){let a=cl(state.card1),x=1175+85*(1-a),y=208;ctx.globalAlpha=a;cardBg(ctx,x,y,662,400,34);food(ctx,x+21,y+20,620,202,23);txt(ctx,"Joe’s Steakhouse",x+30,y+270,46,'#17343d',800);txt(ctx,'★ 4.7',x+31,y+327,35,'#dc8b29',800);txt(ctx,'$25–45  ·  Steakhouse',x+175,y+327,30,'#526e73',600);txt(ctx,'Open now  ·  Closes 10:00 PM',x+30,y+370,27,'#398565',600);ctx.globalAlpha=1}
if(state.card2>0){let a=cl(state.card2),x=1175+90*(1-a),y=633;ctx.globalAlpha=a;cardBg(ctx,x,y,662,101,28);dot(ctx,x+55,y+50,29,'#eaf2ff');line(ctx,[[x+43,y+54],[x+59,y+40],[x+59,y+51],[x+72,y+51]],'#1671ff',5);txt(ctx,'1.2 mi  ·  5 min',x+103,y+51,34,'#17343d',800);rect(ctx,x+482,y+21,157,59,29,'#1671ff');txt(ctx,'Arrived',x+560,y+50,26,'#ffffff',700,'center');ctx.globalAlpha=1}
if(state.brand>0){let a=cl(state.brand),y=893+30*(1-a);ctx.globalAlpha=a;let g=ctx.createLinearGradient(0,850,0,H);g.addColorStop(0,'rgba(227,238,235,0)');g.addColorStop(.33,'rgba(227,238,235,.96)');g.addColorStop(1,'#e3eeeb');ctx.fillStyle=g;ctx.fillRect(0,820,W,260);brandLogo(ctx,1070,y,69);txt(ctx,'Find your next bite.',1113,y+61,36,'#416e72',600);ctx.globalAlpha=1}ctx.restore()}
window.renderFrame=(t)=>{tl.seek(t,false);phone.visible=t<7.2;screenMat.opacity=cl(state.ui);gmat.opacity=.72*cl(state.ui);city.visible=t>=6.25;rise.scale.y=Math.max(.001,state.city);route3.visible=t>=6.75;marker.rotation.y=Math.atan2(camera.position.x-marker.position.x,camera.position.z-marker.position.z);marker.position.y=4.23+Math.sin(t*3.3)*.09;screen(t);cameraPose(t);const correction=E(t,14,15.25);const oldQ=camera.quaternion.clone();const drift=E(t,15.25,20);camera.position.lerp(v(mix(8.2,8.08,drift),3.0,mix(2.8,2.65,drift)),correction);camera.fov=mix(38,46,correction);camera.updateProjectionMatrix();if(correction>0){camera.lookAt(v(9.35,2.3,-7.9));camera.quaternion.slerpQuaternions(oldQ,camera.quaternion,correction)}marker.rotation.y=Math.atan2(camera.position.x-marker.position.x,camera.position.z-marker.position.z);R.render(scene,camera);ctx.drawImage(R.domElement,0,0);overlays(t);return out.toDataURL('image/jpeg',.94).split(',')[1]};window.renderFrame(0);window.ready=true;