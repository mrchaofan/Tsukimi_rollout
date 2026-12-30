"""Lower limbs, knit stockings, penny loafers, relaxed hands. Distances in photo-mm."""
import bpy, bmesh
import numpy as np
from math import sin,cos,sqrt,atan2,pi,tau,exp,floor
from mathutils import Vector
from mathutils.geometry import interpolate_bezier
def mat(name,color,rough=.5,grain=0,coat=0):
    m=bpy.data.materials.get(name)
    if m:return m
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*color,1)
    m.roughness=rough
    tree=m.node_tree; bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=rough
    if coat:
        bs.inputs['Coat Weight'].default_value=coat
        bs.inputs['Coat Roughness'].default_value=rough*.85
    if grain:
        uv=tree.nodes.new("ShaderNodeTexCoord"); uv.location=(-860,-100)
        noise=tree.nodes.new("ShaderNodeTexNoise"); noise.location=(-620,-90)
        noise.inputs["Scale"].default_value=grain
        noise.inputs["Detail"].default_value=2
        bump=tree.nodes.new("ShaderNodeBump"); bump.location=(-310,-40)
        bump.inputs["Strength"].default_value=.26
        bump.inputs["Distance"].default_value=.00013
        tree.links.new(uv.outputs["Object"],noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"],bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"],bs.inputs["Normal"])
    return m
def mesh(name,pts,faces,m,sub=0,solid=0):
    me=bpy.data.meshes.new(name)
    me.from_pydata([(s*x*.001, y*.001, 1.516-.001*v) for x,y,v in pts],[],faces)
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    me.update()
    for p in me.polygons:p.use_smooth=True
    ob=bpy.data.objects.new(name+' · '+('R' if s<0 else 'L'),me)
    coll.objects.link(ob)
    me.materials.append(m)
    if sub:
        mod=ob.modifiers.new("Catmull–Clark","SUBSURF");mod.levels=sub;mod.render_levels=sub
    if solid:
        mod=ob.modifiers.new("Thickness","SOLIDIFY");mod.thickness=abs(solid)*.001;mod.offset=0
    return ob
def grid(name,rows,m,sub=0,wrap=True,cap=True,solid=0):
    n=len(rows[0]); r=len(rows)
    faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(r-1) for i in range(n if wrap else n-1)]
    if cap:faces.extend([tuple(range(n-1,-1,-1)),tuple(range((r-1)*n,r*n))])
    return mesh(name,[p for row in rows for p in row],faces,m,sub,solid)
def paths(name,lines,rad,m,closed=False,n=6):
    pts=[]; faces=[]
    for line in lines:
        a=np.array(line,dtype=float)
        t=np.roll(a,-1,0)-np.roll(a,1,0)
        if not closed:t[0]=a[1]-a[0];t[-1]=a[-1]-a[-2]
        t/=np.linalg.norm(t,axis=1)[:,None]
        v=np.cross(t[0],[0,0,1] if abs(t[0][2])<.99 else [1,0,0])
        base=len(pts)
        for i,ax in enumerate(t):
            v=v-ax*np.dot(v,ax);v=v/np.linalg.norm(v);u=np.cross(v,ax)
            pts.extend([a[i]+(v*cos(ang)+u*sin(ang))*rad for ang in angles(n)])
        for i in range(len(line) if closed else len(line)-1):
            i1=base+i*n; i2=base+(i+1)%len(line)*n
            faces.extend([(i1+j,i1+(j+1)%n,i2+(j+1)%n,i2+j) for j in range(n)])
        if not closed:
            faces.append(tuple(range(base,base+n)))
            faces.append(tuple(range(base+n*len(line)-1,base+n*(len(line)-1)-1,-1)))
    return mesh(name,pts,faces,m)
