"""Representative 1080p CPU regression: imported rigged human, animated head, camera, glass and water."""
import bpy, math, json, sys, re, os
from mathutils import Vector, Matrix, Quaternion
from pathlib import Path

out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
assets=out/"assets"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
bpy.ops.import_scene.fbx(filepath=str(assets/"Export/Male_Adult_04_facial.fbx"),use_image_search=True)
imported=list(bpy.context.scene.objects)
rigs=[o for o in imported if o.type=="ARMATURE"]
assert rigs,"no rig in source"
rig=max(rigs,key=lambda o:len(o.data.bones))
meshes=[o for o in imported if o.type=="MESH" and any(m.type=="ARMATURE" for m in o.modifiers)]
assert meshes,"no skinned mesh"
def hierarchy(o):
    names=[]
    while o: names.append(o.name.lower());o=o.parent
    return " ".join(names)
hi=[o for o in meshes if any(k in hierarchy(o) for k in ("hipoly","highpoly","high_poly","lod0"))]
if hi:
    for o in meshes:
        if o not in hi: o.hide_render=True; o.hide_set(True)
    meshes=hi
else:
    for o in meshes:
        if any(k in hierarchy(o) for k in ("midpoly","lowpoly","ultralow","lod1","lod2","lod3")):
            o.hide_render=True;o.hide_set(True)
    meshes=[o for o in meshes if not o.hide_render]
assert meshes
print("MESHES",[(o.name,len(o.data.vertices)) for o in meshes],flush=True)
# Keep only main avatar, omit duplicate LOD meshes.
for o in imported:
    if o.type=="MESH" and o not in meshes: o.hide_render=True
for o in imported:
    if o.animation_data: o.animation_data_clear()
for b in rig.pose.bones:
    b.rotation_mode="QUATERNION"
    b.matrix_basis=Matrix.Identity(4)
bpy.context.view_layer.update()
bb=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
lo=Vector(tuple(min(v[i] for v in bb) for i in range(3)))
hi=Vector(tuple(max(v[i] for v in bb) for i in range(3)))
height=hi.z-lo.z
assert height>0.01, (lo,hi)
origin=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
scale=1.78/height
xf=Matrix.Diagonal((scale,scale,scale,1))@Matrix.Translation(-origin)
roots=[o for o in imported if o.parent is None]
for o in roots:o.matrix_world=xf@o.matrix_world
bpy.context.view_layer.update()
bones=list(rig.pose.bones)
def norm(name):return re.sub(r"[^a-z0-9]","",name.lower())
def find(side,part):
    for b in bones:
        n=norm(b.name)
        if n.endswith(side+part) or n.endswith(part+side):return b
    return None
head=next((b for b in bones if norm(b.name).endswith("head")),None)
left=find("l","upperarm");right=find("r","upperarm")
lf=find("l","forearm");rf=find("r","forearm")
lw=find("l","hand");rw=find("r","hand")
assert head and left and right, [b.name for b in bones]
def world_head(b):return rig.matrix_world@b.head
up=Vector((0,0,1))
side=world_head(right)-world_head(left);side.z=0;side.normalize()
forward=up.cross(side).normalized()
# Set shoulder/elbow joints into a natural standing pose without finger/prop contact.
def aim(b,child,target):
    if not b or not child:return
    h=world_head(b); v=world_head(child)-h
    if v.length<1e-5:return
    q=v.normalized().rotation_difference(target.normalized())
    transform=Matrix.Translation(h)@q.to_matrix().to_4x4()@Matrix.Translation(-h)
    b.matrix=rig.matrix_world.inverted()@transform@rig.matrix_world@b.matrix
    bpy.context.view_layer.update()
for b,f,w,s in [(left,lf,lw,-1),(right,rf,rw,1)]:
    aim(b,f,-up+.15*s*side+.08*forward)
    aim(f,w,-up+.23*forward+.05*s*side)
