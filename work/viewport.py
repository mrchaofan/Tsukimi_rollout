import bpy,os
s=bpy.context.scene
s.render.engine='BLENDER_WORKBENCH'
s.display.shading.light='STUDIO'
s.display.shading.studio_light='paint.sl'
s.display.shading.color_type='TEXTURE'
s.display.shading.show_cavity=True;s.display.shading.cavity_type='WORLD'
s.render.resolution_y=800;s.render.resolution_x=392
s.render.filepath=os.path.abspath('work/solid.png')
bpy.ops.render.render(write_still=True)
