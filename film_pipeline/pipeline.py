#!/usr/bin/env python3
"""Deterministic, resumable shot rendering and collection. Python 3.10+, FFmpeg/ffprobe; Blender optional."""
import argparse, concurrent.futures as cf, hashlib, json, math, os, re, shutil, subprocess as sp, sys, time
from pathlib import Path
from fractions import Fraction

ROOT=Path(__file__).resolve().parent
THREE_ROOT=ROOT/'three_engine'

def three_versions():
    chrome=os.environ.get('CHROME_PATH','/usr/bin/google-chrome')
    lock=THREE_ROOT/'package-lock.json'
    return {'node':run(['node','--version']).strip(),'chrome':run([chrome,'--version']).strip(),'three_backend':os.environ.get('THREE_BACKEND','swiftshader'),'three_lock':digest(lock) if lock.is_file() else 'not present'}

def run(args):
    result=sp.run([str(x) for x in args],text=True,capture_output=True)
    if result.returncode: raise RuntimeError(f'{args[0]} exit {result.returncode}: {result.stderr[-3000:]}')
    return result.stdout

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1048576),b''): h.update(block)
    return h.hexdigest()

def atomic_json(path,obj):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,indent=2)+'\n'); tmp.replace(path)

def posint(v,name):
    if type(v) is not int or v<1: raise ValueError(name+' must be positive integer')
    return v

def rel(root,name):
    p=(root/name).resolve()
    if not p.is_relative_to(root) or not p.is_file(): raise ValueError(f'invalid or missing project input: {name}')
    return p

def load(path,allow_test=False):
    root=path.parent.resolve(); m=json.loads(path.read_text()); spec=m['format']; w,h,fps=[posint(spec[k],k) for k in ('width','height','fps')]
    if w%2 or h%2 or fps>60: raise ValueError('use even dimensions and integer FPS <=60')
    seen=set(); end=0
    for shot in m['shots']:
        sid=shot['id']; kind=shot['kind']; cat=shot['category']; start=shot['start_frame']; n=posint(shot['frames'],sid+' frames')
        if not re.fullmatch(r'[A-Za-z0-9_-]+',sid) or sid in seen: raise ValueError('invalid/duplicate shot ID '+sid)
        if type(start) is not int or start!=end: raise ValueError('gap, overlap or unordered shot '+sid)
        if cat not in ('3d','image','motion_graphics'): raise ValueError('invalid category')
        if kind not in ('threejs','blender','image','video','test'): raise ValueError('invalid source kind')
        if kind=='test' and not allow_test: raise ValueError('test pattern requires --allow-test; not for production')
        if kind in ('blender','threejs') and cat!='3d': raise ValueError('3D engine shot must be 3d category')
        if cat=='3d' and kind not in ('threejs','blender','video','test'): raise ValueError('still image cannot be claimed as actual 3D')
        if kind=='image' and cat!='image': raise ValueError('image kind must be image category')
        if kind!='test': rel(root,shot['source'])
        for name in shot.get('dependencies',[]): rel(root,name)
        if kind=='blender' and not shutil.which('blender'): raise RuntimeError('Blender not installed; use Work/self-hosted runner with approved Blender version')
        if kind in ('threejs','blender'): posint(shot.get('scene_start',1),'scene_start')
        if kind=='threejs':
            cfg=rel(root,shot['source']); settings=json.loads(cfg.read_text()); declared={rel(root,x) for x in shot.get('dependencies',[])}
            for key in ('model','sceneModule'):
                if settings.get(key):
                    asset=rel(cfg.parent,settings[key]);
                    if asset not in declared: raise ValueError('undeclared Three.js input '+str(asset))
            if not settings.get('model'): raise ValueError('missing GLB model')
        if kind=='video' and float(shot.get('trim_seconds',0))<0: raise ValueError('negative trim')
        seen.add(sid); end+=n
    if not seen: raise ValueError('no shots')
    if m.get('audio'): rel(root,m['audio'])
    elif not allow_test: raise ValueError('production manifest must include full approved audio master')
    return m,root,end

