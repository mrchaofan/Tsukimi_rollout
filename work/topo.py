import sys,os, numpy as np,bpy
sys.path.insert(0,os.path.abspath("work"));from studio import *
from mathutils.bvhtree import BVHTree as Tree
def topo(head,verbose=True):
 g=bpy.context.evaluated_depsgraph_get()
 t=Tree.FromObject(head,g)
 ob=head.evaluated_get(g)
 p=getq(head);a=t.overlap(t)
 if verbose:
  for x,y in a[:25]:
   if x>y:continue
   print(x,y,*[p[list(ob.data.polygons[b].vertices)].mean(0).round(2) for b in (x,y)])
 print('Self pairs',len(a)//2)
 for eye in [x for x in bpy.context.scene.objects if '眼球' in x.name]:
  q=eye.evaluated_get(g)
  te=Tree.FromPolygons([q.matrix_world@v.co for v in q.data.vertices],[list(f.vertices) for f in q.data.polygons])
  b=t.overlap(te)
  if b:
   c=np.vstack([p[list(ob.data.polygons[x].vertices)] for x,y in b]); print('eye contacts',len(b),c.min(0),c.max(0))
  else:print('eye contacts',0)
 return len(a)
if __name__=='__main__':
 o=next(o for o in bpy.context.scene.objects if '面容' in o.name)
 topo(o)
 o.data.vertices.foreach_set('co',world(np.load('work/prior.npy')).ravel().astype('f'));o.data.update();bpy.context.view_layer.update()
 print('raw');topo(o,False)
