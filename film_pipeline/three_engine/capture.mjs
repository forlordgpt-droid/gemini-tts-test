// Trusted local scene renderer. No external URLs or secrets are served.
import fs from 'node:fs/promises';
import path from 'node:path';
import http from 'node:http';
import {fileURLToPath} from 'node:url';
import {performance} from 'node:perf_hooks';
import puppeteer from 'puppeteer-core';
const engine=path.dirname(fileURLToPath(import.meta.url));
const [configArg,outArg,wArg,hArg,fpsArg,startArg,endArg,threadsArg]=process.argv.slice(2);
const configPath=path.resolve(configArg), project=path.dirname(configPath), out=path.resolve(outArg);
const [w,h,fps,start,end,threads]=[wArg,hArg,fpsArg,startArg,endArg,threadsArg].map(Number);
if (![w,h,fps,start,end,threads].every(Number.isInteger)||Math.min(w,h,fps,start,threads)<1||end<start) throw new Error('invalid render range');
const config=JSON.parse(await fs.readFile(configPath,'utf8'));
const mime={'.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.glb':'model/gltf-binary','.gltf':'model/gltf+json','.bin':'application/octet-stream','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'};
const roots={'/engine/':engine,'/three/':path.join(engine,'node_modules/three'),'/gsap/':path.join(engine,'node_modules/gsap'),'/project/':project};
const html='<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;overflow:hidden;background:#14262e}canvas{display:block}</style><script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script><script src="/gsap/dist/gsap.min.js"></script></head><body><script type="module" src="/engine/scene.mjs"></script></body></html>';
const server=http.createServer(async (req,res)=>{
  try {
    const u=new URL(req.url,'http://localhost');
    if(u.pathname==='/'){res.setHeader('Content-Type','text/html');res.end(html);return;}
    if(u.pathname==='/config.json'){res.setHeader('Content-Type','application/json');res.end(JSON.stringify({...config,width:w,height:h,fps}));return;}
    const route=Object.entries(roots).find(([k])=>u.pathname.startsWith(k));
    if(!route){res.writeHead(404);res.end();return;}
    const [prefix,dir]=route,root=await fs.realpath(dir);
    const candidate=await fs.realpath(path.resolve(root,decodeURIComponent(u.pathname.slice(prefix.length))));
    if(!candidate.startsWith(root+path.sep)) throw new Error('outside allowed directory');
    res.setHeader('Content-Type',mime[path.extname(candidate)]||'application/octet-stream');
    res.end(await fs.readFile(candidate));
  } catch(e){res.writeHead(404);res.end('not found');}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const address='http://127.0.0.1:'+server.address().port;
let browser;
try {
  await fs.mkdir(out,{recursive:true});
  const chrome=process.env.CHROME_PATH||'/usr/bin/google-chrome';
  // Default to software WebGL on CI. On authorized GPU hosts set THREE_BACKEND=hardware.
  const backend=process.env.THREE_BACKEND||'swiftshader';
  const args=['--disable-dev-shm-usage','--no-first-run','--disable-background-networking','--disable-breakpad','--disable-sync'];
  if(backend==='swiftshader') args.push('--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader');
  if(process.env.THREE_NO_SANDBOX==='1') args.push('--no-sandbox','--disable-setuid-sandbox');
  browser=await puppeteer.launch({executablePath:chrome,headless:true,args,defaultViewport:{width:w,height:h,deviceScaleFactor:1}});
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('console',msg=>{if(msg.type()==='error') console.error(msg.text());});
  await page.setRequestInterception(true);
  page.on('request',r=>{const url=r.url();if(url.startsWith(address+'/')||url.startsWith('blob:')||url.startsWith('data:'))r.continue().catch(()=>{});else r.abort().catch(()=>{});});
  const t0=performance.now();
  await page.goto(address,{waitUntil:'networkidle0',timeout:90000});
  await page.waitForFunction(()=>window.sceneReady===true||window.sceneError,{timeout:90000});
  const init=await page.evaluate(()=>({error:window.sceneError,info:window.sceneInfo}));
  if(init.error||!init.info)throw new Error('scene setup: '+JSON.stringify(init));
  const initSec=(performance.now()-t0)/1000, t1=performance.now();
  const samples=[];
  for(let f=start;f<=end;f++){
    const result=await page.evaluate(async f=>{
      const state=window.drawFrame(f);
      const blob=await new Promise((resolve,reject)=>document.querySelector('canvas').toBlob(x=>x?resolve(x):reject(new Error('empty canvas')),'image/png'));
      const data=await new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(blob);});
      return {state,png:data.split(',')[1]};
    },f);
    if(errors.length)throw new Error(errors.join('\n'));
    const bytes=Buffer.from(result.png,'base64');
    if(bytes.length<1000)throw new Error('empty or suspicious render '+f);
    await fs.writeFile(path.join(out,String(f).padStart(6,'0')+'.png'),bytes);
    if(f===start||f===end)samples.push(result.state);
  }
  const sec=(performance.now()-t1)/1000;
  const report={engine:'Three.js + GSAP',backend,chrome:await browser.version(),resolution:[w,h],fps,start,end,frames:end-start+1,initialization_seconds:initSec,render_capture_seconds:sec,seconds_per_frame:sec/(end-start+1),scene:init.info,samples};
  await fs.writeFile(path.join(out,'render_report.json'),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
} finally {
  if(browser)await browser.close();
  await new Promise(resolve=>server.close(resolve));
}
