import os,sys
sys.path.insert(0,os.path.abspath("work"))
import bpy,uniform
from mathutils.bvhtree import BVHTree
bpy.ops.wm.read_factory_settings(use_empty=True)
group=uniform.build()
graph=bpy.context.evaluated_depsgraph_get()
def pos(o,i):
 x,y,z=o.data.polygons[i].center
 return round(x*1000,1),round(y*1000,1),round(1516-z*1000,1)
objects=[o.evaluated_get(graph) for o in group.objects]
trees=[BVHTree.FromObject(o,graph) for o in objects]
for i,o in enumerate(objects):
 for j,p in enumerate(objects[:i+1]):
    pairs=trees[i].overlap(trees[j])
    if i==j:
        pairs=[(a,b) for a,b in pairs if a<b and not set(o.data.polygons[a].vertices).intersection(o.data.polygons[b].vertices)]
    if not pairs:continue
    ps=[pos(o,a) for a,b in pairs]
    print(o.name,p.name,len(pairs),'|',[(min(m),max(m)) for m in zip(*ps)])
