from studio import *
from mathutils.bvhtree import BVHTree
def tex(ob,uv,name):
 data=ob.data;layer=data.uv_layers.new(name='Paint')
 arr=uv[np.array([v.vertex_index for v in data.loops])]
 layer.uv.foreach_set('vector',arr.ravel().astype('f'))
 data.uv_layers.active_index=len(data.uv_layers)-1;layer.active_render=True
 tree=data.materials[0].node_tree
 t=tree.nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(os.path.abspath('work/'+name+'.png'),check_existing=True)
 t.image.pack();t.location=(-550,300);t.extension='EXTEND'
 n=tree.nodes.new('ShaderNodeUVMap');n.uv_map='Paint';n.location=(-810,300)
 tree.links.new(n.outputs[0],t.inputs['Vector']);tree.links.new(t.outputs[0],tree.nodes['Principled BSDF'].inputs['Base Color'])
def porcelain(name):
 m=mat(name,(.64,.408,.317),.495,.28);tree=m.node_tree
 bs=tree.nodes['Principled BSDF'];bs.inputs['Subsurface Weight'].default_value=.08;bs.inputs['Subsurface Scale'].default_value=.0027
 co=tree.nodes.new('ShaderNodeTexCoord');co.location=(-920,-260)
 noise=tree.nodes.new('ShaderNodeTexNoise');noise.location=(-630,-260)
 noise.inputs['Scale'].default_value=3400;noise.inputs['Detail'].default_value=3
 bump=tree.nodes.new('ShaderNodeBump');bump.location=(-330,-230);bump.inputs['Strength'].default_value=.12;bump.inputs['Distance'].default_value=.00007
 tree.links.new(co.outputs['Object'],noise.inputs['Vector']);tree.links.new(noise.outputs['Fac'],bump.inputs['Height']);tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
 return m
def eyes():
 for s in [-1,1]:
  c=mat('瞳色 · 深栗 '+str(s),(.12,.048,.028),.205,.42)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=80,ring_count=48,radius=1)
  e=bpy.context.object;e.name='02 · 眼球 '+('L' if s==1 else 'R')
  e.data.materials.append(c)
  a=np.array([v.co[:] for v in e.data.vertices])
  x=28.02+13.56*a[:,0];v=125.13-11.7*a[:,2];d=76.88-12.45*a[:,1]-.135*(x-28.02)
  r=np.hypot(x-27.55,v-125.1)
  d+=.54*np.exp(-(r/4.55)**2)*np.clip(-a[:,1],0,1)
  e.data.vertices.foreach_set('co',world(np.column_stack([s*x,d,v])).ravel().astype('f'))
  if s<0:e.data.flip_normals()
  e.data.polygons.foreach_set('use_smooth',np.ones(len(e.data.polygons),bool));e.data.update()
  uv=np.c_[.5+s*(x-27.55)/40,.5-(v-125.1)/40];tex(e,uv,'iris')
  for vert in e.data.vertices:vert.co-=Vector(world([s*28.02,76.88,125.13]))
  e.location=world([s*28.02,76.88,125.13])
def fibers(title,lines,m):
 cu=bpy.data.curves.new(title,'CURVE');cu.dimensions='3D';cu.resolution_u=2;cu.bevel_depth=.001;cu.bevel_resolution=1;cu.use_fill_caps=True
 for points,rads in lines:
  pts=world(points)
  sp=cu.splines.new('POLY');sp.points.add(len(points)-1)
  sp.points.foreach_set('co',np.c_[pts,np.ones(len(pts))].astype('f').ravel())
  sp.points.foreach_set('radius',np.array(rads,dtype='f'))
 o=bpy.data.objects.new(title,cu);bpy.context.collection.objects.link(o);cu.materials.append(m)
 return o