# Texture relinking by original names, then pack the source textures.
loaded=[]
for im in list(bpy.data.images):
    name=im.filepath.replace("\\","/").split("/")[-1]
    if not name.lower().endswith(".tga"): name=im.name.split(".tga")[0]+".tga"
    p=assets/"Textures"/name
    if not p.exists():
        matches=[f for f in (assets/"Textures").glob("*.tga") if f.name.lower()==name.lower()]
        if matches:p=matches[0]
    if p.exists():
        im.filepath=str(p);im.reload();loaded.append(p.name)
# Ensure body/head color maps actually drive material base colors.
for m in {m for o in meshes for m in o.data.materials if m}:
    m.use_nodes=True; nt=m.node_tree; bs=nt.nodes.get("Principled BSDF")
    if bs is None:continue
    socket=bs.inputs["Base Color"]
    if not socket.is_linked:
        name=m.name.lower()
        choice="m006_head_color.tga" if any(k in name for k in ("head","face","hair")) else "m006_body_color.tga"
        im=bpy.data.images.load(str(assets/"Textures"/choice),check_existing=True)
        tex=nt.nodes.new("ShaderNodeTexImage");tex.image=im;nt.links.new(tex.outputs["Color"],socket);loaded.append(choice)
    if "Roughness" in bs.inputs:bs.inputs["Roughness"].default_value=.47
bpy.ops.file.pack_all()
assert any("head_color" in x or "body_color" in x for x in loaded),loaded

