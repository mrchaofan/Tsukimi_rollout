exec(open('uniform_check.py').read().split('for i,o in enumerate(objects):')[0])
from mathutils import Vector
def hit(tree,x,v):
 p=tree.ray_cast(Vector((x*.001,.25,(1516-v)*.001)),Vector((0,-1,0)))[0]
 return round(1000*p.y,1) if p else None
for k,o in enumerate(objects):print(k,o.name)
for v in range(280,361,5):
 print(v,end=' | ')
 for x in range(15,106,10):
    b=hit(trees[0],x,v);r=hit(trees[12],x,v);c=hit(trees[7],x,v)
    if r:print(x,b,r,c,end=' // ')
 print()
print('CONTACT')
for v in range(475,741,5):
 def axcast(tree,dy=1):
    coords=[tree.ray_cast(Vector((.27 if dy<0 else .00,y*.001,(1516-v)*.001)),Vector((dy,0,0)))[0] for y in range(-15,50,2)]
    return [p.x*1000 for p in coords if p]
 h=max([x for i in (0,1) for x in axcast(trees[i],-1)] or [0]);av=min([x for i in (5,6) for x in axcast(trees[i])] or [0])
 print(v,round(h,1),round(av,1),round(av-h,2))
