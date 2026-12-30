"""Moonlight. Hair guide profiles are (millimetres right, posterior, below v=0).
The two sides are separated at a narrow sculptable scalp strip. Underlocks are
continuous meshes for portability. The fine fibres use Blender hair geometry.
"""
import bpy, numpy as np, math
from math import sin,cos,pi
from mathutils import Vector
SEED=4127096

# Crown, ear to nape. First control in every guide sits on the root surface.
BACK=[
[(1,-55,33),(15,-47,25),(37,-34,34),(59,-21,58),(70,-10,91),(75,5,123),(75,6,160),(67,3,190),(56,-4,207),(40,-21,221)],
[(1,-50,30),(17,-40,22),(42,-29,30),(63,-14,55),(76,-2,89),(81,12,123),(83,14,162),(76,11,194),(62,3,211),(45,-12,225)],
[(1,-43,26),(21,-32,18),(48,-20,30),(66,-4,53),(78,10,88),(86,23,125),(87,28,161),(80,25,193),(66,15,213),(47,-2,226)],
[(1,-33,23),(21,-23,15),(49,-12,28),(68,6,55),(80,22,89),(87,36,129),(89,41,160),(82,37,190),(72,29,208),(52,10,226)],
[(1,-24,21),(23,-13,14),(45,0,25),(65,19,51),(76,36,89),(82,49,128),(82,54,164),(76,50,193),(64,42,212),(48,25,228)],
[(1,-14,20),(22,-3,14),(43,14,24),(60,32,50),(68,48,86),(74,62,126),(74,67,167),(69,63,195),(59,54,214),(43,38,228)],
[(1,-8,20),(20,5,14),(36,24,22),(50,44,47),(58,60,83),(62,72,126),(63,76,167),(59,73,195),(51,65,214),(37,49,229)],
[(1,-2,21),(16,15,15),(28,35,24),(39,54,47),(45,68,83),(47,79,126),(48,83,167),(44,80,195),(38,73,215),(29,57,229)],
[(1,3,21),(12,23,17),(20,43,28),(26,60,52),(31,74,86),(33,83,127),(33,88,167),(30,85,195),(25,78,216),(18,62,230)],
[(1,7,22),(7,27,18),(11,48,30),(14,66,55),(16,78,87),(17,86,127),(17,90,167),(15,88,195),(12,81,216),(8,65,231)],
[(1,11,22),(1,30,20),(1,51,32),(1,68,56),(1,79,87),(1,87,127),(1,91,167),(1,89,195),(1,82,216),(1,67,231)]]
# Smooth tucked fan under the pins.
TUCK=[
[(1,-79,50),(13,-82,52),(31,-81,67),(47,-72,88),(57,-58,106),(63,-45,122),(67,-33,129),(69,-21,129),(68,-9,122)],
[(1,-77,47),(14,-81,47),(32,-81,60),(49,-72,83),(60,-58,104),(66,-45,116),(69,-31,121),(70,-18,121),(68,-5,117)],
[(1,-73,44),(15,-78,41),(35,-78,52),(52,-69,74),(63,-56,96),(70,-41,108),(72,-26,114),(72,-12,116),(70,0,120)],
[(1,-69,41),(15,-75,36),(36,-72,45),(52,-64,64),(64,-52,85),(72,-36,101),(74,-21,111),(74,-7,118),(70,7,132)],
[(1,-64,38),(15,-68,31),(35,-65,39),(51,-57,56),(64,-44,77),(72,-29,94),(76,-15,108),(76,0,122),(72,12,143)],
[(1,-58,34),(15,-61,28),(34,-57,34),(50,-49,49),(63,-36,70),(72,-22,89),(75,-7,108),(76,4,129),(73,14,151)],
[(1,-51,30),(16,-52,24),(34,-49,30),(49,-40,43),(62,-28,63),(71,-15,85),(75,-1,107),(76,9,132),(72,16,154)],
[(1,-46,27),(17,-44,21),(35,-40,28),(49,-31,41),(62,-20,63),(72,-7,85),(75,5,109),(77,14,132),(73,21,155)]]
VEIL=[
[(1,-79,50),(12,-88,51),(23,-93,65),(32,-94,84),(41,-87,104),(51,-70,127),(57,-53,142),(60,-42,153)],
[(1,-76,46),(13,-87,48),(25,-91,60),(36,-88,81),(47,-78,107),(55,-63,125),(60,-46,141),(61,-37,155)],
[(1,-73,44),(14,-84,44),(28,-87,56),(40,-84,79),(51,-72,103),(59,-55,124),(64,-41,145),(63,-35,169)],
[(1,-69,41),(15,-82,41),(31,-83,54),(43,-79,75),(55,-67,100),(62,-49,123),(65,-36,146),(64,-29,168)]]
WISP=[
[(1,-70,42),(19,-74,48),(34,-72,61),(49,-63,83),(58,-52,105),(63,-44,125),(65,-37,147),(65,-35,172),(61,-42,196)],
[(1,-64,38),(19,-68,42),(37,-66,55),(52,-55,81),(62,-44,103),(66,-37,122),(68,-33,144),(67,-32,162),(65,-32,180)],
[(1,-58,34),(19,-63,39),(40,-60,52),(55,-50,78),(63,-38,100),(67,-33,119),(69,-29,140),(68,-28,157),(68,-26,174)]]
# These are independent lightweight fringe groups, with a translucent opening.
BANGS=[
[-20,-15,-13,-14,-15,116,-101],[-17,-14,-14,-13,-11,115,-105],
[-12,-9,-6,-6,-8,111,-102],[-6,-4,-1,0,-4,115,-108],
[-3,1,3,3,-2,118,-111],[2,5,7,6,1,117,-109],
[7,9,11,10,7,116,-105],[10,14,16,16,13,115,-110],
[13,16,18,17,12,117,-107],[17,19,21,20,18,113,-104]]

