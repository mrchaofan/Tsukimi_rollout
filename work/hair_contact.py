import bpy, numpy as np, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
def contact():
    support=next(o for o in bpy.context.scene.objects if o.name.startswith('发根 · Crown'))
    skull=next(o for o in bpy.context.scene.objects if o.type=='MESH' and len(o.data.vertices)==3242)
    dg=bpy.context.evaluated_depsgraph_get()
    q=skull.evaluated_get(dg)
    tree=BVHTree.FromPolygons([q.matrix_world@v.co for v in q.data.vertices],[p.vertices[:] for p in q.data.polygons])
    data={}
    for ob in support.children:
        o=ob.evaluated_get(dg)
        if o.type=='MESH':
            vol=BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[p.vertices[:] for p in o.data.polygons])
            hits=tree.overlap(vol)
            data[ob.name]=dict(count=len(o.data.vertices),triangle_hits=len(hits),details=[(i,j,list(o.data.polygons[j].center)) for i,j in hits[:3]])
        elif o.type=='CURVES':
            pos=np.empty((len(o.data.points),3),'f')
            radii=np.empty(len(pos),'f')
            o.data.position_data.foreach_get('vector',pos.ravel())
            o.data.attributes['radius'].data.foreach_get('value',radii)
            minimum=2
            n=0
            for p,r in zip(pos,radii):
                co=o.matrix_world@Vector(p)
                z,no,_,d=tree.find_nearest(co,.01)
                if z is None:continue
                dist=(co-z).dot(no)-float(r)
                minimum=min(minimum,dist)
                n+=dist<0
            data[ob.name]=dict(count=len(pos),miss_count=n,min_mm=minimum*1000)
    print('HAIR_CONTACT',data)
    Path('work/hair_contact.json').write_text(json.dumps(data,indent=2,ensure_ascii=False))
if __name__=="__main__":
    if not any(o.name.startswith('发根 · Crown') for o in bpy.context.scene.objects):
        if bpy.data.filepath:raise ValueError('Missing Crown parting in '+bpy.data.filepath)
        exec(open('work/hair_test.py').read().split('sc.render.engine=')[0])
    contact()