def angles(n):return [tau*i/n for i in range(n)]
def cat(c,q,wrap=False):
    n=len(c)
    if not wrap:q=min(n-1,max(0,q))
    i=floor(q);t=q-i
    a,b,d,e=[np.array(c[k%n if wrap else max(0,min(n-1,k))]) for k in (i-1,i,i+1,i+2)]
    return b+.5*t*(d-a+t*(2*a-5*b+4*d-e+t*(3*(b-d)+e-a)))
def smooth(c,res=4,wrap=False):
    return [cat(c,i/res,wrap) for i in range(len(c)*res if wrap else (len(c)-1)*res+1)]
def ga(x,w):return exp(-(x/w)**2)
def leg():
    rows=[]
    # v, mediolateral and depth centers, radii
    for v,x,y,rx,ry in [(700,65,14,47,52),(748,70,14,63,71),(782,71,14,68,74),(804,72,14,70,75),
       (831,73,14,70,74),(866,72,12,64,69),(913,67,9,56,61),(953,61,7,50,54),
       (978,59,5,49,50),(990,58,5,48.5,49),(1001,58,4,48.5,48),(1013,57.5,1,47,47),
       (1025,58,-2,45,46),(1034,58,-3,43.5,46),(1045,59,-6,43,45),(1055,61,-10,42,45),
       (1073,63,-13,43,46),(1095,65,-16,45,47),(1108,65,-17,46,47),(1118,65,-18,45.8,47),(1135,65,-18,44,46),(1155,65,-18,42,45)]:
        row=[]
        for a in angles(48):
            ca,sa=cos(a),sin(a)
            # kneecap, condyles, adductor shelf, popliteal fossa and tendons
            dd=atan2(ca,sa)
            r=((2.5*ga(v-1008,22)-1.35*ga(v-1031,9))*ga(dd,.36)
                +2.5*ga(v-982,31)*ga(dd+.73,.37)
                +1.15*ga(v-1000,20)*ga(dd-1.04,.29)
                -1.65*ga(v-1028,15)*ga(dd+1.12,.4)
                -2.1*ga(v-1022-5*ca,8)*ga(abs(dd)-pi,.42)
                +1.2*ga(v-1016,31)*ga(abs(dd)-2.58,.16)
                +1.2*ga(v-1089,32)*ga(dd+2.46,.55)
                +1.4*ga(v-939,56)*ga(dd-2.2,.48))
            row.append((x+ca*(rx+r),y+sa*(ry+r),v))
        rows.append(row)
    grid('Leg • patella & calf',rows,skin,1)
    # Turned-over cuff, single-piece sock, flared instep tucked under shoe.
    rings=[(1122,65,-18,44,46),(1114,65,-18,45.6,47.4),(1112.7,65,-18,46,48),
       (1112.7,65,-18,47,49),(1113.6,65,-18,47.9,50),(1115,65,-18,48,50.4),
       (1129,65,-19,48.7,51),(1132,65,-19,48.9,51.2),(1133,65,-19,49,51.3),(1134,65,-19,48.6,51),
       (1134.6,65,-19,48,50.2),(1135.3,65,-19,48.3,50.6),(1140,65,-19,48.7,50.7),
       (1153,65,-20,48.5,50.6),(1180,64,-22,46.8,48.3),(1200,63,-22,44.8,45.7),
       (1220,61,-21,42.3,43.3),(1240,60,-20,39.6,41.2),(1260,57,-19,36.5,38.4),
       (1280,54,-18,33.1,36.1),(1300,51,-17,30.4,35.1),(1320,48.8,-16,28.6,34.1),
       (1340,46.5,-15,27.7,33.1),(1360,44,-14,27.3,34.1),(1377,42.5,-12,29.5,35.3),
       (1391,41,-10.9,32.1,38.5),(1401,40.5,-8.3,32.4,41.2),(1412,40,-6.6,31.6,43),
       (1421,40,-5.5,31.8,46.8),(1431,40,-4,32,48),(1441,40,-.1,32,50),
       (1451,40,5,32,51),(1460,40,12,31,55),(1471,40,17,27,57),(1478,40,20,23,59)]
    rows=[]
    for j,(v,x,y,rx,ry) in enumerate(smooth(rings,2)):
        row=[]
        for a in angles(240):
            ca,sa=cos(a),sin(a)
            rib=cos(48*a)
            h=(.26 if v>1135 else .36)*(rib-.32*cos(96*a))
            h+=.04*cos(12*a)
            d=ga(v-1391,17)*(ca*ca)*(1.1-.43*ca)+ga(v-1384,18)*ga(sa+.57,.19)*(.7)-ga(v-1348,65)*ga(sa+.55,.28)*1.3
            h+=d
            vv=v+ga(v-1116,25)*(1.5*ca-.9*sa)+ga(v-1385,21)*3.8*ca
            row.append((x+1.44*ga(v-1440,37)+ca*(rx+h),y+sa*(ry+h),vv))
        rows.append(row)
    grid('Stocking • 48 ribs',rows,knit)
