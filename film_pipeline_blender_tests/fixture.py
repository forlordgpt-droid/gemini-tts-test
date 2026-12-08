"""Original low-poly articulated robot: small Blender CPU regression fixture, not a production movie."""
import bpy, json, math, sys
from pathlib import Path
from mathutils import Vector

out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine="CYCLES"
sc.cycles.device="CPU"
sc.cycles.samples=8
# Ubuntu's packaged Blender may omit OpenImageDenoiser. Keep this regression portable.
sc.cycles.use_denoising=False
sc.cycles.max_bounces=4
sc.cycles.transmission_bounces=3
sc.render.resolution_x=640; sc.render.resolution_y=360
sc.render.resolution_percentage=100
sc.render.fps=12; sc.render.fps_base=1
sc.frame_start=1; sc.frame_end=12
sc.world=bpy.data.worlds.new("Studio")
sc.world.use_nodes=True
sc.world.node_tree.nodes["Background"].inputs[0].default_value=(.12,.16,.22,1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value=.35

def mat(name,color,metal=0,rough=.4):
    m=bpy.data.materials.new(name); m.use_nodes=True
    n=m.node_tree.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value=(*color,1)
    n.inputs["Metallic"].default_value=metal
    n.inputs["Roughness"].default_value=rough
    return m
blue=mat("Deep blue enamel",(.045,.22,.44),.45,.3)
gold=mat("Gold",(.85,.47,.08),.55,.3)
dark=mat("Graphite",(.045,.06,.075),.3,.45)
white=mat("Ivory",(.8,.82,.8),.08,.36)
floor=mat("Slate stage",(.18,.22,.28),.0,.6)
glass=bpy.data.materials.new("Glass"); glass.use_nodes=True
nt=glass.node_tree; nt.nodes.clear()
g=nt.nodes.new("ShaderNodeBsdfGlass"); g.inputs["Color"].default_value=(.9,.97,1,1); g.inputs["Roughness"].default_value=.06; g.inputs["IOR"].default_value=1.45
o=nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(g.outputs["BSDF"],o.inputs["Surface"])

arm=bpy.data.armatures.new("FixtureSkeleton")
rig=bpy.data.objects.new("FixtureRig",arm); sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig; rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
def bone(name,head,tail,parent=None):
    b=arm.edit_bones.new(name); b.head=head; b.tail=tail
    if parent: b.parent=arm.edit_bones[parent]
    return b
bone("root",(0,0,.3),(0,0,1.1))
bone("head",(0,0,1.58),(0,0,1.99),"root")
bone("upper",(.37,0,1.42),(.88,0,1.42),"root")
bone("fore",(.88,0,1.42),(1.37,0,1.42),"upper")
bpy.ops.object.mode_set(mode="OBJECT")
rig.select_set(False)
rigged=[]
def surface(o,name,material,b=None):
    o.name=name; o.data.materials.append(material)
    if b:
        bpy.context.view_layer.objects.active=o
        bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
        vg=o.vertex_groups.new(name=b); vg.add(list(range(len(o.data.vertices))),1.0,"REPLACE")
        mod=o.modifiers.new("Skeleton deformation","ARMATURE"); mod.object=rig
        rigged.append(o)
    return o

def cube(name,loc,scale,material,b=None,bevel=.05):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object; o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        mod=o.modifiers.new("Rounded edges","BEVEL"); mod.width=bevel; mod.segments=3
        mod=o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return surface(o,name,material,b)
def sphere(name,loc,r,material,b=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=r,location=loc)
    o=bpy.context.object
    for p in o.data.polygons: p.use_smooth=True
    return surface(o,name,material,b)
def rod(name,a,b,r,material,bone_name=None):
    a,b=Vector(a),Vector(b); v=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=v.length,location=(a+b)/2)
    o=bpy.context.object; o.rotation_euler=v.to_track_quat("Z","Y").to_euler()
    return surface(o,name,material,bone_name)

cube("Torso",(0,0,1.18),(.7,.45,.65),blue,"root")
cube("Chest badge",(0,-.24,1.22),(.32,.05,.19),gold,"root",.025)
cube("Head",(0,0,1.84),(.56,.45,.46),white,"head",.085)
cube("Visor",(0,-.23,1.87),(.43,.045,.16),dark,"head",.035)
for x in (-.105,.105): sphere("Eye",(x,-.262,1.87),.047,gold,"head")
for x in (-.21,.21):
    rod("Leg",(x,0,.75),(x,0,.28),.13,blue,"root")
    cube("Foot",(x,-.085,.15),(.3,.42,.25),dark,"root")
