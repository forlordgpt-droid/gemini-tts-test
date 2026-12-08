import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const gsap=window.gsap;
const V=a=>new THREE.Vector3(...a);
const mat=(color,roughness=.5,metalness=0)=>new THREE.MeshStandardMaterial({color,roughness,metalness});
const norm=s=>s.toLowerCase().replace(/[^a-z0-9]/g,'');
async function boot(){
  const config=await fetch('/config.json').then(r=>r.json());
  const scene=new THREE.Scene();scene.background=new THREE.Color(config.background||0x162d39);
  const camera=new THREE.PerspectiveCamera(config.camera.fov||36,config.width/config.height,.05,100);
  const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,preserveDrawingBuffer:true,powerPreference:'low-power'});
  renderer.setPixelRatio(1);renderer.setSize(config.width,config.height,false);
  renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;
  document.body.appendChild(renderer.domElement);
  const modelUrl='/project/'+config.model.split('/').map(encodeURIComponent).join('/');
  const gltf=await new GLTFLoader().loadAsync(modelUrl);
  scene.add(gltf.scene);
  const skinned=[],bones=[];let vertices=0;
  gltf.scene.traverse(o=>{if(o.isSkinnedMesh){skinned.push(o);vertices+=o.geometry.attributes.position.count;o.frustumCulled=false;}if(o.isBone)bones.push(o);});
  if(config.requireRig&&(!skinned.length||!bones.length))throw new Error('missing skinned human rig');
  const head=bones.find(o=>norm(o.name)===norm(config.headBone||'Bip01 Head'))||bones.find(o=>norm(o.name).endsWith('head'));
  if(config.requireRig&&!head)throw new Error('missing head bone');
  const headBase=head?.quaternion.clone();
  const mixer=new THREE.AnimationMixer(gltf.scene);
  const actions=gltf.animations.map(clip=>{const a=mixer.clipAction(clip);a.setLoop(THREE.LoopOnce,1);a.clampWhenFinished=true;a.play();return a;});
  const duration=Math.max(.001,(config.durationFrames-1)/config.fps);
  const start=V(config.camera.start),end=V(config.camera.end),target=V(config.camera.target);
  const state={x:start.x,y:start.y,z:start.z};
  const timeline=gsap.timeline({paused:true});
  timeline.to(state,{x:end.x,y:end.y,z:end.z,duration,ease:'power1.inOut'});
  gsap.ticker.sleep();
  // Lights and procedural props are replaceable, not a global fixed visual style.
  const hemi=new THREE.HemisphereLight(0xe6f5ff,0x50403b,2.3);scene.add(hemi);
  function directional(color,intensity,pos){const l=new THREE.DirectionalLight(color,intensity);l.position.copy(pos);scene.add(l);return l;}
  const side=V(config.side||[1,0,0]).normalize(),forward=V(config.forward||[0,0,1]).normalize(),up=new THREE.Vector3(0,1,0);
  directional(0xffdfb7,2.5,forward.clone().multiplyScalar(3).addScaledVector(side,-2).addScaledVector(up,3));
  directional(0xb9dcff,1.8,forward.clone().multiplyScalar(2).addScaledVector(side,2).addScaledVector(up,2));
  directional(0x9ad6ff,2.2,forward.clone().multiplyScalar(-2).addScaledVector(up,3));
  const orient=new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(side,up,side.clone().cross(up)));
  function box(name,p,dims,m){const o=new THREE.Mesh(new THREE.BoxGeometry(...dims),m);o.name=name;o.position.copy(p);o.quaternion.copy(orient);scene.add(o);return o;}
  function rod(name,a,b,r1,r2,m,segments=24){const v=b.clone().sub(a);const o=new THREE.Mesh(new THREE.CylinderGeometry(r2,r1,v.length(),segments),m);o.name=name;o.position.copy(a).add(b).multiplyScalar(.5);o.quaternion.setFromUnitVectors(up,v.normalize());scene.add(o);return o;}
  let custom=null;
  if(config.preset==='refraction_demo'){
    const c=V(config.glassBase);
    const table=V(config.table);
    const wood=mat(0x81502f,.48),wall=mat(0x244451,.8);
    box('Table',table,[1.75,.08,.8],wood);
    box('Wall',forward.clone().multiplyScalar(-1.8).addScaledVector(up,1.5),[7,3.5,.12],wall);
    box('Floor',new THREE.Vector3(0,-.075,0),[9,.15,9],mat(0x293d46,.9));
    for(const s of [-1,1])box('Leg',table.clone().addScaledVector(side,.72*s).addScaledVector(up,-.49),[.075,.9,.7],mat(0x3b2920,.55));
    // Thin visible alpha shell, rather than expensive/noisy nested path-traced refraction.
    const outline=new THREE.MeshPhongMaterial({color:0xb5e7ff,transparent:true,opacity:.16,shininess:120,specular:0xffffff,side:THREE.DoubleSide,depthWrite:false});
    const shell=new THREE.Mesh(new THREE.LatheGeometry([new THREE.Vector2(.102,0),new THREE.Vector2(.102,.015),new THREE.Vector2(.107,.29),new THREE.Vector2(.101,.29),new THREE.Vector2(.096,.022),new THREE.Vector2(.096,.017),new THREE.Vector2(.102,0)],64),outline);
    shell.position.copy(c);shell.renderOrder=4;scene.add(shell);
    const rimMaterial=new THREE.MeshPhongMaterial({color:0xcceeff,transparent:true,opacity:.7,shininess:100,depthWrite:false});
    for(const [r,h] of [[.104,.29],[.097,.182],[.100,.015]]){
      const ring=new THREE.Mesh(new THREE.TorusGeometry(r,.0022,8,64),rimMaterial);ring.position.copy(c).addScaledVector(up,h);ring.rotation.x=Math.PI/2;ring.renderOrder=5;scene.add(ring);
    }
    const waterMat=new THREE.MeshPhongMaterial({color:0x9dd1e4,transparent:true,opacity:.20,shininess:100,depthWrite:false});
    const water=rod('Water volume',c.clone().addScaledVector(up,.023),c.clone().addScaledVector(up,.182),.095,.095,waterMat,64);water.renderOrder=3;
    const a=c.clone().addScaledVector(side,-.06).addScaledVector(up,.035),b=c.clone().addScaledVector(side,.13).addScaledVector(up,.39);
    const d=b.clone().sub(a).normalize();
    rod('Pencil',a,b,.010,.010,mat(0xffbb29,.4),6);
    rod('Eraser',b,b.clone().addScaledVector(d,.032),.010,.010,mat(0xde7783,.65),16);
    rod('Wood tip',a.clone().addScaledVector(d,-.024),a,.0015,.010,mat(0xc29b6f,.8),12);
    // Soft, stable contact shadow: no shadow-map render pass on CPU.
    const texCanvas=document.createElement('canvas');texCanvas.width=128;texCanvas.height=128;
    const ctx=texCanvas.getContext('2d'),grad=ctx.createRadialGradient(64,64,1,64,64,63);grad.addColorStop(0,'rgba(0,0,0,.43)');grad.addColorStop(1,'rgba(0,0,0,0)');ctx.fillStyle=grad;ctx.fillRect(0,0,128,128);
    const shadow=new THREE.Mesh(new THREE.PlaneGeometry(.5,.5),new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(texCanvas),transparent:true,depthWrite:false}));
    shadow.position.copy(c).addScaledVector(up,.001);shadow.rotation.x=-Math.PI/2;scene.add(shadow);
  }
  if(config.sceneModule){
    const module=await import('/project/'+config.sceneModule.split('/').map(encodeURIComponent).join('/'));
    custom=await module.buildScene({THREE,gsap,scene,camera,config,model:gltf.scene,renderer});
  }
  const gl=renderer.getContext(),ext=gl.getExtension('WEBGL_debug_renderer_info');
  const info={renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER),vendor:ext?gl.getParameter(ext.UNMASKED_VENDOR_WEBGL):gl.getParameter(gl.VENDOR),three:THREE.REVISION,gsap:gsap.version,skinnedMeshes:skinned.length,bones:bones.length,vertices,clips:gltf.animations.map(c=>({name:c.name,duration:c.duration,tracks:c.tracks.length})),head:head?.name||null,glass:config.preset==='refraction_demo'?'stylized alpha shell; no physical refraction':null};
  window.drawFrame=f=>{
    const t=Math.max(0,Math.min(duration,(f-1)/config.fps));
    timeline.totalTime(t,false);
    camera.position.set(state.x,state.y,state.z);camera.lookAt(target);
    if(actions.length){mixer.setTime(t);}
    else if(head){const phase=t/duration;const angle=(phase<.5?phase*2:1-(phase-.5)*1.3)*Math.PI/20;head.quaternion.copy(headBase).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),angle));}
    if(custom?.drawFrame)custom.drawFrame(f,t);
    scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);renderer.render(scene,camera);gl.finish();
    return {frame:f,time:t,camera:camera.position.toArray(),head:head?.getWorldQuaternion(new THREE.Quaternion()).toArray()||null,calls:renderer.info.render.calls,triangles:renderer.info.render.triangles};
  };
  window.sceneInfo=info;window.drawFrame(1);window.sceneReady=true;
}
boot().catch(e=>{console.error(e);window.sceneError=String(e.stack||e);});