def probe(p):
    return json.loads(run(['ffprobe','-v','error','-count_frames','-show_streams','-show_format','-of','json',p]))

def check_video(p,spec,n,audio=False):
    data=probe(p); vs=[s for s in data['streams'] if s['codec_type']=='video']; au=[s for s in data['streams'] if s['codec_type']=='audio']
    if len(vs)!=1: raise ValueError(f'{p}: expected one video stream')
    v=vs[0]; actual=int(v.get('nb_read_frames','0'))
    if (v['width'],v['height'],Fraction(v['avg_frame_rate']),actual,v['codec_name'],v['pix_fmt'])!=(spec['width'],spec['height'],Fraction(spec['fps']),n,'h264','yuv420p'):
        raise ValueError(f'{p}: unexpected stream format/frame count: {v["width"]}x{v["height"]}, {v["avg_frame_rate"]}, {actual}')
    if audio:
        if len(au)!=1 or au[0]['codec_name']!='aac': raise ValueError(f'{p}: missing AAC audio')
        duration=float(au[0].get('duration',data['format']['duration'])); expected=n/spec['fps']
        if abs(duration-expected)>max(.1,2/spec['fps']): raise ValueError(f'{p}: audio duration {duration} vs {expected}')
    elif au: raise ValueError(f'{p}: intermediate must be video only')
    return {'frames':actual,'width':v['width'],'height':v['height'],'fps':v['avg_frame_rate'],'audio':bool(au),'sha256':digest(p)}

def encode_args(threads):
    return ['-an','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-threads',str(threads),'-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709']

def worker(shot,spec,root,out,threads,tool_versions):
    start=time.monotonic(); sid=shot['id']; n=shot['frames']; w,h,fps=(spec[k] for k in ('width','height','fps'))
    dest=out/'shots'/f'{sid}.mp4'; receipt=dest.with_suffix('.json'); tmp=dest.with_suffix('.tmp.mp4'); kind=shot['kind']
    paths=([shot['source']] if kind!='test' else [])+shot.get('dependencies',[])
    fingerprint=hashlib.sha256(json.dumps({'shot':shot,'format':spec,'inputs':{s:digest(rel(root,s)) for s in paths},'tools':tool_versions,'pipeline':digest(Path(__file__)),'blender_adapter':digest(ROOT/'blender_render.py'),'three_adapter':{x:digest(THREE_ROOT/x) for x in ('capture.mjs','scene.mjs','package.json')} if kind=='threejs' else None},sort_keys=True).encode()).hexdigest()
    if dest.exists() and receipt.exists():
        try:
            old=json.loads(receipt.read_text()); checked=check_video(dest,spec,n)
            if old['fingerprint']==fingerprint and old['sha256']==checked['sha256']: return dict(old,cached=True,elapsed_seconds=round(time.monotonic()-start,3))
        except (ValueError,RuntimeError,KeyError,OSError): pass
    dest.parent.mkdir(parents=True,exist_ok=True); tmp.unlink(missing_ok=True)
    common=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-y','-filter_threads',str(threads),'-filter_complex_threads',str(threads)]
    normalize=f'fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p'
    frames_dir=out/'frames'/sid
    if kind=='threejs':
        shutil.rmtree(frames_dir,ignore_errors=True); frames_dir.mkdir(parents=True)
        s=shot.get('scene_start',1)
        run(['node',THREE_ROOT/'capture.mjs',rel(root,shot['source']),frames_dir,w,h,fps,s,s+n-1,threads])
        expected=[frames_dir/f'{i:06d}.png' for i in range(s,s+n)]
        if any(not p.is_file() for p in expected) or len(list(frames_dir.glob('*.png')))!=n: raise ValueError('missing/extra Three.js frames '+sid)
        inputs=['-framerate',str(fps),'-start_number',str(s),'-i',str(frames_dir/'%06d.png')]; vf=normalize
    elif kind=='blender':
        # A real .blend, camera and baked simulations are supplied by the production director.
        shutil.rmtree(frames_dir,ignore_errors=True); frames_dir.mkdir(parents=True)
        s=shot.get('scene_start',1)
        run(['blender','-b',rel(root,shot['source']),'-t',threads,'-P',ROOT/'blender_render.py','--',frames_dir,w,h,fps,s,s+n-1])
        expected=[frames_dir/f'{i:06d}.png' for i in range(s,s+n)]
        if any(not p.is_file() for p in expected) or len(list(frames_dir.glob('*.png')))!=n: raise ValueError('missing/extra Blender frames '+sid)
        inputs=['-framerate',str(fps),'-start_number',str(s),'-i',str(frames_dir/'%06d.png')]; vf=normalize
    elif kind=='image':
        # Source is one approved scene image. Slow push-in, no warp or content generation.
        zoom=shot.get('zoom',1.06)
        if not isinstance(zoom,(float,int)) or not 1<=zoom<=1.2: raise ValueError('zoom must be 1..1.2')
        inputs=['-i',rel(root,shot['source'])]; vf=f'scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z=\'1+({zoom}-1)*on/{max(n-1,1)}\':x=\'iw/2-iw/zoom/2\':y=\'ih/2-ih/zoom/2\':d={n}:s={w}x{h}:fps={fps},setsar=1,format=yuv420p'
    elif kind=='video':
        inputs=['-threads',str(threads),'-ss',str(shot.get('trim_seconds',0)),'-i',rel(root,shot['source'])]; vf=normalize
    else:
        # Synthetic fixtures only: moving bars, gradient, test grid. Not a movie or actual 3D.
        pattern={'3d':'testsrc2','image':'smptebars','motion_graphics':'testsrc'}[shot['category']]
        inputs=['-f','lavfi','-i',f'{pattern}=size={w}x{h}:rate={fps}']; vf=normalize
    try:
        run(common+inputs+['-vf',vf,'-frames:v',str(n)]+encode_args(threads)+[tmp]); result=check_video(tmp,spec,n); tmp.replace(dest)
        result.update(id=sid,fingerprint=fingerprint,category=shot['category'],elapsed_seconds=round(time.monotonic()-start,3),cached=False,output=str(dest.relative_to(out)))
        if kind=='threejs': result['renderer']=json.loads((frames_dir/'render_report.json').read_text())
        atomic_json(receipt,result); return result
    finally: tmp.unlink(missing_ok=True)

