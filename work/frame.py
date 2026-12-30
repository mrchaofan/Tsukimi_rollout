import bpy
for sc in bpy.data.screens:
 for area in sc.areas:
  if area.type=='VIEW_3D':
   area.spaces.active.region_3d.view_distance=2.205
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