def normalize(v):
    return v / np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-8)

def cr(data,t):
    x=np.asarray(data)
    n=len(x)-1
    ti=np.asarray(t)*n
    i=np.clip(np.floor(ti).astype(int),0,n-1)
    a=x[np.maximum(i-1,0)]; b=x[i]; c=x[i+1]; d=x[np.minimum(i+2,n)]
    s=(ti-i).reshape(i.shape+(1,)*(x.ndim-1))
    return b+.5*s*(c-a+s*(2*a-5*b+4*c-d+s*(3*(b-c)+d-a)))

def mat(name,rgb,rough=.4,metallic=0,spec=.22):
    m=bpy.data.materials.new(name)
    m.use_nodes=True; m.diffuse_color=(*rgb,1)
    n=m.node_tree.nodes.get("Principled BSDF")
    n.inputs['Base Color'].default_value=m.diffuse_color
    n.inputs['Roughness'].default_value=m.roughness=rough
    n.inputs['Metallic'].default_value=m.metallic=metallic
    n.inputs['Specular IOR Level'].default_value=spec
    return m

def coords(points):
    return (np.asarray(points)*[1,1,-1]+[0,0,1516])*.001

def mesh_obj(name,pts,fs,materials,ids=None):
    me=bpy.data.meshes.new(name)
    me.from_pydata(coords(pts).reshape(-1,3).tolist(),[],fs)
    for m in materials: me.materials.append(m)
    me.polygons.foreach_set("use_smooth",np.ones(len(fs),bool))
    if ids is not None: me.polygons.foreach_set("material_index",np.asarray(ids,dtype=np.int32))
    me.update()
    ob=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(ob)
    return ob

def sweep(name,p,wide,deep,materials,labels,k=8,flip=False):
    # A continuous oval shell for every lock, including sealed tips.
    n,m=p.shape[:2]
    a=(np.arange(k)*2*pi/k)[None,None,:,None]
    xyz=p[:,:,None,:]+wide[:,:,None,:]*np.cos(a)+deep[:,:,None,:]*np.sin(a)
    idx=np.arange(n*m*k).reshape(n,m,k)
    roll=np.roll(idx,-1,axis=2)
    fs=np.stack((idx[:,:-1],roll[:,:-1],roll[:,1:],idx[:,1:]),-1).reshape(-1,4).tolist()
    fs+=idx[:,0,::-1].tolist()+idx[:,-1].tolist()
    if flip: fs=[x[::-1] for x in fs]
    ob=mesh_obj(name,xyz,fs,materials,np.r_[np.repeat(labels,(m-1)*k),labels,labels])
    return ob