def hand():
    # Blender Studio Human Base Meshes 1.4.1, Hand - Realistic, CC0.
    from pathlib import Path
    with np.load(Path(__file__).with_name('limbs_hand.npz')) as raw:
        xyz=raw['pts']*1000
        faces=[tuple(int(j) for j in f if j>=0) for f in raw['faces']]
    out=[]
    for xx,yy,z in xyz:
        d=-z
        def ramp(lo,hi):
            u=max(0,min(1,(d-lo)/(hi-lo)))
            return u*u*(3-2*u)
        thumb=max(0,min(1,(xx-44)/19))*(1-ramp(115,130))
        dig=0 if xx<-29 else 1 if xx<1.8 else 2 if xx<28 else 3
        u=ramp(102,146)
        cx=[-48,-13,15,49][dig]
        xn=xx-cx
        dx=.091*max(-5,min(100,d))+1.7*ga(d-95,31)-.105*max(0,d-106)-.158*max(0,d-148)
        # distal phalanges taper toward the palm
        dx+=u*[1.5,.3,1,2.5][dig]-.027*max(0,d-189)
        x=181+dx-(.716+.039*u)*yy-.031*xx-7.3*thumb
        y=24+.643*xx+.039*min(95,max(0,d))-thumb*(8+11*ramp(54,112))
        y+=u*([9.1,1.5,-.4,-5.9][dig]+.132*xn)+ramp(149,191)*([1.6,.1,-1.3,-2.7][dig]+.049*xn)
        v=719+.657*d-.080*max(0,d-152)+23.2*thumb*ramp(52,115)
        # wrist narrows beneath the gathered sleeve
        cuff=.68+.32*ramp(-58,-8)
        x=181+(x-181)*cuff+9.9*ramp(84,163)
        y=24+(y-24)*cuff
        # restore pad thickness as fingers flex
        cy=([15.4,5.0,.4,5.7][dig]+max(0,d-154)*[.33,.43,.31,.24][dig])
        x-=(yy-cy)*ramp(132,163)*.12
        v-=(yy-cy)*ramp(132,163)*.33
        out.append((x,y,v))
    ob=mesh('Hand • relaxed',out,faces,skin,2)
    ob.data.materials.append(nail)
    for i,f in enumerate(faces):
        if max(ob.data.polygons[i].vertices)<45:ob.data.polygons[i].material_index=1
    ob['Source']='Hand  - Realistic  /  Blender Studio Human Base Meshes 1.4.1, CC0 • posed and reshaped'
