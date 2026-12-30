import sys,os
sys.path.insert(0,os.path.abspath("work"))
import studio as st,bpy,numpy as np,json,math
import portrait,uniform,limbs,hair
st.reset();s=bpy.context.scene
def group(n,obs):
 c=bpy.data.collections.new(n);s.collection.children.link(c)
 for ob in obs:
  for parent in list(ob.users_collection):parent.objects.unlink(ob)
  c.objects.link(ob)
 return c
def make():
 head=portrait.build();group('01    面容 · Portrait',list(s.objects))
 before=set(s.objects);hair.build(head);group('02    乌发 · Bob',set(s.objects)-before)
 uniform.build();limbs.build()
 return head
if __name__=='__main__':
 head=make()
 st.setup()
 s.view_settings.exposure=-.32
 group('05    摄影棚 · Light',[o for o in s.objects if o.type=='LIGHT'])
 s.cycles.samples=7
 bpy.context.view_layer.update()
 st.camera(0,(0,0,.759),.70,1.602,1330)
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('work/P1.blend'),compress=True)
 for angle in [0,38,164,90]:
  st.camera(angle,(0,-.007,1.38),.274,.274,590);st.savepng('work/better%d'%angle)
 for a in (0,90,180):
  st.camera(a,(0,0,.759),.68,1.566,1080);st.savepng('work/body%d'%a)