def collect(m,root,out,total,results,allow_test):
    spec=m['format']; shots=m['shots']; fps=spec['fps']; ordered={r['id']:r for r in results}
    if len(ordered)!=len(shots) or set(ordered)!={s['id'] for s in shots}: raise ValueError('missing/duplicate shot results')
    paths=[]
    for s in shots:
        p=out/'shots'/f'{s["id"]}.mp4'; v=check_video(p,spec,s['frames'])
        if v['sha256']!=ordered[s['id']]['sha256']: raise ValueError('checksum mismatch '+s['id'])
        paths.append(p)
    concat=out/'concat.txt'; concat.write_text(''.join(f"file 'shots/{p.name}'\n" for p in paths)); duration=total/fps
    final=out/'final.mp4'; temp=out/'final.tmp.mp4'; final.unlink(missing_ok=True)
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-y','-f','concat','-safe','1','-i',concat]
    if m.get('audio'):
        audio=rel(root,m['audio']); a=probe(audio); streams=[s for s in a['streams'] if s['codec_type']=='audio']
        if not streams: raise ValueError('no audio master stream')
        ad=float(streams[0].get('duration',a['format']['duration']))
        if abs(ad-duration)>max(.1,2/fps): raise ValueError(f'audio master length {ad}s does not match timeline {duration}s')
        cmd+=['-i',audio]
    elif allow_test: cmd+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
    cmd+=['-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-t',f'{duration:.9f}','-movflags','+faststart',temp]
    try:
        run(cmd); val=check_video(temp,spec,total,audio=True); temp.replace(final); return val
    finally: temp.unlink(missing_ok=True)

