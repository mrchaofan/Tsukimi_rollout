import bpy,numpy as np,json
with bpy.data.libraries.load('/tmp/fuliHBM.blend') as (a,b):
 b.objects=[x for x in a.objects if 'head_animation_realistic' in x]
for o in b.objects:
 v=np.array([x.co[:] for x in o.data.vertices])*1000
 print(o.name,len(v),v.min(0),v.max(0),o.location[:],o.scale[:],o.rotation_euler[:],o.modifiers.keys())
 if len(v)==3242:
  d=o.data
  np.savez('work/base.npz',v=v,e=np.array([x.vertices[:] for x in d.edges]),n=np.array([x.normal[:] for x in d.vertices]),uv=np.array([p.uv[:] for p in d.uv_layers.active.data]))
  json.dump(dict(vertices=v.tolist(),faces=[p.vertices[:] for p in d.polygons],uv=[p.uv[:] for p in d.uv_layers.active.data]),open('work/base.json','w'))