def mat(name,col,rough=.4,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value=(*col,1);n.inputs["Roughness"].default_value=rough;n.inputs["Metallic"].default_value=metal;return m
def dielectric(name,ior,rough):
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    g=t.nodes.new("ShaderNodeBsdfGlass");g.inputs["IOR"].default_value=ior;g.inputs["Roughness"].default_value=rough;g.inputs["Color"].default_value=(.98,.99,1,1)
    o=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(g.outputs[0],o.inputs[0]);return m
wood=mat("Warm walnut",(.14,.052,.021),.32)
wall=mat("Midnight teal",(.024,.065,.082),.65)
yellow=mat("Pencil gold",(.96,.55,.025),.35)
pink=mat("Pink eraser",(.62,.16,.17),.52)
graphite=mat("Graphite",(.035,.032,.03),.45)
glass=dielectric("Glass wall",1.45,.015);water=dielectric("Water",1.333,.005)
def box(name,loc,dimensions,m,rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=dimensions
    if rot:o.rotation_euler=rot
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(m);return o
def cylinder(name,a,b,r,m,verts=64):
    a,b=Vector(a),Vector(b);d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=(a+b)/2)
    o=bpy.context.object;o.name=name;o.rotation_euler=d.to_track_quat("Z","Y").to_euler();o.data.materials.append(m)
    for p in o.data.polygons:p.use_smooth=True
    return o
yaw=math.atan2(side.y,side.x)
table=forward*.55
table.z=.96
box("Table top",table,(1.75,.8,.08),wood,(0,0,yaw))
box("Studio background",(-forward*1.6+up*1.4),(6,.15,3.5),wall,(0,0,yaw))
box("Floor",Vector((0,0,-.08)),(9,9,.15),wall)
c=table+up*.04+side*.16+forward*.13
# Closed glass shell with real wall thickness, no coplanar faces.
rings=[(.102,0),(.102,.015),(.107,.29),(.101,.29),(.096,.022),(.096,.017)]
vs=[];fs=[];n=80
for r,z in rings:
    for j in range(n):
        a=2*math.pi*j/n;vs.append(tuple(c+side*(r*math.cos(a))+forward*(r*math.sin(a))+up*z))
for i in range(len(rings)):
    k=(i+1)%len(rings)
    for j in range(n):fs.append((i*n+j,i*n+(j+1)%n,k*n+(j+1)%n,k*n+j))
mesh=bpy.data.meshes.new("Glass shell");mesh.from_pydata(vs,[],fs);mesh.update()
obj=bpy.data.objects.new("Glass tumbler",mesh);sc.collection.objects.link(obj);obj.data.materials.append(glass)
for p in mesh.polygons:p.use_smooth=True
cylinder("Water volume",c+up*.022,c+up*.185,.095,water)
a=c-side*.06+up*.035;b=c+side*.13+up*.39;d=(b-a).normalized()
cylinder("Pencil",a,b,.010,yellow,6)
cylinder("Eraser",b,b+d*.032,.010,pink,16)
cylinder("Tip",a-d*.024,a,.006,graphite,12)
# Animate head with a small downward tilt; avoid extreme facial deformation.
head.rotation_mode="QUATERNION"
q0=head.rotation_quaternion.copy()
localaxis=(rig.matrix_world@head.matrix).to_3x3().inverted()@side
localaxis.normalize()
for f,a in [(1,0),(27,math.radians(9)),(54,math.radians(3))]:
    head.rotation_quaternion=q0@Quaternion(localaxis,a)
    head.keyframe_insert(data_path="rotation_quaternion",frame=f)
target=forward*.31+up*1.27
camdata=bpy.data.cameras.new("Camera");camdata.lens=50
cam=bpy.data.objects.new("Camera",camdata);sc.collection.objects.link(cam);sc.camera=cam
for f,loc in [(1,forward*3.6+side*.55+up*1.60),(54,forward*3.15-side*.38+up*1.48)]:
    cam.location=loc;cam.rotation_euler=(target-loc).to_track_quat("-Z","Y").to_euler()
    cam.keyframe_insert(data_path="location",frame=f);cam.keyframe_insert(data_path="rotation_euler",frame=f)
sc.world=bpy.data.worlds.new("World");sc.world.use_nodes=True
sc.world.node_tree.nodes["Background"].inputs[0].default_value=(.12,.16,.20,1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value=.38
for name,loc,power,col,size in [
    ("Amber key",forward*1.8-side*1.3+up*2.5,500,(1,.69,.38),2.2),
    ("Cool fill",forward*1.1+side*1.7+up*2.15,350,(.46,.73,1),2.5),
    ("Rim",-forward*.5+side*.8+up*2.6,450,(.4,.73,1),1.4)]:
    ld=bpy.data.lights.new(name,"AREA");ld.energy=power;ld.color=col;ld.shape="DISK";ld.size=size
    l=bpy.data.objects.new(name,ld);sc.collection.objects.link(l);l.location=loc;l.rotation_euler=(target-loc).to_track_quat("-Z","Y").to_euler()
sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=8;sc.cycles.use_denoising=False
sc.cycles.max_bounces=5;sc.cycles.transmission_bounces=4
sc.render.use_persistent_data=True
sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.render.fps=30;sc.render.fps_base=1
sc.frame_start=1;sc.frame_end=54
sc.view_settings.view_transform="AgX"
def sample(f):
    sc.frame_set(f);bpy.context.view_layer.update()
    return {"frame":f,"head_rotation":list(head.rotation_quaternion),"camera":list(cam.location)}
s1=sample(1);s2=sample(54)
assert (Vector(s1["camera"])-Vector(s2["camera"])).length>.05
assert s1["head_rotation"]!=s2["head_rotation"]
report={"blender":bpy.app.version_string,"asset":"Microsoft Rocketbox Male_Adult_04_facial","bones":len(rig.data.bones),"skinned_meshes":len(meshes),"mesh_vertices":sum(len(o.data.vertices) for o in meshes),"textures":sorted(set(loaded)),"samples":8,"denoising":False,"native_resolution":[1920,1080],"frames":54,"head_bone":head.name,"start":s1,"end":s2,"scope":"final dimensions, low-sample CPU benchmark; not final visual quality"}
print(json.dumps(report,indent=2),flush=True)
(out/"rig_report.json").write_text(json.dumps(report,indent=2))
sc.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/"scene.blend"))
shots=[{"id":f"H{i+1:03d}","category":"3d","kind":"blender","source":"scene.blend","start_frame":i*18,"scene_start":i*18+1,"frames":18} for i in range(3)]
(out/"manifest.json").write_text(json.dumps({"project_id":"human_glass_1080p_cpu_benchmark","format":{"width":1920,"height":1080,"fps":30},"shots":shots}))
