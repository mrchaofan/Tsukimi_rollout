import bpy, os,sys,numpy as np
from mathutils import Vector
sys.path.insert(0,os.path.abspath("work"))
import hair
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
skin=hair.mat('skin',(.64,.39,.29),.56)
def addskull(center,r):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=48,location=tuple(hair.coords(center)))
    ob=bpy.context.object
    ob.scale=tuple(.001*np.array(r))
    ob.data.materials.append(skin)
    bpy.ops.object.shade_smooth()
if os.path.exists('hair_mock.blend'):
    with bpy.data.libraries.load(os.path.abspath('hair_mock.blend')) as (a,b):
        b.objects=list(a.objects)
    for ob in b.objects:sc.collection.objects.link(ob)
elif os.path.exists("work/chosen.npy"):
    import json
    p=np.load('work/chosen.npy')*[1,-1,1]
    faces=json.load(open('work/base.json'))['faces']
    ob=hair.mesh_obj("skull",p,faces,[skin])
    mod=ob.modifiers.new('smooth','SUBSURF');mod.render_levels=2;mod.levels=2
else:
    addskull((0,-11,104),(69,87,84))
    addskull((0,-42,141),(60,54,74))
    addskull((0,-4,207),(39,39,62))
    for x in [-66,66]:addskull((x,-9,140),(9,13,24))
hair.build()
dg=bpy.context.evaluated_depsgraph_get()
for ob in list(sc.objects):
    if ob.type=='MESH':
        print(ob.name,len(ob.data.vertices),'valid',not ob.data.validate(),round(sum(p.normal.x*p.center.x+p.normal.y*p.center.y+p.normal.z*(p.center.z-1.404) for p in ob.data.polygons)/len(ob.data.polygons),5))
    if ob.type=='CURVES':
        print(ob.name,len(ob.data.curves),len(ob.data.points),max((ob.data.points[j].position-ob.evaluated_get(dg).data.points[j].position).length for j in range(0,len(ob.data.points),750)))
        if "NOCURVES" in sys.argv:ob.hide_render=True
sc.render.engine='CYCLES'
sc.cycles.samples=5;sc.cycles.max_bounces=3;sc.cycles.use_denoising=True
sc.render.resolution_x=sc.render.resolution_y=576
sc.render.resolution_percentage=100
sc.world=bpy.data.worlds.new('W')
sc.world.color=(.53,.5,.5)
sc.view_settings.view_transform='AgX'
ctr=Vector((0,-.009,1.393))
for ext,power,size in [((.33,-.59,.54),9,.37),((-.4,-.21,.26),3,.36),((-.02,.58,.41),12,.4)]:
    bpy.ops.object.light_add(type='AREA',location=ctr+Vector(ext))
    ob=bpy.context.object;ob.rotation_euler=(ctr-ob.location).to_track_quat('-Z','Y').to_euler()
    ob.data.energy=power;ob.data.shape='DISK';ob.data.size=size
bpy.ops.object.camera_add()
cam=sc.camera=bpy.context.object;cam.data.type='ORTHO';cam.data.ortho_scale=.27
for i,ext in enumerate([(0,-1,0),(1,0,0),(.71,-.71,0),(0,1,.12),(-.84,-.54,0),(.15,-.12,1)]):
    if "SHORT" in sys.argv and i>2:break
    if "SHORT" in sys.argv:sc.render.resolution_percentage=72;sc.cycles.samples=3
    cam.location=ctr+Vector(ext)
    cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=os.path.abspath('work/hair_test%d.png'%i)
    bpy.ops.render.render(write_still=True)
