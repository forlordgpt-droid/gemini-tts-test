"""Export only the rigged human from the prior native-1080p benchmark scene."""
import bpy, sys, json, math, re
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index("--")+1]).resolve();out.mkdir(parents=True,exist_ok=True)
sc=bpy.context.scene
rig=max((o for o in sc.objects if o.type=="ARMATURE"),key=lambda o:len(o.data.bones))
meshes=[o for o in sc.objects if o.type=="MESH" and not o.hide_render and any(m.type=="ARMATURE" for m in o.modifiers)]
assert meshes,"missing visible skinned mesh"
def norm(s):return re.sub(r"[^a-z0-9]","",s.lower())
def bone(s):return next(b for b in rig.pose.bones if norm(b.name).endswith(s))
def v3(v):return [float(v.x),float(v.z),float(-v.y)]
sc.frame_set(1);bpy.context.view_layer.update()
side=(rig.matrix_world@bone("rupperarm").head)-(rig.matrix_world@bone("lupperarm").head);side.z=0;side.normalize()
up=Vector((0,0,1));forward=up.cross(side).normalized()
table=sc.objects["Table top"].matrix_world.translation
obj=sc.objects["Glass tumbler"];pts=[obj.matrix_world@v.co for v in obj.data.vertices]
center=Vector(((min(p.x for p in pts)+max(p.x for p in pts))/2,(min(p.y for p in pts)+max(p.y for p in pts))/2,min(p.z for p in pts)))
cam=sc.camera
start=cam.matrix_world.translation.copy()
fov=math.degrees(cam.data.angle_y)
sc.frame_set(54);bpy.context.view_layer.update();end=cam.matrix_world.translation.copy()
sc.frame_set(1);bpy.context.view_layer.update()
head=bone("head")
cfg={"model":"human.glb","requireRig":True,"headBone":head.name,"durationFrames":54,"preset":"refraction_demo","camera":{"start":v3(start),"end":v3(end),"target":v3(forward*.31+up*1.27),"fov":fov},"side":v3(side),"forward":v3(forward),"glassBase":v3(center),"table":v3(table)}
# Downsample only textures >1024 for CPU raster performance; retain original .blend separately.
for im in bpy.data.images:
    try:
        w,h=im.size
        if max(w,h)>1024 and min(w,h)>0:
            factor=1024/max(w,h);im.scale(max(1,round(w*factor)),max(1,round(h*factor)))
    except Exception as e:print("texture scale warning",im.name,str(e))
bpy.ops.object.select_all(action="DESELECT")
selected=set(meshes+[rig])
for o in list(selected):
    while o.parent:
        o=o.parent;selected.add(o)
for o in selected:
    o.hide_set(False);o.select_set(True)
bpy.context.view_layer.objects.active=rig
args={"filepath":str(out/"human.glb"),"export_format":"GLB","use_selection":True,"export_animations":True,"export_frame_range":True,"export_force_sampling":True}
props=bpy.ops.export_scene.gltf.get_rna_type().properties
if "export_animation_mode" in props and "SCENE" in [e.identifier for e in props["export_animation_mode"].enum_items]:args["export_animation_mode"]="SCENE"
bpy.ops.export_scene.gltf(**args)
assert (out/"human.glb").stat().st_size>5000
(out/"scene.json").write_text(json.dumps(cfg,indent=2))
shots=[{"id":f"T{i+1:03d}","category":"3d","kind":"threejs","source":"scene.json","dependencies":["human.glb"],"start_frame":i*18,"scene_start":i*18+1,"frames":18} for i in range(3)]
(out/"manifest.json").write_text(json.dumps({"project_id":"human_glass_threejs_1080p_cpu_regression","format":{"width":1920,"height":1080,"fps":30},"shots":shots},indent=2))
print(json.dumps({"bones":len(rig.data.bones),"meshes":[o.name for o in meshes],"size":(out/"human.glb").stat().st_size,"scene":cfg}),flush=True)
