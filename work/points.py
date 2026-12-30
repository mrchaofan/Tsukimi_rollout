import numpy as np,sys
p=np.load('work/prior.npy');e=np.load('work/base.npz')['e']
for n in sys.argv[1:]:
 i=int(n);j=np.where((e==i).any(1))[0];print(i,*p[i].round(1),' '.join(str(k) for k in e[j].flatten() if k!=i))
