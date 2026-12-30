import sys,os
sys.path[:0]=[os.getcwd(),os.path.abspath('work')]
from studio import *
from measure import test
from contact import tests
from mathutils.bvhtree import BVHTree as Tree
import hashlib
o=next(o for o in s.objects if '面容' in o.name)
p=getq(o);ref=np.load('work/before.npy')
before=json.load(open('work/before.json'));hv=hashlib.sha256(p.tobytes()).hexdigest()
assert np.isfinite(p).all()
report={'diff_mm':float(np.max(abs(p-ref))),'frame':s.frame_current,'mesh_sha256':hv,'exact':before['mesh_sha256']==hv,'keyed_objects':[o.name for o in s.objects if o.type=='MESH' and o.data.shape_keys is not None],'packed':{i.name:[i.packed_file.size if i.packed_file else None,list(i.size)] for i in bpy.data.images if i.source=='FILE'},'number':len(s.objects),'structure':tests(o),'measure':test(o)}
assert report['diff_mm']<.0005 and not sum(report['structure'].values())
dg=bpy.context.evaluated_depsgraph_get()
def z(o):return np.array([o.matrix_world@npvec.co for npvec in o.evaluated_get(dg).data.vertices])
allm=[o for o in s.objects if o.type=='MESH']
V=np.vstack([z(o) for o in allm]);report['size']=(V.max(0)-V.min(0)).tolist();report['bbox']=[V.min(0).tolist(),V.max(0).tolist()]
report['directions']={o.name:float(z(o)[:,1].mean()) for o in allm if any(word in o.name for word in ['月牙','卷结','眼球','Apron','Backstay'])}
report['directions']['nose']=float(o.data.vertices[3111].co.y)
print('OK',report['diff_mm'],report['packed'],report['measure']['rmse'],report['size'],report['directions'])
json.dump(report,open('work/verified.json','w'),indent=2,ensure_ascii=False)
