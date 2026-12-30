import sys,os
sys.path.insert(0,os.path.abspath("work"))
from make import *
from mathutils import Vector,Quaternion
import hashlib
head=make()
st.setup();s.view_settings.exposure=-.33
lights=group('05    摄影棚 · Light',[o for o in s.objects if o.type=='LIGHT'])
for c in s.collection.children:
 if c.name.startswith('水手'):c.name='03    水手服 · Sailor'
 if c.name.startswith('LIMBS'):c.name='04    四肢与鞋袜 · Limbs'
for i,c in enumerate(sorted(list(s.collection.children),key=lambda o:o.name)):
 c.color_tag='COLOR_0'+str([3,5,4,8,7][i])
root=bpy.data.objects.new('回眸  |  反身女鬼',None);root.empty_display_type='CIRCLE';root.empty_display_size=.21
root['造型']='角色头朝 −Y，身体和鞋尖朝 +Y。头身反向是设计的一部分。'
root['来源']='头部、手部源自 Blender Human Base Meshes 1.4.1 (CC0)；造型、头发、服装与其余部件参照设定图制作。'
root['单位']='米 · 无实物标尺，采用约 1.51 m 的设计高度'
s.collection.objects.link(root)
for o in s.objects:
 if o!=root and o.type in {'MESH','CURVE','CURVES'} and o.parent is None:o.parent=root
for a in (180,90,38,0):
 cam=st.camera(a,(0,0,.748),.68,1.60,1920);cam.name={0:'A · 正视',38:'B · 斜侧',90:'C · 侧视',180:'D · 反向'}[a]
for o in list(s.objects):
 if o.type=='CAMERA':
  for c in list(o.users_collection):c.objects.unlink(o)
  lights.objects.link(o)
s.cycles.samples=32;s.cycles.preview_samples=10
s.render.filepath='//回眸_渲染.png';s.render.film_transparent=True
s.render.image_settings.color_mode='RGBA'
s.unit_settings.system='METRIC'
s.name='回眸 · 反身女鬼'
s.frame_start=1;s.frame_end=1;s.frame_set(1)
s.render.resolution_x=816;s.render.resolution_y=1920
bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=root
for sc in bpy.data.screens:
 for area in sc.areas:
  if area.type=='VIEW_3D':
   v=area.spaces.active;v.clip_start=.001;v.clip_end=120
   v.overlay.show_overlays=False;v.show_gizmo=False
   v.shading.type='SOLID';v.shading.light='STUDIO';v.shading.color_type='TEXTURE'
   v.shading.studio_light='paint.sl';v.shading.show_cavity=True;v.shading.cavity_type='WORLD';v.shading.curvature_ridge_factor=.32;v.shading.curvature_valley_factor=.5
   v.shading.show_specular_highlight=True;v.shading.background_type='VIEWPORT';v.shading.background_color=(.40,.39,.40)
   r=v.region_3d;r.view_perspective='ORTHO';r.view_location=Vector((0,0,.751));r.view_distance=2.205;r.view_rotation=Quaternion((.70710678,.70710678,0,0))
for material in bpy.data.materials:
 if not material.node_tree: continue
 for node in material.node_tree.nodes:
  if node.type=='TEX_IMAGE':material.node_tree.nodes.active=node
for image in bpy.data.images:
 if image.packed_file:image.filepath='//'+image.name
bpy.context.view_layer.update()
q=st.getq(head);np.save('work/before.npy',q)
log={'version':bpy.app.version_string,'vertices':len(q),'mesh_sha256':hashlib.sha256(q.tobytes()).hexdigest(),'frame':s.frame_current,'materials':len(bpy.data.materials),'meshes':len(bpy.data.meshes),'objects':len(s.objects),'head_vertices':len(head.data.vertices),'source':'Human Base Meshes 1.4.1','units':'m'}
json.dump(log,open('work/before.json','w'))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('回眸.blend'),compress=True)
