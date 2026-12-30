import os,sys,json,numpy as np
sys.path.insert(0,os.path.abspath("work"));from studio import *
sys.path.insert(0,os.path.abspath("work"))
from measure import test
reset();score={};a=np.load('work/trials.npz')
def candidate(q,name):
 o=face(q);r=test(o);bpy.data.objects.remove(o,do_unlink=True);score[name]=r;print(name,round(r['loss'],4),np.array(list(r['rmse'].values())).round(2),flush=True)
 return r['loss']
for k in a:candidate(a[k],k)
best=min(score,key=lambda k:score[k]['loss']);q=a[best].copy()
p=np.load('work/prior.npy')
def shift(q,amt,j):
 q=q.copy();x,d,v=q.T;x=np.abs(x)
 def g(x,y,z,w):return np.exp(-((x-y)/z)**2)*w
 if j==0:q[:,0]+=amt*np.sign(q[:,0])*g(v,193,20,1)*g(x,36,24,1)*g(d,53,34,1)
 if j==1:q[:,1]+=amt*g(v,156,6,1)*g(x,0,7,1)*g(d,117,8,1)
 if j==2:q[:,2]+=amt*g(v,130,3,1)*g(x,28,8,1)*g(d,91,7,1)
 if j==3:q[:,0]+=amt*np.sign(q[:,0])*g(v,207,9,1)*g(x,20,12,1)*g(d,65,24,1)
 return q
for j,step in enumerate([1.2,1,.3,1.3]):
 trials={}
 for amt in [step,-step,step/2,-step/2]:
  n='t%d:%g'%(j,amt);r=shift(q,amt,j);trials[n]=r;candidate(r,n)
 win=min(score,key=lambda k:score[k]['loss'])
 if win in trials:q=trials[win];best=win
 print('accepted best',best)
json.dump(dict(scores=score,selection=best),open('work/data.json','w'))
np.save('work/chosen.npy',q)