def details(head):
 from mathutils import Vector
 rng=np.random.default_rng(103)
 brow=mat('烟棕 · 眉',(.049,.026,.019),.63,.19);lash=mat('墨棕 · 睫',(.019,.008,.008),.55,.19)
 fine=mat('茶褐 · 睑际',(.081,.032,.025),.54)
 bpy.context.view_layer.update()
 tree=BVHTree.FromObject(head,bpy.context.evaluated_depsgraph_get())
 def ray(x,v):
  a=tree.ray_cast(world([x,160,v]),(0,1,0))[0];return -a[1]*1000 if a is not None else -100
 def line(s,i,x):
  h=np.linspace(116.5,134,100);k=[y for y in h if ray(s*x,y)<69]
  if k:v=(k[0]-.20) if i==0 else (k[-1]+.20)
  else:v=129 if x<27 else 124.85
  b=-1 if i==0 else 1
  return v,max(ray(s*x,v),ray(s*x,v+b*.25),ray(s*x,v+b*.5))
 for s in (-1,1):
  side=' L' if s>0 else ' R'
  bs=[]
  for j in range(370):
   x=rng.uniform(13,45.6)
   cent=lambda u:109.8-3.1*math.exp(-((u-33)/13)**2)+.32*max(0,u-42)
   v0=(cent(x)+rng.normal(0,1.17)+.85*max(0,(26-x)/13))
   w=rng.uniform(2.5,5.4)
   h=rng.uniform(-1.5,1.1)-2.8*max(0,(32-x)/17)
   pts=[];rad=[];thick=rng.uniform(.036,.076)
   for t in np.linspace(0,1,6):
    u=x+w*t;v=v0+cent(u)-cent(x)+h*t-.43*sin(t*pi);d=ray(s*u,v)
    pts.append([s*u,d-.043+.17*sin(2.1*t),v]);rad.append(thick*(1-t**1.4)+.002)
   bs.append((pts,rad))
  fibers('03 · 眉丝'+side,bs,brow).parent=head
  for lower in [0,1]:
   xs=np.linspace(19.7,40.6,70); a=np.array([line(s,lower,x) for x in xs])
   a[1:-1]=.25*a[:-2]+.5*a[1:-1]+.25*a[2:]
   pts=np.c_[s*xs,a[:,1]+.08,a[:,0]]
   widths=np.sin(np.linspace(.001,pi-.001,len(xs)))**.47
   fibers('04 · 睫线'+str(lower)+side,[(pts,.01+widths*(.16 if lower else .50))],fine if lower else lash).parent=head
   lines=[]
   for j in range(62 if lower else 103):
    u=rng.uniform(20.2 if not lower else 21.9,40.4);k=(u-19.7)/21
    v,d=[np.interp(u,xs,a[:,i]) for i in [0,1]]
    l=rng.uniform(.55,1.04)*sin(k*pi*.85)**.44
    w=(k-.35)*4.1+rng.normal(0,.35)
    pts=[];rad=[];r0=rng.uniform(.045,.082)
    for t in np.linspace(0,1,6):
     h=(1.8*t+.63*t*t) if lower else (.28*t-2.96*t*t)
     pts.append([s*(u+w*t*l),d-.093+(1.7 if lower else 4.3)*l*math.sin(1.5*t),v+l*h]);rad.append(r0*(1-.97*t))
    lines.append((pts,rad))
   fibers(('04 · 下睫' if lower else '04 · 上睫')+side,lines,fine if lower else lash).parent=head
def build():
 porcelain('Porcelain')
 q=np.load('work/release.npy')
 ob=face(q,porcelain('绯樱 · 肌理'))
 x,d,h=q.T
 uv=np.c_[.5+x/256,1-h/256]
 # Preserve the original UVs on the base. The second layer is facial albedo only.
 uv[:,1]+=np.clip((36-d)/12,0,1)*1.25
 tex(ob,uv,'camellia')
 ob['Design']='向后回望 · 头面 −Y，躯干 +Y'
 ob['Topology']='Blender Human Base Meshes 1.4.1 / Dan Ulrich / CC0'
 ob['Pose']='static'
 eyes();details(ob)
 c=mat('唇内 · 暗胭脂',(.059,.009,.011),.7,.08)
 bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=16,radius=1,location=world([0,81,184]))
 o=bpy.context.object;o.name='05 · 口腔内侧';o.scale=(.021,.010,.007);o.data.materials.append(c)
 return ob