def shoe():
    # y, center, halfwidth, crown height, edge height
    shell=[
    (-63,40,1,96,93),(-62.5,40,9,97,92),(-60,40,18,97,91),(-55,40,26,97,89),
    (-47,40,32.8,96,87),(-38,40,35,95,84),(-28,40,36,92,81),(-15,40,36.5,89,77),
    (-4,40.4,36.6,87,73),(15,40.8,36.9,82,67),(26,41,37,82,63),(37,41.8,37.7,89,58),
    (44,42.2,38.4,92,55),(51,42.7,39.3,87,52),(62,43.2,40,77,49.8),
    (74,44,40.6,68,47),(85,44.6,40.8,61,45),(96,45.2,40.5,57,43),
    (108,45.4,39.4,55.7,42),(121,45.6,37.5,55.3,42),(132,45.8,34,54.9,41),
    (140,45.6,29,53.8,40),(146,45,21,47.4,38),(149.5,44.8,11,40,35),
    (150.5,44.7,1.8,35,33)]
    def hsole(y): return 12+22.5*(1-min(1,max(0,(y-1)/63))**2*(3-2*min(1,max(0,(y-1)/63))))+13*min(1,max(0,(y-96)/62))**2
    dense=np.array(smooth(shell,8))
    def par(y,idx):return np.interp(y,dense[:,0],dense[:,idx])
    def surface(y,r,d=0):
        x=par(y,1);w=par(y,2);top=par(y,3);edge=par(y,4)
        return (x+w*r,y,1516-(edge+(top-edge)*sqrt(max(0,1-r*r))) -d)
    # leather upper; crown follows instep, edge meets stacked leather sole
    rows=[]
    for k,(y,x,w,top,edge) in enumerate(shell):
        b=hsole(y)
        row=[(x+w*r,y,1516-h) for r,h in [(-.84,b-1),(-.95,b-1),(-.975,b+2),(-1.02,b+.27*(edge-b)),(-1.018,b+.68*(edge-b)),(-1.006,b+.91*(edge-b))]]
        row += [(x+w*sin(t*pi/28),y,1516-edge-(top-edge)*cos(t*pi/28)) for t in range(-14,15)]
        row += [(2*x-px,py,pz) for px,py,pz in row[:6][::-1]]
        rows.append(row)
    grid('Loafer • leather upper',rows,oxblood,1)
    # Stacked rubber sole. Horizontal sections use nested curved contours.
    outline=[(40,-64.7),(57,-63),(68,-56),(75,-44),(77.4,-31),(77.8,0),(80,31),(84,56),(87.8,85),(87.2,112),(84,126),(79,138),(70,148),(60,153),(45,154),(28,152),(17,147),(9,137),(4.4,120),(2.6,89),(2.8,64),(2.6,29),(2.5,-6),(2.4,-31),(5,-44),(11,-56),(23,-63)]
    heel=[(40,-64.1),(56,-62),(68,-55),(75,-43),(77,-32),(76,-14),(74,-5),(68,-3),(40,-3),(13,-3),(7,-5),(4,-14),(3,-32),(5,-44),(12,-55),(23,-62)]
    def paired(c):
        a=np.array(smooth(c,16,True))
        a=np.roll(a,-np.argmin(a[:,1]),0)
        m=np.argmax(a[:,1])
        b=a[:m+1]; e=np.vstack((a[0],a[:m-1:-1]))
        n=54
        ys=a[0,1]+(a[m,1]-a[0,1])*(1-np.cos(np.linspace(0,pi,n+1)))/2
        return list(zip(np.r_[np.interp(ys,b[:,1],b[:,0]),np.interp(ys[-2:0:-1],e[:,1],e[:,0])],np.r_[ys,ys[-2:0:-1]]))
    def stack(name,c,cy,L,m,sloped):
        rows=[]
        for sf,h in L:
            row=[]
            for x,y in (paired(c) if sloped else smooth(c,4,True)):
                hh=hsole(y) if sloped else 0
                zz=0
                row.append((40+(x-40)*(1+sf/40),cy+(y-cy)*(1+sf/(110 if sloped else 35)),1516-hh-h+zz))
            rows.append(row)
        if sloped:
            n=len(rows[0]);mid=n//2
            faces=[(a+j,a+(j+1)%n,a+n+(j+1)%n,a+n+j) for a in range(0,n*(len(rows)-1),n) for j in range(n)]
            caps=[(0,1,n-1)]+[(j,j+1,n-j-1,n-j) for j in range(1,mid-1)]+[(mid-1,mid,mid+1)]
            faces.extend(caps)
            faces.extend(tuple(j+(len(rows)-1)*n for j in f) for f in caps)
            ob=mesh(name,[p for row in rows for p in row],faces,m)
            for p in ob.data.polygons:
                if p.index>=n*(len(rows)-1):p.use_smooth=False
        else:
            ob=grid(name,rows,m,0)
            for p in ob.data.polygons:
                if len(p.vertices)>5:p.use_smooth=False
        return ob
    stack('Outsole • bevel',outline,45,[(-2,-12),(-1,-11.95),(-.3,-11.4),(.05,-10.5),(.14,-4.3),(-.1,-3.35),(-1,-3)],sole,True)
    stack('Welt • layered',outline,45,[(-1.4,-3.8),(-.3,-3.6),(0,-3.1),(0,-1.1),(-.45,-.3),(-2.5,.45)],welt,True)
    stack('Heel • grain block',heel,-32,[(-1.6,2),(-.9,2.6),(-.65,5),(-.12,21.3),(0,22.6),(-.2,23.1),(-1.6,23.6)],sole,False)
    stack('Heel • tread',heel,-32,[(-2.4,0),(-1,.09),(-.5,.7),(-.5,2.4),(-1,3),(-2.4,3.5)],sole,False)
    for z in [5.5,17.8,20.8]:
        stack('Heel • embossed line '+str(z),heel,-32,[(-.8,z-.4),(-.15,z-.28),(.01,z),(-.18,z+.26),(-.8,z+.38)],welt,False)
    # Saddle strap and tongue
    def pane(name,rng,fn,m,th=2.6):
        rows=[[fn(k,r) for r in rng] for k in (0,.025,.15,.325,.5,.675,.85,.975,1)]
        if name.endswith('tongue'):
            nr=len(rows); nc=len(rows[0])
            verts=[(x,y,z+t*th) for t in (-.5,.5) for row in rows for x,y,z in row]
            faces=[(i+j,i+j+1,i+j+nc+1,i+j+nc) for a in (0,nc*nr) for i in range(a,a+nc*(nr-1),nc) for j in range(nc-1)]
            ids=[*range(nc),*range(nc*2-1,nc*nr,nc),*range(nc*nr-2,nc*(nr-1)-1,-1),*range(nc*(nr-2),0,-nc)]
            faces.extend((i,j,j+nr*nc,i+nr*nc) for i,j in zip(ids,ids[1:]+ids[:1]))
            return mesh(name,verts,faces,m,1)
        return grid(name,rows,m,1,False,False,th)
    def strap(k,r):
        w=24-4*(1-r*r)
        y=62-11*r*r+(k-.5)*w
        p=surface(y,r,4.8)
        return (p[0]+1.65*r,y,p[2])
    def tongue(k,r):
        y=39+8*abs(r)**4+k*49
        p=surface(y,r*.79,1.65)
        return (p[0],y,p[2]-(1-k)**6*(12-3*r*r))
    rng=[sin(pi*i/54) for i in range(-27,28)]
    pane('Loafer • tongue',rng,tongue,oxblood,3)
    pane('Loafer • saddle',rng,strap,saddle,3.25)
    def pip(fn,k,d):
        return [(x+.78*r,y,z-d) for r in rng for x,y,z in [fn(k,r)]]
    paths('Saddle • edge roll',[pip(strap,.04,.86),pip(strap,.96,.86),pip(tongue,.028,1.25)],.86,oxedge)
    paths('Saddle • penny slot',[[strap(.5,i*.01)[:2]+(strap(.5,i*.01)[2]-1.56,) for i in range(-36,37)]],1.36,shade)
    # hand-sewn vamp apron; teardrop toe.
    rim=[(42,-.867),(63,-.866),(88,-.846),(114,-.84),(128,-.81),(137,-.72),(141,-.51),(142.5,-.25),(143,0),(142.5,.25),(141,.51),(137,.72),(128,.81),(114,.84),(88,.846),(63,.866),(42,.867)]
    apron=[surface(y,r,.54) for y,r in smooth(rim,6)]
    paths('Apron • rolled leather',[apron],1.7,saddle,n=8)
    paths('Apron • shadow cord',[[surface(y,r*.92,.32) for y,r in smooth(rim,6)]],.57,shade)
    # Upper cuff covering rear and both quarters
    c=[(51,-.999),(40,-.982),(16,-.963),(-18,-.948),(-40,-.942),(-53,-.92),(-59,-.808),(-61,-.56),(-62,0),(-61,.56),(-59,.808),(-53,.92),(-40,.942),(-18,.948),(16,.963),(40,.982),(51,.999)]
    crest=[surface(y,r,.33) for y,r in smooth(c,6)]
    paths('Quarter • topline',[crest],1.76,saddle,n=8)
    paths('Quarter • seam',[[surface(y,r,.58) for y,r in smooth(c,6)]],.53,oxedge)
    back=[(40+dx,-63.02,1516-z) for dx,z in ((0,34),(0,59),(0,87),(0,96))]
    paths('Backstay • piping',[back],1.37,saddle)
    stitches=[]
    def seam(line,pitch=4.3,width=2.45):
        a=np.array(line); l=np.cumsum(np.r_[0,np.linalg.norm(a[1:]-a[:-1],axis=1)])
        for d in np.arange(1.2,l[-1]-width,pitch):
            stitches.append([tuple(np.interp(dl,l,a[:,i]) for i in range(3)) for dl in (d,d+width)])
    for dx in [-3,3]: seam([(x+dx,y-.04,z) for x,y,z in back],3.4,1.9)
    for k in (.145,.855):seam(pip(strap,k,1.8),3.5,2.08)
    seam([surface(y,r*.84,.92) for y,r in smooth(rim,6)],4,2.55)
    seam([surface(y,r*.951,1.11) for y,r in smooth(c,6)])
    paths('Shoe • waxed thread',stitches,.406,stitch,n=5)
