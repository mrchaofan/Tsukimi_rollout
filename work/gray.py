import sys,os
sys.path.insert(0,os.path.abspath("work"))
from studio import *
s.cycles.samples=3;s.cycles.max_bounces=2;s.cycles.adaptive_threshold=.09
gray=mat("釉灰",(.41,.392,.366),.59);s.view_layers[0].material_override=gray
assert np.max(abs(getq(next(o for o in s.objects if '面容' in o.name))-np.load('work/before.npy')))<.0005
hairgroup=next(c for c in s.collection.children if c.name.startswith("02"))
for group in ('A','B','C'):
 for o in hairgroup.objects:o.hide_render=group!='C'
 for o in s.objects:
  if '眉' in o.name or '睫' in o.name:o.hide_render=group=='A'
 for a in ([0,36,-36,90,-90,180,360] if group=='C' else [0,36,-36,90,-90]):
  tilt=89.98 if a==360 else 0
  camera(a,(0,-.008,1.385),.268,.268,420 if a in [0,36,90] else 302,tilt)
  savepng('work/gray'+group+str(a))
