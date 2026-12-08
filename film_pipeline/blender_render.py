# Run only with a trusted, prepared Blender scene. Work owns scene/rig creation.
import bpy, sys
from pathlib import Path
out,w,h,fps,start,end=sys.argv[sys.argv.index('--')+1:]
s=bpy.context.scene
s.render.resolution_x=int(w); s.render.resolution_y=int(h); s.render.resolution_percentage=100
s.render.fps=int(fps); s.render.fps_base=1.0
s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGB'
if s.camera is None: raise RuntimeError('scene has no active camera')
for f in range(int(start),int(end)+1):
    s.frame_set(f); s.render.filepath=str(Path(out)/f'{f:06d}.png'); bpy.ops.render.render(write_still=True)