def build():
    global skin,nail,knit,sole,oxblood,saddle,oxedge,stitch,welt,shade,coll,s
    skin=mat('Porcelain',(.64,.408,.313),.5)
    nail=mat('Nails • blush',(.632,.36,.316),.34)
    knit=mat('Ink • rib knit',(.0098,.0108,.0186),.78,1510)
    oxblood=mat('Oxblood • polished',(.043,.017,.015),.306,1020,.247)
    saddle=mat('Oxblood • saddle',(.047,.020,.018),.309,1160,.19)
    oxedge=mat('Oxblood • edge',(.031,.011,.009),.395)
    stitch=mat('Waxed linen',(.253,.147,.111),.576)
    sole=mat('Outsole • rubber',(.013,.011,.012),.53,836)
    welt=mat('Welt • leather',(.034,.024,.021),.465)
    shade=mat('Burnished edge',(.006,.002,.002),.57)
    coll=bpy.data.collections.new('LIMBS · Hands & stockings')
    bpy.context.scene.collection.children.link(coll)
    for s in [-1,1]:
        leg()
        hand()
        start=len(coll.objects)
        shoe()
        for obj in list(coll.objects)[start:]:
            for pt in obj.data.vertices:
                pt.co.x+=s*.00138
    # In the frontal reference the feet sit just to the viewer's left of the neckline.
    for ob in coll.objects:
        if ob.name.startswith('Hand'):continue
        a=np.empty((len(ob.data.vertices),3),dtype=np.float32)
        ob.data.vertices.foreach_get('co',a.reshape(-1))
        v=1516.-1000*a[:,2]
        a[:,0]-=np.interp(v,[735,830,975,1120,1180,1240,1280,1340,1420],[0,.0018,.0025,.0018,.0025,.0029,.0034,.0037,.0035])
        ob.data.vertices.foreach_set('co',a.reshape(-1))
        ob.data.update()
    return coll
