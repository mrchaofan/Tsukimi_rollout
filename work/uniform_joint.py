exec(open('uniform_check.py').read().split('for i,o in enumerate(objects):')[0])
import limbs
limbs.build()
graph=bpy.context.evaluated_depsgraph_get()
objects=[o.evaluated_get(graph) for o in group.objects]
trees=[BVHTree.FromObject(o,graph) for o in objects]
for obj in limbs.coll.objects:
 o=obj.evaluated_get(graph)
 if max(c[2] for c in o.bound_box)<.640: continue
 tree=BVHTree.FromObject(o,graph)
 for i,tr in enumerate(trees):
    pairs=tree.overlap(tr)
    if not pairs:continue
    ps=[pos(o,a) for a,b in pairs]
    print(o.name,objects[i].name,len(pairs),'|',[(min(m),max(m)) for m in zip(*ps)])
