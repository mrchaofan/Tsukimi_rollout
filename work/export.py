import os,bpy,json
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.context.scene.objects:
 if o.type in {'MESH','CURVE'}:
  o.hide_set(False);o.select_set(True)
  for m in o.modifiers:
   if m.type=='SUBSURF':m.levels=min(m.levels,2 if '面容' in o.name else 1)
  if o.type=='CURVE':o.data.bevel_resolution=0
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=os.path.abspath('回眸.glb'),export_format='GLB',export_apply=True,export_animations=False,export_cameras=False,export_lights=False,export_yup=True,export_extras=False,export_texcoords=True,export_image_format='JPEG',export_jpeg_quality=94,use_selection=True,export_materials='EXPORT')
