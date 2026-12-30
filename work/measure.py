import bpy,numpy as np,json,os,sys
sys.path.insert(0,os.path.abspath("work"))
from studio import *
from mathutils.bvhtree import BVHTree
cons=json.load(open('work/constraints.json'))
def test(o):
 p=getq(o); t=BVHTree.FromObject(o,bpy.context.evaluated_depsgraph_get());x,d,v=p.T
 def hit(u,h,b=150):
  a=t.ray_cast(world([u,b,h]),(0,1,0))[0];return float(-1000*a[1]) if a else -100
 def side(y):
  return max(hit(i,y) for i in np.arange(-14,14,.5))
 def dev(data,target):return np.sqrt(np.mean((np.asarray(data)-np.asarray(target))**2))
 a=cons['arcs']
 pr=np.arange(98,212,.5);prof=np.array([side(h) for h in pr])
 r=np.array(a['profile']);tar=np.interp(pr,r[:,0],r[:,1])
 eye={};err={};w=np.arange(21,40,.5)
 for si in [1,-1]:
  for kind in ['upper','lower']:
   res=[];r=np.array(a[kind]);v0=np.interp(w,r[:,0],r[:,1])
   for j,u in enumerate(w):
    h=np.arange(116,135,.20);h=h[[hit(u*si,y)<69 for y in h]]
    res.append(float(h[0] if kind=='upper' else h[-1]) if len(h) else 125.5)
   k=kind+str(si);err[k]=float(dev(res,v0));eye[k]=res
 # visible jaw edge tested with minimum anterior depth to exclude neck
 h=np.arange(164,212,.5);r=np.array(a["jaw"]);v0=np.interp(h,r[:,1],r[:,0])
 for si in (1,-1):
  def bound(y):
   a,b=0,65
   for _ in range(10):
    m=(a+b)/2
    if hit(m*si,y)>44:a=m
    else:b=m
   return a
  res=[bound(y) for y in h];err['jaw'+str(si)]=float(dev(res,v0));eye['jaw'+str(si)]=res
 err['profile']=float(dev(prof,tar))
 ids=np.array([int(k) for k in cons['controls']]);anchors=np.array(list(cons['controls'].values()))
 err['anchors']=float(dev(p[ids],anchors))
 loss=sum((val/cons['soft_tolerance_px'].get(k,4 if 'jaw' in k else 1.5))**2 for k,val in err.items())
 return dict(loss=loss,rmse=err,profile=prof.tolist(),traces=eye,anchors=p[ids].tolist(),bbox=[p.min(0).tolist(),p.max(0).tolist()])
if __name__=='__main__':
 reset();score={};a=np.load('work/trials.npz')
 for k in a:
  o=face(a[k]);score[k]=test(o);print(k,score[k]['loss'],score[k]['rmse'],flush=True);bpy.data.objects.remove(o,do_unlink=True)
 json.dump(score,open('work/scores.json','w'))
