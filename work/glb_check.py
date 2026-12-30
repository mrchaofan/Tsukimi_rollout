import bpy,numpy as np,os,json,struct,hashlib,base64
bpy.ops.wm.read_factory_settings(use_empty=True)
raw=open('回眸.glb','rb').read()
assert raw[:4]==b'glTF' and len(raw)==int.from_bytes(raw[8:12],'little')
data=json.loads(raw[20:20+int.from_bytes(raw[12:16],'little')])
assert not any('uri' in i for i in data['images']+data['buffers'])
page=open('index.html','rb').read()
assert base64.b64encode(raw) in page and base64.b64encode(open('参考图.png','rb').read()) in page
bpy.ops.import_scene.gltf(filepath=os.path.abspath('回眸.glb'))
obs=[o for o in bpy.context.scene.objects if o.type=='MESH']
def verts(o):return np.array([o.matrix_world @ v.co for v in o.data.vertices])
v=np.vstack([verts(o) for o in obs]);assert np.isfinite(v).all()
cen={o.name:float(np.mean(verts(o)[:,1])) for o in obs if any(w in o.name for w in ['月牙','眼球','Apron','Backstay','卷结'])}
assert all(d<0 if any(t in m for t in ('月牙','眼球','Backstay')) else d>0 for m,d in cen.items())
info=dict(objects=len(obs),triangles=sum(len(o.data.polygons) for o in obs),size=(v.max(0)-v.min(0)).tolist(),markers=cen,images=[i['mimeType'] for i in data['images']],embedded=True,model_bytes=len(raw),model_sha256=hashlib.sha256(raw).hexdigest(),html_bytes=len(page))
print(info);json.dump(info,open('work/glb.json','w'),ensure_ascii=False,indent=1)
