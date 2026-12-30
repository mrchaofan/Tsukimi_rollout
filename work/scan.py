import os,sys,bpy,json,numpy as np
sys.path.insert(0,os.path.abspath("work"));from studio import *
from mathutils.bvhtree import BVHTree as Tree
head=next(o for o in bpy.context.scene.objects if '面容' in o.name)
g=bpy.context.evaluated_depsgraph_get()
t=Tree.FromObject(head,g)
p=getq(head)
v,d,h=p[:,0],p[:,1],p[:,2]
for y in range(200,301,5):
 b=(abs(y-h)<2.5)
 print(y, np.round([np.max(abs(v[b])),min(d[b]),max(d[b])],1))
coll=next(c for c in bpy.data.collections if '水手服' in c.name)
D={o.name:Tree.FromObject(o,g) for o in coll.objects if '领' in o.name or '上' in o.name}
print(D.keys())
for side in [-1,1]:
 for z in range(214,300,2):
  hits=[]
  for x in np.arange(-85,85,.5):
   src=world([x,side*220,z])
   def ray(tree):
    hit=tree.ray_cast(src,(0,side,0))[0]
    return -hit[1]*1000*side if hit else -300
   a=ray(t)
   if a>max([ray(o) for o in D.values()]):hits.append(x)
  if hits:print('exposed',side,z,len(hits)/2,hits[0],hits[-1])
print('SELF')
print([(o.name,len(o.data.vertices)) for o in bpy.context.scene.objects if o.type=='MESH' and '眼' in o.name])
ts=t.overlap(t);print(len(ts),ts[:3])