def rootsurf(m):
    ys=np.arange(-82,28)
    xs=np.arange(-5,6)
    yy,xx=np.meshgrid(ys,xs)
    v=np.interp(yy,[-91,-80,-70,-60,-50,-40,-30,-20,-10,0,10,20,37],[67,50,42,35,30,25,22,20,19,19,21,24,30])
    # Ultrafine attachment patch follows the central crown.
    pp=np.stack((xx,yy,v+.045*xx**2),-1)
    nx,ny=v.shape
    idx=np.arange(nx*ny).reshape(v.shape)
    fs=np.stack([idx[:-1,:-1],idx[1:,:-1],idx[1:,1:],idx[:-1,1:]],-1).reshape(-1,4)
    ob=mesh_obj("发根 · Crown parting",pp,fs.tolist(),[m]);ob.add_rest_position_attribute=True
    uv=ob.data.uv_layers.new(name="RootUV")
    uv.data.foreach_set('uv',np.stack((fs//ny/(nx-1),fs%ny/(ny-1)),-1).reshape(-1).astype('f'))
    def find_roots(x,y):
        u=np.clip(x-xs[0],.001,nx-1.001); w=np.clip(y-ys[0],.001,ny-1.001)
        i=u.astype(int); j=w.astype(int)
        b=u-i;c=w-j
        pos=pp[i,j]+(pp[i+1,j]-pp[i,j])*b[:,None]+(pp[i,j+1]-pp[i,j])*c[:,None]
        return pos,np.stack((u/(nx-1),w/(ny-1)),-1),i*(ny-1)+j
    return ob,find_roots

def strands(name,p,r,uvs,ids,labels,mats,emit,node):
    n,k=p.shape[:2]
    cu=bpy.data.hair_curves.new(name)
    ob=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(ob)
    ob.parent=emit
    cu.add_curves([k]*n)
    cu.surface=emit;cu.surface_uv_map="RootUV"
    cu.set_types(type="CATMULL_ROM")
    cu.position_data.foreach_set("vector",coords(p).reshape(-1).astype('f'))
    for m in mats:cu.materials.append(m)
    cu.attributes.new("radius",'FLOAT','POINT').data.foreach_set('value',r.ravel().astype('f'))
    cu.attributes.new("surface_uv_coordinate",'FLOAT2','CURVE').data.foreach_set('vector',uvs.ravel().astype('f'))
    for key,data in [('material_index',labels),('follicle',ids),('id',np.arange(n))]:
        cu.attributes.new(key,'INT','CURVE').data.foreach_set('value',data.astype('i'))
    ob['seed']=SEED; ob['guide']=name
    mod=ob.modifiers.new("Follow scalp • UV","NODES");mod.node_group=node
    return ob

class Clearance:
    """Resolve an entire ring before individual loose filaments."""
    def __init__(self,skull):
        from mathutils.bvhtree import BVHTree
        bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        q=skull.evaluated_get(dg)
        points=[q.matrix_world@v.co for v in q.data.vertices]
        self.tree=BVHTree.FromPolygons(points,[p.vertices[:] for p in q.data.polygons])
    def push(self,p,W,N,wide,deep):
        n,k=p.shape[:2]
        extra=0.6+np.minimum(wide,1.85)
        extra[:,:2]=.025
        for step in range(5):
            move=np.zeros_like(p)
            for i in range(n):
                for j,x in enumerate(coords(p[i])):
                    co=Vector(x);q,no,_,d=self.tree.find_nearest(co)
                    dot=(co-q).dot(no)
                    h=np.array([no[0],no[1],-no[2]])
                    depth=np.hypot((W[i,j]@h)*wide[i,j,0],(N[i,j]@h)*deep[i,j,0])
                    shift=depth+extra[i,j,0]-1000*dot
                    if shift>.0001:move[i,j]=h*shift
            move[:,0]=0
            if abs(move).max()<.001:break
            smoothed=np.pad(move,((0,0),(1,1),(0,0)),mode='edge')
            move=.58*move+.33*(smoothed[:,:-2]+smoothed[:,2:])
            move[:,0]=0
            p+=move
        return p
    def resolve(self,p,margin=.1):
        # Localised final pass on follicles adjacent to skin, in mm.
        flat=p.reshape(-1,3)
        x,y,z=flat.T
        i=np.flatnonzero((abs(x)<82)&(y<75)&(z>22)&((z<166)|(abs(x)<65)))
        region=coords(flat[i])
        for idx,row in zip(i,region):
            co=Vector(row)
            q,no,_,d=self.tree.find_nearest(co,.009)
            if no is None:continue
            shift=margin-1000*(co-q).dot(no)
            if shift>0:flat[idx]+=(shift*no.x,shift*no.y,-shift*no.z)
        return p

def build(head=None):
    if head is None:head=next((o for o in bpy.context.scene.objects if o.type=='MESH' and len(o.data.vertices)==3242),None)
    collision=Clearance(head) if head is not None else None
    rng=np.random.default_rng(SEED)
    black=[mat('墨 · %02d'%i,(v*.99,v*.85,v*.91),.48+i*.012,spec=.16+i*.012) for i,v in enumerate([.0065,.009,.011,.014,.018])]
    strands_mat=[mat('丝 · %02d'%i,(v,v*.86,v*.93),.46,spec=.15) for i,v in enumerate([.004,.007,.011,.019,.031])]
    skin=mat("发际 · Root",(.095,.061,.042),.6)
    emit,froot=rootsurf(skin)
    node=bpy.data.node_groups.new('Hair | Follicles','GeometryNodeTree')
    node.interface.new_socket(name="Geometry",in_out='INPUT',socket_type='NodeSocketGeometry')
    node.interface.new_socket(name="Geometry",in_out='OUTPUT',socket_type='NodeSocketGeometry')
    inp=node.nodes.new("NodeGroupInput"); inp.location=(-240,0)
    out=node.nodes.new("NodeGroupOutput");out.location=(260,0)
    deform=node.nodes.new("GeometryNodeDeformCurvesOnSurface")
    node.links.new(inp.outputs[0],deform.inputs[0]);node.links.new(deform.outputs[0],out.inputs[0])
    def lock(name,s,guide,n,w,d,qty,amount=1,layer=0,feather=False):
        k=37 if guide is BACK else 26
        t=np.linspace(0,1,k);T=t[None,:,None]
        grid=(np.arange(n)+.5+rng.uniform(-.14,.14,n))/n
        if guide is BANGS:
            pts=[]
            for a,b,c,e,f,end,fy in guide:
                pts.append([(a*.1,-70,42),(a*.34,-84,49),(a*.57,-96,60),(a*.7,-104,74),(b,fy-2,87),(c,fy-3,100),(e,fy-2,109),(f,fy+2,end)])
            p=np.stack([cr(x,t) for x in pts])
            W=np.zeros_like(p);W[:,:,0]=1
        else:
            def sample(u):
                return np.stack([cr(x,t) for x in cr(guide,u)])*[s,1,1]
            p=sample(grid)
            W=sample(grid+.001)-sample(grid-.001)
        def rand(sig):return rng.normal(0,sig,(n,1,1))
        if s==-1:
            p[:,:,0]-=1.7*T[:,:,0]
            if guide is TUCK or guide is BACK:p[:,:,1]-=9*np.exp(-grid[:,None]*5)*T[:,:,0]**2
            if guide is VEIL:
                p[:,:,1]-=6*T[:,:,0]
                p[:,:,2]+=22*T[:,:,0]**3
            p[:,:,2]+=1.1*T[:,:,0]
        if guide is TUCK:
            p[:,:,2]-=11*np.exp(-((p[:,:,1]+7)/13)**2-((p[:,:,2]-126)/20)**2)
            p[:,:,1]+=5*np.exp(-((p[:,:,1]-3)/15)**2-((p[:,:,2]-135)/27)**2)
        if guide is TUCK or guide is VEIL:
            p[:,:,0]-=s*5.4*np.exp(-((p[:,:,1]+49)/25)**2-((p[:,:,2]-84)/23)**2)
        if guide is BACK:
            p[:,:,2]+=-(4.6+2*np.exp(-grid[:,None]*6))*T[:,:,0]**3
            p[:,:,2]-=1.4*np.exp(-((p[:,:,0]-s*16)/26)**2-((p[:,:,2]-15)/9)**2)
            p[:,:,0]*=.957+.031*np.minimum(T[:,:,0]**1.6*1.7,1)
            p[:,:,1]-=7.6*np.clip((p[:,:,1]-23)/52,0,1)
            p[:,:,2]+=4.1*np.clip((p[:,:,1]-15)/45,0,1)*np.maximum(0,1-p[:,:,2]/80)
        if guide is VEIL:
            p[:,:,1]+=2*T[:,:,0]
            p[:,:,2]+=6*T[:,:,0]**3
        if guide is BANGS:
            p[:,:,1]+=np.sin(t*pi)*.35 + np.minimum(3.4,6*t)
            p[:,:,2]+=np.maximum(t-.63,0)**2*12
            # Centre the fan and relax excess recoil before the ends.
            ax=np.array([row[2] for row in BANGS])[:,None]
            p[:,:,0]=.49*p[:,:,0]*(1.32-.20*t)+.51*ax*np.minimum(.08+t*2.75,1.)
            p[:,:,0]-=1.65*np.minimum(t*3,1.)
            p[:,:,0]+=1.75*np.sin(t[None,:]*6.5+np.arange(n)[:,None]*.32)*t + 1.35*np.sin(t[None,:]*4.7+np.arange(n)[:,None]*1.61)*t
        else:
            p[:,:,0]*=1-.26*np.exp(-17*T[:,:,0])
        root0,_,_=froot(p[:,0,0]+rng.normal(0,.36,n),p[:,0,1]+rng.normal(0,1.05,n))
        p+=(root0[:,None,:]-p[:,:1,:])*np.exp(-13*T)
        U=normalize(np.gradient(p,axis=1))
        W=normalize(W-U*np.sum(W*U,axis=-1,keepdims=True))
        # Consistent outward normal frame for each clump of hair.
        N=normalize(np.cross(W,U))
        probe=p-[0,-4,109]
        sign=np.sign((probe*N).sum(axis=(1,2),keepdims=True))
        N*=sign; W*=sign
        wave=np.sin(T*6+rand(2))*np.sin(pi*T)
        if layer:
            amount=.65
            p-=(1-np.exp(-T*4))*N*layer
            p[:,:,2]-=layer*.42*T[:,:,0]**3
        p+=amount*((wave*.72+rand(.59)*np.sin(T*pi*.85))*N+wave*W*.85)
        p+=(rand(1.1)*N+rand(1.12)*W)*T**4
        p[:,:,2:3]+=T**4*rand(1.4 if not feather else 3.2)
        curve=(.18+.82*np.clip(T*9,0,1))*np.maximum(.025,1-T**(2.25 if feather else 16))
        width=w*curve*(1+rand(.09))
        thick=d*curve*(1+rand(.15))
        if guide is BACK:
            # Width follows the dorsal arc, but does not pinch at its centre.
            width*=.72+.34*np.sin(T*pi*.95)
        if guide is BANGS:
            width*=1.21-.58*T
        if collision:
            p=collision.push(p,W,N,width,thick)
        M=rng.choice(5,n,p=[.14,.29,.34,.16,.07])
        core=sweep(name+' · 束',p,W*width,N*thick,black,M,8,False)
        core.parent=emit
        # Fibre microvariation, breaking silhouette at the free tips.
        m=n*qty
        def rep(v):return np.repeat(v,qty,0)
        def noise(sig):return rng.normal(0,sig,(m,1,1))
        phi=rng.uniform(-1.34,1.34,(m,1,1))
        loose=rng.random((m,1,1))<.085
        scatter=(.43+1.3*loose)*amount
        a=.38*noise(1)*np.sin(pi*T*3+noise(2))*np.sin(pi*T)
        b=.39*noise(1)*np.sin(pi*T*4+noise(2))*np.sin(pi*T)
        dx=np.sin(phi)*rep(width)*1.06+scatter*(a+noise(.9)*T**2)
        dy=np.cos(phi)*rep(thick)*1.04+scatter*(b+noise(.65)*T)+loose*(.56+abs(noise(1.24)))*np.sin(T*pi*.8)
        if guide is BANGS or guide is WISP or guide is VEIL:
            dx+=noise(1.56 if guide is BANGS else 1.14)*(.55*np.sin(pi*T)+.51*T)
            dy+=noise(.68)*(.64*np.sin(pi*T)+.8*T)
        pts=rep(p)+rep(W)*dx+rep(N)*dy
        pts[:,:,2:3]+=noise(2.9)*T**4
        root,uv,fi=froot(pts[:,0,0]+rng.normal(0,.54,m),pts[:,0,1]+rng.normal(0,.97,m))
        pts+=(root[:,None]-pts[:,:1])*np.exp(-16*T)
        if collision:
            pts=collision.resolve(pts,.59)
            pts[:,0,:]=root
        if guide is VEIL or guide is BANGS or guide is WISP:
            # A sampling of real follicles is also retained in mesh-only viewers.
            ribbon=pts[::max(1,qty//2)]
            direction=normalize(np.gradient(ribbon,axis=1))
            side=normalize(np.cross(direction,[0,1,0]))
            depth=normalize(np.cross(side,direction))
            taper=(.147 if guide is not WISP else .097)*(.03+.97*(1-T**3))
            subset=sweep(name+' · 轻丝',ribbon,side*taper,depth*taper,black,np.arange(len(ribbon))%4,5)
            subset.parent=emit
        radius=rng.uniform(.000036,.000079,(m,1))*(1-.97*t[None,:]**5)
        strands(name+' · 丝',pts,radius,uv,fi,rng.choice(5,m,p=[.26,.29,.27,.13,.05]),strands_mat,emit,node)
    for s,side in ((1,'L'),(-1,'R')):
        lock("内层 "+side,s,BACK,24,5.8,5,14,layer=11)
        lock("后发 "+side,s,BACK,48,2.65,2.24,69)
        lock("别耳 "+side,s,TUCK,26,2.61,1.51,57)
        lock("侧分 "+side,s,VEIL,13,1.02,.67,41,feather=True)
        lock("耳鬓 "+side,s,WISP,8,.47,.31,17,feather=True)
    lock('薄刘海',1,BANGS,len(BANGS),.27,.17,27,feather=True,amount=.57)
    pins(emit)
    bpy.context.view_layer.update()

def pins(parent):
    from mathutils.bvhtree import BVHTree
    gold=mat("发夹 · Champagne",(0.84,0.585,0.27),.24,.71,.45)
    bronze=mat("发夹 · Lower leaf",(.19,.104,.032),.41,.61,.41)
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    trees=[BVHTree.FromObject(ob,dg) for ob in parent.children if ob.type=="MESH" and ('后发 L' in ob.name or '别耳 L' in ob.name or '侧分 L' in ob.name)]
    for i,(start,end) in enumerate([((-57,85),(-20,71)),((-49,96),(-14,83))]):
        t=np.linspace(0,1,29)
        y,v=((1-t[:,None])*start+t[:,None]*end).T
        obs=[]
        for a,b in zip(y,v):
            origins=Vector((.148,a*.001,(1516-b)*.001))
            xs=[tree.ray_cast(origins,(-1.,0.,0.))[0] for tree in trees]
            obs.append(1000*max([pt.x for pt in xs if pt]+[.051]))
        xfit=np.polyval(np.polyfit(t,obs,2),t)
        xfit+=np.max(obs-xfit)+.66
        print('HAIR clip',i,xfit[[0,-1]].round(1))
        p=np.stack((xfit,y,v),axis=-1)[None]
        U=normalize(np.gradient(p,axis=1))
        N=np.repeat(np.array([[[1.,-.27,-.3]]]),len(t),axis=1)
        W=normalize(np.cross(U,N))
        N=normalize(np.cross(W,U))
        for j,(dod,w,d) in enumerate([(-1.87,1.04,.53),(.0,1.3,.61)]):
            f=np.ones_like(t)[None,:,None];f[:,0]=f[:,-1]=.71
            pin=sweep('月光 · '+str(i+1)+' · '+('底片' if j==0 else '嵌金'),p+N*dod,W*f*w,N*f*d,[bronze,gold],np.array([j]),12)
            pin.parent=parent
