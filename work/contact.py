import os,sys
sys.path.insert(0,os.path.abspath("work"));sys.path.insert(0,os.path.abspath('work'))
from studio import *
from measure import test
from mathutils.bvhtree import BVHTree as Tree
from mathutils.kdtree import KDTree
from portrait import eyes
def shape(eye_alpha=1.039,suppress=.245):
 q=np.load('work/chosen.npy')
 n=np.load('work/base.npz')['n']
 x,d,v=q.T
 a=np.abs(x)
 # Taper the portion inside the garment around the nape
 s=np.clip((v-208)/43,0,1);s=s*s*(3-2*s)
 q[:,1]=d+s*(np.minimum(d,0)*(-.42)+2)
 q[:,0]=x*(1-.10*s)
 x,d,v=q.T
 # inner corners, flatten lip gap by compressing the walls around the crease
 t=np.exp(-((v-183.85)/4)**2)*np.exp(-(a/18)**6)*np.clip((d-89)/7,0,1)
 v[:]-=(v-183.85)*t*.31
 t=np.exp(-((a-16.5)/2.7)**4-((v-183.65)/.91)**4-((d-91.8)/3.8)**4)
 v[:]+=n[:,2]*t*suppress
 # inner orbit lining
 u=(a-28.02)/13.56;w=(v-125.13)/11.70;l=(d-76.88+.135*(a-28.02))/12.45
 r=np.sqrt(u*u+w*w+l*l)
 bias=.041*np.exp(-(a-27.56)**2/19-(v-125.1)**2/19)*(l>.4)
 k=np.maximum((eye_alpha+bias)/np.maximum(r,.05),1)
 q[:,0]=x+np.sign(x)*u*13.56*(k-1)
 q[:,1]=d+(l*12.45-.135*u*13.56)*(k-1)
 q[:,2]=v+w*11.70*(k-1)
 return q
def tests(o):
 g=bpy.context.evaluated_depsgraph_get()
 t=Tree.FromObject(o,g);ob=o.evaluated_get(g);p=getq(o)
 hits=t.overlap(t)
 scores={'self':len(hits)//2}
 if hits:
  print('self',np.unique([np.round(p[list(ob.data.polygons[i].vertices)].mean(0),0) for i,j in hits],axis=0)[:6])
 for eye in [x for x in bpy.context.scene.objects if '眼球' in x.name]:
  q=eye.evaluated_get(g)
  te=Tree.FromPolygons([q.matrix_world@v.co for v in q.data.vertices],[list(f.vertices) for f in q.data.polygons])
  b=t.overlap(te);scores[eye.name]=len(b)
  if b:
   c=np.vstack([p[list(ob.data.polygons[x].vertices)] for x,y in b]);print('eye contacts',len(b),c.min(0).round(1),c.max(0).round(1))
 return scores
if __name__=='__main__':
 reset();eyes()
 log={};loss=10000
 for i,alpha in enumerate([1.026,1.042,1.056,1.073,1.090]):
  q=shape(alpha)
  o=face(q);res=test(o);hard=tests(o);log[str(alpha)]=dict(r=res,**hard)
  print(i,alpha,hard,res['loss'],flush=True)
  if not sum(hard.values()) and res['loss']<loss:loss=res['loss'];np.save('work/final.npy',q);print('accept')
  bpy.data.objects.remove(o,do_unlink=True)
 json.dump(log,open('work/contact.json','w'))
