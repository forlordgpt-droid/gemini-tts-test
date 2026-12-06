"""Regression for rooted human geometry, full-size color output and deterministic partitioning."""
import argparse,sys,subprocess,hashlib,json,time
from pathlib import Path
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'src'))
from render import Film,textures,pil
from direction import SHOTS,shot
def main():
    opts=argparse.ArgumentParser();opts.add_argument('lane',type=int);a=opts.parse_args();(root/'output').mkdir(exist_ok=True);out=root/'output'
    ids=[5,13,34,41];assert [(SHOTS[i][1],SHOTS[i][4]) for i in ids]==[('callhand','call'),('helper','call'),('face','ward'),('helper','ward')]
    chosen=ids if a.lane<0 else [ids[a.lane]]
    textures();d=Film(1080,1920);print('OpenGL device',d.ctx.info['GL_RENDERER'],flush=True)
    assert 'llvmpipe' in d.ctx.info['GL_RENDERER'].lower()
    records={};start=time.time()
    for i in chosen:
        begin=round(SHOTS[i][0]*30);end=round(SHOTS[i+1][0]*30);tiny=[]
        cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1080x1920','-framerate','30','-i','-','-vf','vflip','-c:v','libx264','-threads','2','-preset','ultrafast','-crf','18','-pix_fmt','yuv420p',str(out/f'{i:02}.mp4')]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE);h=hashlib.sha256()
        for fr in range(begin,end):
            buf=d.frame(fr/30+.000001);proc.stdin.write(buf);h.update(buf);im=pil(buf,1080,1920).resize((12,20),Image.Resampling.BOX);tiny.append(np.array(im))
        proc.stdin.close();assert proc.wait()==0
        arr=np.array(tiny);assert arr.std()>18 and np.abs(arr[0].astype(float)-arr[-1]).mean()>1, 'Empty or frozen shot'
        np.savez_compressed(out/f'sample{i}.npz',rgb=arr);records[str(i)]=dict(frames=end-begin,sha=h.hexdigest())
    end=time.time();(out/'receipt.json').write_text(json.dumps(dict(start=start,end=end,shots=records,device=d.ctx.info['GL_RENDERER'])))
if __name__=='__main__':main()