def execute(path,out,workers,threads,allow_test=False):
    m,root,total=load(path,allow_test); out=out.resolve(); out.mkdir(parents=True,exist_ok=True); (out/'final.mp4').unlink(missing_ok=True); started=time.monotonic()
    versions={k:run([k,'-version' if k!='blender' else '--version']).splitlines()[0] for k in ('ffmpeg','ffprobe')};
    if any(s['kind']=='blender' for s in m['shots']): versions['blender']=run(['blender','--version']).splitlines()[0]
    if any(s['kind']=='threejs' for s in m['shots']): versions.update(three_versions())
    results=[]; errors=[]
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        tasks={pool.submit(worker,s,m['format'],root,out,threads,versions):s['id'] for s in m['shots']}
        for f in cf.as_completed(tasks):
            try: results.append(f.result()); print('validated',tasks[f],flush=True)
            except Exception as e: errors.append({'id':tasks[f],'error':str(e)}); print('failed',tasks[f],e,file=sys.stderr)
    report={'project':m.get('project_id','unnamed'),'mode':'synthetic_test' if allow_test else 'production','workers':workers,'threads_per_worker':threads,'tools':versions,'shots':sorted(results,key=lambda r:r['id']),'errors':errors,'total_frames':total,'format':m['format'],'screen_time_mix':{cat:round(100*sum(s['frames'] for s in m['shots'] if s['category']==cat)/total,2) for cat in ('3d','image','motion_graphics')}}
    if not errors:
        try: report['final']=collect(m,root,out,total,results,allow_test)
        except Exception as e: errors.append({'id':'collector','error':str(e)})
    report['elapsed_seconds']=round(time.monotonic()-started,3); atomic_json(out/'report.json',report)
    if errors: raise RuntimeError(f'{len(errors)} task(s) failed: see {out / "report.json"}')
    return report

def resources():
    cpus=len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else os.cpu_count() or 1
    try:
        quota,period=Path('/sys/fs/cgroup/cpu.max').read_text().split(); cpus=min(cpus,float(quota)/float(period)) if quota!='max' else cpus
    except (OSError,ValueError): pass
    mem=None
    try:
        a=Path('/sys/fs/cgroup/memory.max').read_text().strip(); mem=int(a) if a!='max' else None
    except (OSError,ValueError): pass
    return {'effective_cpu':cpus,'cgroup_memory_limit_bytes':mem}

def main():
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest='cmd',required=True)
    for command in ['run','benchmark']:
        p=sub.add_parser(command); p.add_argument('manifest',type=Path); p.add_argument('--out',type=Path,required=True); p.add_argument('--threads',type=int,default=1); p.add_argument('--allow-test',action='store_true'); p.add_argument('--workers',type=int,default=1 if command=='run' else 2,help='worker count or max count for benchmark')
    a=ap.parse_args(); threads=posint(a.threads,'threads'); workers=posint(a.workers,'workers'); info=resources(); print(info)
    if workers*threads>max(1,math.floor(info['effective_cpu'])): raise SystemExit('worker × thread allocation exceeds detected CPU quota')
    if a.cmd=='run': execute(a.manifest.resolve(),a.out,workers,threads,a.allow_test)
    else:
        # Dedicated new directories avoid cached timing contamination. Existing benchmark is not overwritten.
        a.out.mkdir(parents=True,exist_ok=True); trials=[]
        for w in sorted({1,workers}):
            d=a.out/f'w{w}'
            if d.exists(): raise SystemExit('benchmark output already exists; choose a new directory')
            r=execute(a.manifest.resolve(),d,w,threads,a.allow_test); trials.append({'workers':w,'seconds':r['elapsed_seconds'],'final_sha256':r['final']['sha256']})
        result={'resources':info,'trials':trials,'fastest_workers':min(trials,key=lambda t:t['seconds'])['workers'],'scope':'this exact workload; not a Blender or full-film performance estimate'}; atomic_json(a.out/'benchmark.json',result); print(json.dumps(result,indent=2))
if __name__=='__main__': main()
