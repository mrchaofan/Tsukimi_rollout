# Run in Blender. Self-contact tests on evaluated meshes and skirt interfaces.
import os,sys,json
sys.path.insert(0,os.path.abspath("work"))
import bpy,uniform,limbs,numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
group=uniform.build()
lw=limbs.build()
graph=bpy.context.evaluated_depsgraph_get()
objects=[o.evaluated_get(graph) for o in lw.objects]
trees=[BVHTree.FromObject(o,graph) for o in objects]
utrees=[(o.name,BVHTree.FromObject(o.evaluated_get(graph),graph)) for o in group.objects]
report=dict(visible_self_contacts={},uniform_contacts=[],opposite_side_contacts=[],totals=dict(verts=0,faces=0,triangles=0,nail_faces=0),support={},silhouette=[])
for i,o in enumerate(objects):
    t=trees[i]; m=o.data
    report['totals']['verts']+=len(m.vertices)
    report['totals']['faces']+=len(m.polygons)
    report['totals']['triangles']+=len(m.loop_triangles)
    if o.name.startswith('Hand'):report['totals']['nail_faces']+=sum(p.material_index>0 for p in m.polygons)
    if o.name.startswith(('Outsole','Heel • tread')):report['support'][o.name]=min(p.co.z for p in m.vertices)
    inter=[(a,b) for a,b in t.overlap(t) if a<b and not set(m.polygons[a].vertices).intersection(m.polygons[b].vertices)]
    if inter:report['visible_self_contacts'][o.name]=len(inter)
    for j,p in enumerate(objects[:i]):
        if o.name.split(' · ')[-1][0]!=p.name.split(' · ')[-1][0] and t.overlap(trees[j]):
            report['opposite_side_contacts'].append([o.name,p.name])
    for name,ut in utrees:
        hits=t.overlap(ut)
        if hits:report['uniform_contacts'].append([o.name,name,len(hits)])
for v,L,R,F,B in [(860,202,474,943,1082),(880,207,468,944,1078),(900,213,463,947,1073),(920,218,457,949,1067),(940,223,452,952,1062),(960,227,448,954,1058),(980,231,444,954,1056),(1000,233,442,953,1053),(1020,235,441,952,1046),(1040,236,440,949,1042),(1060,234,442,944,1034),(1080,232,445,940,1032),(1100,230,447,936,1030),(1120,227,450,931,1031),(1140,226,450,929,1030),(1160,227,448,929,1028),(1180,229,446,930,1026),(1200,232,443,933,1024),(1220,235,439,936,1022),(1240,239,435,939,1021),(1260,243,430,943,1019),(1280,248,425,946,1018),(1300,253,420,948,1018),(1320,257,416,950,1018),(1340,261,411,952,1018),(1360,265,408,952,1020),(1380,266,407,952,1023),(1400,264,409,950,1032),(1420,267,406,943,1057),(1440,265,408,939,1079),(1462,259,416,937,1139),(1482,253,419,937,1150),(1506,264,406,937,1145)]:
    def bound(side,d):
        seen=[]
        for t in trees:
            for i in range(-120,181,2):
                ray=[i*.001,i*.001,(1516-v)*.001]
                ray[side]=.35*d
                vec=[0,0,0]; vec[side]=-d
                p=t.ray_cast(Vector(ray),Vector(vec))[0]
                if p:seen.append(p[side]*1000+[340,1000][side])
        return round((min if d<0 else max)(seen),1)
    obs=[bound(k,d) for k in (0,1) for d in (-1,1)]
    report['silhouette'].append(dict(v=v,image=[L,R,F,B],model=obs))
r=report['silhouette']
a=np.array([x['model'] for x in r])-np.array([x['image'] for x in r])
report['mean_absolute_error_px']=np.mean(abs(a),0).tolist()
report['max_absolute_error_px']=np.max(abs(a),0).tolist()
report['notes']='Legs contact inner lining. Measurements in source projection, ±2 mm ray sampling in depth. Same-side assembly seams assumed attached, excluded from cross-part tests.'
print({k:v for k,v in report.items() if k!='silhouette'})
json.dump(report,open('limbs_metrics.json','w'),ensure_ascii=False,indent=2)
