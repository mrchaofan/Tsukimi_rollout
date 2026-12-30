import sys,os
sys.path.insert(0,os.path.abspath("work"))
import bpy,uniform
from mathutils import Vector
from math import sin,cos,radians
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
grp=uniform.build()
import limbs
limbs.build()
bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.039,depth=.079,location=(0,-.005,1.282))
bpy.context.object.data.materials.append(limbs.skin)
print(len(grp.objects),sum(len(o.data.polygons) for o in grp.objects))
sc.world=bpy.data.worlds.new('World')
sc.world.color=(.33,.32,.34)
sc.render.engine='CYCLES'
sc.cycles.samples=6
sc.cycles.max_bounces=3
sc.cycles.use_denoising=True
sc.render.resolution_x=570
sc.render.resolution_y=740
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.film_transparent=False
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
def aim(o,target=(0,0,.991)):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
for i,p in enumerate([(-1,-1,2),(1.3,1.3,2.8),(.4,-.2,3.1)]):
    bpy.ops.object.light_add(type='AREA',location=p)
    l=bpy.context.object; aim(l);l.data.energy=[47,84,22][i];l.data.shape='DISK';l.data.size=1.4
bpy.ops.object.camera_add()
cam=bpy.context.object
sc.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.69
for i,angle in enumerate([0,90,180,142]):
    a=radians(angle)
    cam.location=(2*sin(a),-2*cos(a),.991 if i<3 else 1.72)
    aim(cam)
    sc.render.filepath=os.path.abspath('uniform_test%d.png'%i)
    bpy.ops.render.render(write_still=True)
