import bpy,numpy as np,math,os,json,sys,random
from mathutils import Vector
from math import sin,cos,pi
s=bpy.context.scene
def reset():
 bpy.ops.wm.read_factory_settings(use_empty=True)
 global s
 s=bpy.context.scene
def mesh(name,v,f,m=None):
 me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update()
 ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
 if m:me.materials.append(m)
 me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=bool))
 return ob
def mat(name,c,r=.5,spec=.28):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
 n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*c,1);n.inputs['Roughness'].default_value=r;n.inputs['Specular IOR Level'].default_value=spec
 m.roughness=r;return m
def world(q):
 return (np.array(q)*[1,-1,-1]+[0,0,1516])/1000
def into(v):return np.array(v)*[1000,-1000,-1000]+[0,0,1516]
def face(q=None,m=None,levels=2):
 q=np.load('work/fit.npy') if q is None else q
 data=json.load(open('work/base.json'))
 ob=mesh('01 · 面容 | 凝视',world(q).tolist(),data['faces'],m)
 uv=ob.data.uv_layers.new(name='UVMap');uv.uv.foreach_set('vector',np.float32(data['uv']).ravel())
 mod=ob.modifiers.new('光滑曲面','SUBSURF');mod.levels=mod.render_levels=levels;mod.uv_smooth='NONE'
 return ob
def getq(ob):
 bpy.context.view_layer.update();eg=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());n=len(eg.data.vertices);p=np.empty((n,3),np.float32);eg.data.vertices.foreach_get('co',p.ravel());return into(p)
def light(n,p,focus,size,power,col,aspect=1):
 d=bpy.data.lights.new(n,'AREA');d.energy=power;d.size=size;d.color=col;d.shape='DISK'
 if aspect!=1:d.shape='RECTANGLE';d.size_y=size*aspect
 o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);o.location=p;o.rotation_euler=(Vector(focus)-Vector(p)).to_track_quat('-Z','Y').to_euler();o.hide_set(True)
def setup():
 s.render.engine='CYCLES';s.cycles.samples=5;s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2;s.cycles.use_denoising=True
 s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.film_transparent=True
 s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
 s.world=bpy.data.worlds.new('玉灰');s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.58,.62,.76,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.325
 light('主光',(.9,-1.5,2.25),(0,0,1.18),1.23,68,(1,.865,.77),1.28)
 light('补光',(-1.25,-.95,1.8),(0,0,1.1),1.45,28,(.75,.86,1))
 light('轮廓光',(-.92,.86,2.18),(0,0,1.12),.65,51,(1,.90,.81),1.85)
 light('天窗',(.34,.4,2.62),(0,0,1.13),1,21,(.85,.88,1))
 light('柔光屏',(.97,1.65,1.38),(0,0,.9),1.3,33,(.94,.9,1),1.4)
def camera(angle,center=(0,-.012,1.385),width=.258,height=.258,pixels=512,tilt=0):
 d=bpy.data.cameras.new('正交镜头');o=bpy.data.objects.new('视角 %s°'%angle,d);bpy.context.collection.objects.link(o);s.camera=o;a=math.radians(angle);b=math.radians(tilt);vec=Vector((sin(a)*cos(b),-cos(a)*cos(b),sin(b)));o.location=Vector(center)+3.2*vec;o.rotation_euler=(-vec).to_track_quat('-Z','Y').to_euler();o.hide_set(True)
 d.type='ORTHO';d.ortho_scale=max(width,height)
 s.render.resolution_x=round(width/height*pixels);s.render.resolution_y=pixels
 return o
def savepng(name):
 s.render.filepath=os.path.abspath(name+'.png');bpy.ops.render.render(write_still=True)
