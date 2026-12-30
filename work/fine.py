import sys,os
sys.path[:0]=[os.getcwd(),os.path.abspath("work")]
from studio import *
from contact import tests
from measure import test
from portrait import eyes
reset();eyes()
ans={};best=1e4
q0=np.load('work/final.npy')
for k in [0,.18,.34,.48,.56]:
 q=q0.copy()
 x,d,v=q.T
 a=np.abs(x)
 center=183.95-.27*np.exp(-((a-6)/4)**2)-.27*a/18
 t=np.exp(-((v-center)/3.0)**2)*np.exp(-(a/18)**6)*np.clip((d-88)/6,0,1)
 v[:]-=k*(v-center)*t
 # soft retraction at lip edges toward the oral fissure 
 o=face(q);r=test(o);hard=tests(o);ans[str(k)]={'metric':r,'geo':hard}
 score=r['loss']+.13*(.44-k)**2
 print(k,score,hard)
 if not sum(hard.values()) and score<best:best=score;np.save('work/release.npy',q);print('provisional',k)
 bpy.data.objects.remove(o,do_unlink=True)
json.dump(ans,open('work/lips.json','w'))
