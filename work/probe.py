import os,sys
sys.path.insert(0,os.path.abspath("work"))
from studio import *
from mathutils.bvhtree import BVHTree
reset()
m=mat('clay',(.55,.48,.44));ob=face(m=m)
def probe(ob):
 q=getq(ob)
 t=BVHTree.FromObject(ob,bpy.context.evaluated_depsgraph_get())
 for y in range(118,134):
  row=[str(y)+': ']
  for x in range(15,44):
   a=t.ray_cast(world([x,130,y]),(0,1,0))[0]
   row.append(('%2d'%round(-1000*a[1])) if a and a[1]<-.07 else '--')
  print(' '.join(row))
probe(ob)
setup()
for a in (0,38,90):
 camera(a);savepng('work/clay%d'%a)
