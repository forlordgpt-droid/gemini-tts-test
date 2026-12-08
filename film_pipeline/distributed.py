#!/usr/bin/env python3
"""Run one manifest shot per machine, then validate and collect the outputs.
Public GitHub CI uses only the committed synthetic software test fixture.
For actual private films run on authorized private/dedicated compute.
"""
import argparse, json, math, shutil, time
from pathlib import Path
import pipeline as p

def main():
    a=argparse.ArgumentParser()
    a.add_argument("command",choices=["plan","worker","collect"])
    a.add_argument("manifest",type=Path)
    a.add_argument("--shot")
    a.add_argument("--out",type=Path,default=Path("dist-output"))
    a.add_argument("--artifacts",type=Path)
    a.add_argument("--threads",type=int,default=1)
    a.add_argument("--allow-test",action="store_true")
    q=a.parse_args()
    manifest=q.manifest.resolve()
    m,root,total=p.load(manifest,q.allow_test)
    spec=m["format"]
    if q.command=="plan":
        print(json.dumps({"shot":[s["id"] for s in m["shots"]]}))
        return
    out=q.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if q.command=="worker":
        threads=p.posint(q.threads,"threads")
        resources=p.resources()
        if threads>max(1,math.floor(resources["effective_cpu"])):
            raise ValueError("threads exceed effective CPU quota")
        selected=[s for s in m["shots"] if s["id"]==q.shot]
        if len(selected)!=1: raise ValueError("unknown shot")
        s=selected[0]
        versions={k:p.run([k,"-version"]).splitlines()[0] for k in ("ffmpeg","ffprobe")}
        if s["kind"]=="blender": versions["blender"]=p.run(["blender","--version"]).splitlines()[0]
        if s['kind']=='threejs': versions.update(p.three_versions())
        r=p.worker(s,spec,root,out,threads,versions)
        print(json.dumps(r))
    else:
        if not q.artifacts: raise ValueError("--artifacts required")
        artifacts=q.artifacts.resolve()
        ids={s["id"] for s in m["shots"]}
        seen={f.name.removeprefix("shot-") for f in artifacts.iterdir() if f.is_dir() and f.name.startswith("shot-")}
        if seen!=ids: raise ValueError(f"missing/unexpected artifacts: {seen ^ ids}")
        started=time.monotonic()
        results=[]
        (out/"shots").mkdir(exist_ok=True)
        for s in m["shots"]:
            sid=s["id"]
            folder=artifacts/f"shot-{sid}"
            receipt=folder/f"{sid}.json"
            clip=folder/f"{sid}.mp4"
            if not receipt.is_file() or not clip.is_file(): raise ValueError("incomplete artifact "+sid)
            r=json.loads(receipt.read_text())
            if r["id"]!=sid or r["category"]!=s["category"]: raise ValueError("wrong receipt identity "+sid)
            checked=p.check_video(clip,spec,s["frames"])
            if checked["sha256"]!=r["sha256"]: raise ValueError("checksum mismatch "+sid)
            for f in (receipt,clip): shutil.copy2(f,out/"shots"/f.name)
            results.append(r)
        val=p.collect(m,root,out,total,results,q.allow_test)
        report={"mode":"synthetic_software_test" if q.allow_test else "production",
                "project":m.get("project_id"),"worker_artifacts":len(results),
                "format":spec,"total_frames":total,"shots":results,"final":val,
                "collector_seconds":round(time.monotonic()-started,3)}
        p.atomic_json(out/"report.json",report)
        print(json.dumps(report,indent=2))

if __name__=="__main__": main()
