import sys,os
sys.path.insert(0,os.path.abspath("work"))
from studio import *
assert np.max(abs(getq(next(o for o in s.objects if '面容' in o.name))-np.load('work/before.npy')))<.0005
s.cycles.samples=18
s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.045
s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2
s.render.film_transparent=True;s.render.resolution_percentage=100
for a in [0,90,180]:
 camera(a,(0,0,.748),.68,1.536,1920);savepng('work/render%d'%a)
s.cycles.samples=22
for a in [36]:
 camera(a,(0,-.005,1.296),.412,.46,1260);savepng('work/detail%d'%a)
s.cycles.samples=9
for a in [0,90]:
 camera(a,(0,-.008,1.385),.268,.268,630);savepng('work/detail%d'%a)