sphere("Shoulder",(.37,0,1.42),.14,gold,"upper")
rod("Upper arm",(.37,0,1.42),(.88,0,1.42),.095,blue,"upper")
sphere("Elbow",(.88,0,1.42),.115,gold,"fore")
rod("Forearm",(.88,0,1.42),(1.37,0,1.42),.085,white,"fore")
sphere("Hand",(1.37,0,1.42),.12,dark,"fore")
rod("Other arm",(-.35,0,1.41),(-.45,0,.87),.1,blue,"root")
sphere("Other hand",(-.45,0,.87),.12,dark,"root")
cube("Stage",(0,0,-.12),(18,18,.2),floor,bevel=0)
cube("Prop table",(1.68,.1,.48),(.65,.58,.09),dark)
cube("Table leg",(1.68,.1,.24),(.12,.12,.48),dark)
sphere("Transparent prop",(1.68,.1,.76),.22,glass)
for name,loc,power,size in [
    ("Key",(2,-4,5),650,3),("Fill",(-3,-2,3),350,3),("Rim",(1,3,4),700,2)]:
    data=bpy.data.lights.new(name,"AREA"); data.energy=power; data.shape="DISK"; data.size=size
    obj=bpy.data.objects.new(name,data); sc.collection.objects.link(obj); obj.location=loc
    obj.rotation_euler=(Vector((0,0,1))-obj.location).to_track_quat("-Z","Y").to_euler()

for name,keys in {"upper":[(1,0),(12,-.50)],"fore":[(1,-.12),(12,-.85)],"head":[(1,0),(12,.28)]}.items():
    p=rig.pose.bones[name]; p.rotation_mode="XYZ"
    for f,a in keys:
        p.rotation_euler=(a,0,0) if name!="head" else (0,0,a)
        p.keyframe_insert(data_path="rotation_euler",frame=f)

camdata=bpy.data.cameras.new("Camera"); camdata.lens=48
cam=bpy.data.objects.new("Camera",camdata); sc.collection.objects.link(cam); sc.camera=cam
for f,loc in [(1,(3.8,-6.5,3.0)),(12,(3.1,-6.0,2.8))]:
    cam.location=loc; cam.rotation_euler=(Vector((.45,0,1.05))-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.keyframe_insert(data_path="location",frame=f); cam.keyframe_insert(data_path="rotation_euler",frame=f)

def sample(f):
    sc.frame_set(f); bpy.context.view_layer.update()
    return {"frame":f,"wrist":list(rig.matrix_world@rig.pose.bones["fore"].tail),"camera":list(cam.location)}
a,z=sample(1),sample(12)
assert (Vector(a["wrist"])-Vector(z["wrist"])).length>.05
assert (Vector(a["camera"])-Vector(z["camera"])).length>.05
assert len(arm.bones)==4
assert all(o.vertex_groups and any(m.type=="ARMATURE" for m in o.modifiers) for o in rigged)
# Verify evaluated forearm geometry really changes, not merely the bone transforms.
fore=bpy.data.objects["Forearm"]
def point(f):
    sc.frame_set(f); bpy.context.view_layer.update()
    obj=fore.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return obj.matrix_world@obj.data.vertices[0].co
motion=(point(1)-point(12)).length
assert motion>.05, motion
report={"blender":bpy.app.version_string,"engine":sc.render.engine,"device":sc.cycles.device,"bones":len(arm.bones),"weighted_meshes":len(rigged),"forearm_vertex_motion":motion,"start":a,"end":z}
(out/"rig_report.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"rig.blend"))
(out/"manifest.json").write_text(json.dumps({"project_id":"original_rig_cpu_regression","format":{"width":640,"height":360,"fps":12},"shots":[{"id":"R001","category":"3d","kind":"blender","source":"rig.blend","start_frame":0,"scene_start":1,"frames":6},{"id":"R002","category":"3d","kind":"blender","source":"rig.blend","start_frame":6,"scene_start":7,"frames":6}]}))
