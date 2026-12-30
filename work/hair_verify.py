"""Run in background Blender against a built file. Edits are not saved."""
import bpy, numpy as np, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
def verify():
    support=next(o for o in bpy.context.scene.objects if o.name.startswith('发根 · Crown'))
    rows=[o for o in bpy.context.scene.objects if o.type=='CURVES' and o.data.surface==support]
    assert len(rows)==11
    dg=bpy.context.evaluated_depsgraph_get()
    def read(obj,deformed=True):
        o=obj.evaluated_get(dg) if deformed else obj
        p=np.empty((len(o.data.points),3),'f')
        o.data.position_data.foreach_get('vector',p.ravel())
        return p
    def cumulative_shift(shift):
        dg.update()
        return max(float(np.abs(read(o)-read(o,False)-shift).max()) for o in rows)*1e6
    metrics={o.name:len(o.data.curves) for o in rows}
    record={'seed':rows[0]['seed'],'strand_count':metrics,'count':sum(metrics.values()),'points':sum(len(o.data.points) for o in rows),'max_zero_microns':cumulative_shift(0)}
    surface=BVHTree.FromObject(support,dg)
    roots=[]
    for o in rows:
        p=read(o)
        ix=np.empty(len(o.data.curves)+1,'i')
        o.data.curve_offset_data.foreach_get('value',ix)
        rr=p[ix[:-1]]
        roots.extend(surface.find_nearest(r)[3] for r in rr)
    record['max_root_distance_microns']=float(max(roots))*1e6
    bpy.context.view_layer.objects.active=support
    assert support.data.shape_keys is None
    support.shape_key_add(name='Basis')
    movement=support.shape_key_add(name='test')
    movement.value=0
    delta=np.array([.0021,-.003,.0016])
    for vertex in movement.data:vertex.co+=Vector(delta)
    try:
        movement.value=1
        record['max_translated_microns']=cumulative_shift(delta)
    finally:
        movement.value=0;support.shape_key_clear()
    record['max_reset_microns']=cumulative_shift(0)
    p=rows[0].data.points[3]; initial=p.position.copy()
    try:
        p.position.x+=.00038
        rows[0].data.update_tag();dg.update()
        record['single_edit_microns']=float((read(rows[0])[3,0]-initial.x)*1e6)
    finally:
        p.position=initial;rows[0].data.update_tag();dg.update()
    record['after_undo_microns']=cumulative_shift(0)
    print('HAIR_VERIFICATION',record)
    Path('work/hair_verify.json').write_text(json.dumps(record,indent=2,ensure_ascii=False))
if __name__=='__main__':
    if not any(o.name.startswith('发根 · Crown') for o in bpy.context.scene.objects):
        if bpy.data.filepath:raise ValueError('Missing Crown parting in '+bpy.data.filepath)
        exec(open('work/hair_test.py').read().split('sc.render.engine=')[0])
    verify()
