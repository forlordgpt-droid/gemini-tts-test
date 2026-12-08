import json,sys,shutil
from pathlib import Path
root=Path("three_fixture")
base=json.loads((root/"scene.json").read_text())
base.pop("preset",None)
shutil.copyfile("film_pipeline_refraction_tests/refraction_scene.mjs",root/"refraction_scene.mjs")
for n in range(6):
    cfg=dict(base,sceneModule="refraction_scene.mjs",testScene=n,durationFrames=144)
    (root/f"scene_{n}.json").write_text(json.dumps(cfg,indent=2))
    shot={"id":f"R{n}","kind":"threejs","category":"3d","source":f"scene_{n}.json","dependencies":["human.glb","refraction_scene.mjs"],"scene_start":1,"start_frame":0,"frames":144}
    (root/f"manifest_{n}.json").write_text(json.dumps({"project_id":f"fixed_scene_regression_{n}","format":{"width":1280,"height":720,"fps":24},"shots":[shot]}))
