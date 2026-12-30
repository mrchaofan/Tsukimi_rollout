"""Pleated sailor uniform. Pattern coordinates in mm. x is screen right, +y is the chest, v down from the design sheet datum."""
import bpy, bmesh
from math import sin,cos,pi,exp,sqrt,atan2
from mathutils import Vector
T=2*pi

def fpos(p):
    return p[0]*.001,p[1]*.001,(1516-p[2])*.001

def material(name,color,rough=.68,metal=0,weave=0):
    m=bpy.data.materials.new('衣料 · '+name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF')
    def value(n,v):
        if n in bs.inputs: bs.inputs[n].default_value=v
    value('Base Color',(*color,1))
    value('Roughness',rough);value('Metallic',metal)
    value('Specular IOR Level',.17 if not metal else .45)
    if weave:
        value('Sheen Weight',.055)
        value('Sheen Roughness',.77)
        value('Sheen Tint',(.18,.195,.22,1))
        co=nt.nodes.new('ShaderNodeTexCoord');co.location=(-850,0)
        noise=nt.nodes.new('ShaderNodeTexNoise');noise.location=(-640,0)
        noise.inputs['Scale'].default_value=1550
        noise.inputs['Detail'].default_value=2
        nt.links.new(co.outputs['Object'],noise.inputs['Vector'])
        bump=nt.nodes.new('ShaderNodeBump');bump.location=(-300,-230)
        bump.inputs['Strength'].default_value=weave
        bump.inputs['Distance'].default_value=.00016
        nt.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    return m

def emit(name,v,f,mats,idx=None,solid=0,bevel=0):
    me=bpy.data.meshes.new(name)
    me.from_pydata([fpos(p) for p in v],[],f)
    me.update()
    ob=bpy.data.objects.new(name,me);group.objects.link(ob)
    for m in mats:me.materials.append(m)
    if idx is not None:
        for p,k in zip(me.polygons,idx):p.material_index=k
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=0.0000003)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me);bm.free()
    for p in me.polygons:p.use_smooth=True
    me.update()
    if solid:
        mod=ob.modifiers.new('布边厚度','SOLIDIFY');mod.thickness=solid*.001;mod.offset=0
    if bevel:
        mod=ob.modifiers.new('圆滚边','BEVEL');mod.width=.001*bevel;mod.segments=2
        mod.limit_method='ANGLE';mod.angle_limit=1.02
    return ob

def grid(name,rows,ms,loop=False,k=None,solid=0,bevel=0,seal=False):
    n=len(rows[0]);F=[];I=[]
    for j in range(len(rows)-1):
        for i in range(n if loop else n-1):
            a=j*n+i;b=j*n+((i+1)%n)
            F.append((a,b,b+n,a+n))
            I.append(k(i,j) if k else 0)
    if seal:
        F.extend([tuple(reversed(range(n))),tuple(range((len(rows)-1)*n,len(rows)*n))])
        I.extend([0,0])
    return emit(name,[p for r in rows for p in r],F,ms,I,solid,bevel)

def geom(c,t):
    """Shape-preserving nonuniform cubic interpolation through drafting stations."""
    if t<=c[0][0]:return c[0][1:]
    if t>=c[-1][0]:return c[-1][1:]
    i=next(j for j in range(len(c)-1) if c[j+1][0]>=t)
    a,b=c[i:i+2];dt=b[0]-a[0];s=(t-a[0])/dt
    def tangent(i,n):
        l=max(0,i-1);r=min(len(c)-1,i+1)
        if l==i or r==i:return (c[r][n]-c[l][n])/(c[r][0]-c[l][0])
        p=(c[r][n]-c[i][n])/(c[r][0]-c[i][0]);q=(c[i][n]-c[l][n])/(c[i][0]-c[l][0])
        return 2*p*q/(p+q) if p*q>0 else 0
    return [a[n]+(b[n]-a[n])*(3-2*s)*s*s+s*(1-s)*dt*((1-s)*tangent(i,n)-s*tangent(i+1,n)) for n in range(1,len(a))]

def sequence(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]

def gauss(x):
    return exp(-x*x)

def embroidery(name,curves,r=.20,pitch=3.5):
    vs=[];fs=[]
    for curve in curves:
        dist=0
        for a,b in zip(curve,curve[1:]):
            tang=(b-a).normalized()
            L=(b-a).length
            if L<.01:continue
            while dist<L:
                p=a+tang*dist;end=p+tang*pitch*.6
                norm=tang.orthogonal().normalized()
                binorm=tang.cross(norm)
                j=len(vs)
                for center in [p,end]:
                    for i in range(5):
                        q=i*T/5
                        vs.append(center+r*(cos(q)*norm+sin(q)*binorm))
                for i in range(5):
                    x=j+i;y=j+(i+1)%5
                    fs.append((x,y,y+5,x+5))
                fs.append(tuple(range(j,j+5)));fs.append(tuple(range(j+5,j+10)))
                dist+=pitch
            dist-=L
    emit(name,vs,fs,[thread])

def blouse():
    # half-width, image left and right depth extrema
    stations=[(228,38,-44,34),(238,51,-45,35),(245,63,-46,38),(253,84,-47,41),
        (264,115,-48,46),(274,138,-49,50),(285,145,-50,56),(303,135,-52,67),
        (328,123,-55,85),(361,119,-62,105),(405,117,-70,125),(435,113,-67,129),
        (469,107,-62,125),(496,103,-57,120),(508,104,-56,119),(536,111,-58,115),
        (555,112,-58,114),(564,111,-57.5,113),(567,108,-55,111),(569,98,-46,101)]
    rows=[]
    for v in sequence(228,555,97)+[559,562,564,566,567,568,569]:
        rx,lo,hi=geom(stations,v);ry=(hi-lo)/2;cy=(hi+lo)/2
        row=[]
        for i in range(116):
            t=T*i/116
            # Fold lines converge at the waist, with diagonal tension from each armhole.
            a,b=cos(t),sin(t);x=rx*a;y=ry*b
            e=gauss((v-412)/138)
            d=1.85*gauss((v-466)/97)*sin(10*t+1.6*sin(.032*v)+.008*v)
            d+=1.15*e*cos(15*t+.023*v+.2)
            d+=.75*sin(20*t-.035*v)*gauss((v-462)/120)
            d+=1.4*cos(15*t+.025*v)*gauss((v-534)/29)
            d+=2.65*gauss((v-551)/23)*sin((v-551)*.14+1.8*sin(3*t))
            d+=2.3*gauss((v-427+a*a*45)/25)*gauss((abs(a)-.76)/.29)*sin((v-420+a*a*45)*.15)
            d+=2.4*gauss((v-495-39*(abs(a)-.66))/28)*gauss((abs(a)-.77)/.22)*sin((v-495-39*(abs(a)-.66))*.15)
            d*=.72*max(.2,min(1,(569-v)/12))
            drape=(3*sin(2*t+.8)-2*b)*gauss((v-569)/36)
            row.append((x+a*d,cy+y+b*d,v+drape))
        rows.append(row)
    grid('上衣 · 斜纹呢',rows,[navy],True,solid=1.6,bevel=.45)

def sleeve(sign,side):
    s=[(271,135,5,4,8),(275,142,6,13,19),(282,143,7,16,26),(300,143,8,22,36),
       (337,143,11,31,44),(379,142,11,35,47),(421,142,12,37,46),(468,146,14,40,44),
       (511,150,15,45,44),(555,157,14,46,46),(602,166,15,47,47),(635,171,17,47,46),
       (657,175,19,41,42),(678,178,21,32,35),(686,178.6,21.5,25,28),(692,179,22,21,23)]
    rows=[]
    for v in sequence(271,610,69)+sequence(613,692,42):
        cx,cy,rx,ry=geom(s,v)
        row=[]
        for i in range(92):
            t=T*i/92;z=v+sign*3
            # Elbow compression ridges; fine pinches gathered into the cuff.
            d=.9*sin(8*t+.017*z+1.3*sin(.032*z))+.5*sin(12*t-.024*z)
            d+=1.0*sin(6*t-2*sin(.021*z))*gauss((v-408)/90)
            d+=1.45*sin(.12*z+2.4*cos(t)+.5)*gauss((v-506+16*sin(t))/47)
            d+=1.55*sin(.12*z+3.5*cos(t+.3))*gauss((v-590-13*cos(t))/56)
            d+=1.4*sin(5*t-.043*v+.6*cos(.08*z))*gauss((v-615)/39)
            d+=gauss((v-675)/29)*(1.8*sin(9*t+.018*z)+1.5*sin(13*t+.5*sin(z*.11))-4*gauss(2.6*sin(5*t+.33*cos(8*t)+.018*z)))
            d*=min(1,max(0,(v-271)/27),max(0,(692-v)/10))*(.57+.43*gauss((v-677)/32))
            dv=(3.4*cos(t)+1.45*sin(t))*gauss((v-695)/45)
            # The sleeve compresses where it rests on the pleats.
            dx=geom([(271,0),(446,0),(484,3),(525,5.5),(551,6),(565,4.5),(577,3),(602,5.5),(628,11),(649,11.5),(664,9),(678,3),(689,0),(692,0)],v)[0]
            shift=dx*max(0,-cos(t))**1.32
            row.append((sign*(cx+shift+(rx+d)*cos(t)),cy+(ry+d)*sin(t),v-dv))
        rows.append(row)
    grid('泡袖 · '+side,rows,[navy],True,solid=1.3,bevel=.4)
    rows=[]
    p=[(687,.3),(687.8,.8),(689,.8),(693,.45),(698,0),(699,.25),(703,.25),(704,0),
       (708,0),(709,.25),(713,.25),(714,0),(720,.25),(725,.65),(726,.68),(727,.35)]
    for v,r in p:
        t=(v-687)/40
        rows.append([(sign*(179+2*t+(24+r)*cos(q*T/80)),22+2*t+(26+r)*sin(q*T/80),v-3.4*cos(q*T/80)-1.45*sin(q*T/80)) for q in range(80)])
    grid('袖口 · '+side,rows,[navy,ivory],True,k=lambda i,j:int(j in (5,9)),solid=1.7,bevel=.45)
    seam=[]
    for index in (2,13):
        seam.append([Vector(rows[index][i%80])+Vector((sign*cos(i*T/80),sin(i*T/80),0))*.86 for i in range(79)])
    embroidery('袖口 · 缉线'+side,seam,.19,3.65)

def skirt():
    profile=[(542,91,-35,93),(557,100,-46,103),(567,106,-50,107),(603,126,-69,115),(649,144,-88,124),
             (701,155,-101,132),(762,164,-110,140),(838,171,-119,147)]
    # Angular offset in units of a pleat. The tucked edge loops back under the next panel.
    facets=[(0.00,0.50),(.04,.32),(.17,.24),(.34,.18),(.53,.12),(.70,.08),(.88,.04),(.944,.08),
           (.972,.20),(.965,.40),(.94,.51),(.857,.68),(.83,.84),(.834,.95),(.86,1.00),(.91,.96),(.96,.75)]
    rows=[]
    for v in sequence(542,823,45)+[829,832,835,837,838]:
        p=(v-542)/296;rx,lo,hi=geom(profile,v);ry=(hi-lo)/2;cy=(hi+lo)/2
        adjust=geom([(542,0),(567,0),(603,3),(642,5.5),(675,5),(699,3),(730,4.5),(762,7),(787,7),(810,6),(838,1)],v)[0]
        row=[]
        for i in range(20):
            for s,d in facets:
                t=(i+s-.5)*T/20-pi/2
                t+=.013*sin(4*t+.9)*p+.006*sin(5*t-.3)
                h=7.2+6.5*p+.95*cos(3*t)
                w=.35*sin(5*t+p)+.7*sin(7*t+2.1)*p+.8*gauss((v-835)/2)
                dx=h*d+w+adjust*cos(t)**6
                dv=5.0*cos(t)**2+1.1*sin(5*t+.2)+1.2*sin(9*t)+2.6*d
                row.append(((rx-dx)*cos(t),cy+(ry-dx)*sin(t),v-dv*p*p))
        rows.append(row)
    grid('百褶裙 · 二十道顺褶',rows,[sk],True,solid=.54,bevel=.12)
    # Deep lining, tucked inside the waist seam.
    lining=[]
    for v in [537,545,551,560,571,576,590,615,648,683,715,730]:
        rx,lo,hi=geom(profile,v)
        lining.append([((rx-23)*cos(i*T/84),(lo+hi)*.5+((hi-lo)*.5-14)*sin(i*T/84),v) for i in range(84)])
    grid('裙里 · 暗衬',lining,[liner],True,solid=0,seal=True)

# Sailor collar drafted along its two continuous shoulder rolls.
# Each station gives center / midway / outer edge, and maps from the straight
# fall over the back, round the shoulder and down to a V on the chest.
collar_form=[
 (0,  0,-84,384,      74,-76,383,      126,-52,382),
 (12, 0,-81,348,      79,-73,348,      132,-49,347),
 (24, 0,-73,311,      81,-64,311,      140,-43,312),
 (33, 0,-65,278,      82,-58,285,      144,-34,292),
 (39, 0,-56,253,      82,-50,266,      145,-25,278),
 (44, 0,-48,232,      82,-38,254,      145,-13,270),
 (48, 0,-44,224,      83,-24,245,      145, -3,267),
 (53,21,-39,222,      89,-11,244,      145,  9,266),
 (58,37,-24,222,      93, 1,245,       144, 21,268),
 (62,41, -7,225,      94,13,248,       142, 30,273),
 (66,39,  8,230,      92,23,251,       138, 40,281),
 (70,32, 21,237,      86,33,256,       132, 51,293),
 (74,26, 34,248,      79,43,264,       122, 62,306),
 (79,20, 46,265,      71,56,277,       107, 75,318),
 (84,16, 64,285,      60,70,294,        89, 88,329),
 (89,12, 82,308,      48,86,312,        69,100,339),
 (94, 7,102,331,      29,106,334,       43,111,345),
 (100,4,118,351,      13,120,355,       20,122,359)]

def cpos(s,u,pr=None):
    a=geom(collar_form,s) if pr is None else pr
    q=abs(u)
    p=list(geom([(0,*a[:3]),(.59,*a[3:6]),(1,*a[6:9])],q))
    if s<56:
        k=max(0,min(1,(56-s)/8))*max(0,1-q/.61)**2
        for ii in [1,2]:p[ii]=p[ii]*(1-k)+a[ii]*k
    p[0]*=(1 if u>=0 else -1)
    p[1]+=(.74*sin(4*u+1.1)*cos(.063*s)+.55*cos(13*u+.12*s))*gauss((s-4)/17)
    p[2]+=.65*cos(7*u+.8)*gauss((s-6)/10)
    return p

def collar():
    # Inlaid grosgrain stripes, mitered in the two corners.
    edges=[0,.04,.08,.13,.18,.22,.26,.30,.35,.40,.45,.50,.55,.59,.63,.67,.71,.75,.78,.80,.81,.813,.82,.85,.853,.861,.874,.884,.892,.895,.925,.932,.935,.945,.968,.99,1]
    us=[-u for u in edges[1:][::-1]]+edges
    ts=[0,.27,.9,1.7,2.1,2.2,3.83,3.93,4.8,5.7,5.8,7.42,7.52,8.4,9.6]+sequence(11,100,88)
    def rib(t,u):
        width=1-abs(u)
        return ((.0665<width<.107 and t>2.15) or (.148<width<.188 and t>5.75) or
                (2.15<t<3.87 and width>.0665) or (5.75<t<7.47 and width>.148))
    rows=[]
    for t in ts:
        pr=geom(collar_form,t)
        row=[]
        for u in us:
            x,y,v=cpos(t,u,pr)
            if rib(t,u):
                theta=min(pi,max(0,(t-27)/58*pi))
                amp=.23*min(1,max(0,(91-t)/23))
                v-=amp*sin(theta);y-=amp*cos(theta)
            row.append((x,y,v))
        rows.append(row)
    grid('水手领 · 双道象牙织带',rows,[navy,ivory],
        k=lambda i,j:int(rib((ts[j]+ts[j+1])*.5,(us[i]+us[i+1])*.5)),solid=1.66,bevel=.09)
    # Short lock stitches at the turned edge. A single object groups editable thread lengths.
    stitchpaths=[]
    for sgn in [-1,1]:
        stitchpaths.append([(t,sgn*.975) for t in sequence(1.95,89,150)])
        stitchpaths.append([(t,sgn*.024) for t in sequence(66,98,80)])
    stitchpaths.append([(.84,u) for u in sequence(-.952,.952,128)])
    def offset(t,u):
        a=Vector(cpos(t+.03,u))-Vector(cpos(t-.03,u))
        b=Vector(cpos(t,u+.0007))-Vector(cpos(t,u-.0007))
        return Vector(cpos(t,u))+a.cross(b).normalized()*(1.26 if rib(t,u) else 1.0)
    seam=[ [offset(t,u) for t,u in l] for l in stitchpaths]
    embroidery('水手领 · 明缉线',seam, .19, 3.8)
    # A narrow facing connects the nape to the turned collar.
    rows=[]
    for f in (0,.05,.28,.62,.95,1):
        row=[]
        for i in range(84):
            t=i*T/84;a=sin(t)
            row.append(((39+15*f)*cos(t),-5+3*f+(39+5*f)*a,229+6*a+28*f+6*f*a))
        rows.append(row)
    grid('领座 · 内衬',rows,[navy],True,solid=1.0,bevel=.3)
    # Thread relief of a crescent on the fall.
    from math import acos
    r=10.8;R=9.2;d=5.7
    a=acos((r*r+d*d-R*R)/(2*r*d));b=acos((r*r-R*R-d*d)/(2*R*d))
    rows=[]
    for j in range(7):
        f=j/6
        row=[]
        for t in sequence(.007,.993,60):
            o=a+(T-2*a)*t-pi*.33
            p=b+(T-2*b)*t-pi*.33
            x=5.4+(1-f)*r*cos(o)+f*(d*cos(-pi*.33)+R*cos(p))
            v=336+(1-f)*r*sin(o)+f*(-d*sin(pi*.33)+R*sin(p))
            y=cpos((384-v)/3,x/134)[1]-1.16-.50*sin(pi*f)*sin(pi*t)
            row.append((x,y,v))
        rows.append(row)
    n=len(rows[0]);nr=len(rows);N=n*nr
    vv=[(x,y+side,v) for side in [-.08,.40] for row in rows for x,y,v in row]
    ff=[]
    for k in [0,N]:
        for j in range(nr-1):
            for i in range(n-1):
                a=i+j*n+k
                ff.append((a,a+n,a+n+1,a+1))
    border=list(range(n))+list(range(2*n-1,N,n))+list(range(N-2,N-n-1,-1))+list(range(N-2*n,0,-n))
    ff.extend([(a,b,b+N,a+N) for a,b in zip(border,border[1:]+border[:1])])
    emit('月牙 · 金线绣',vv,ff,[gold])

def scarf():
    # Gathered ends beneath the folding collar and a short rolled knot.
    for g,side in [(-1,'左'),(1,'右')]:
        rows=[]
        path=[(0,95,58,300,10,4),(.2,79,73,319,15,5),(.6,49,98,344,16,6),(.8,32,109,356,14,7),(1,10,116,364,9,7)]
        for t in sequence(0,1,31):
            cx,cy,v,r,h=geom(path,t)
            row=[]
            for i in range(40):
                a=i*T/40
                w=r*cos(a);z=h*sin(a)+1.2*sin(3*a+.9*t)
                row.append((g*(cx-.66*w+.45*z),cy+.74*z-.22*w,v-.77*w-.29*z))
            rows.append(row)
        grid('领巾 · 揽褶'+side,rows,[red],True,seal=True)
        rows=[]
        for t in sequence(0,1,39):
            cx,cy,v,w=geom([(0,6,127,372,7),(.13,9,135,391,10),(.44,12,143,433,14),
                             (.7,13,143,466,17),(.93,14,144,496,17),(1,15,146,505,17)],t)
            row=[]
            for a in sequence(-1,1,25):
                u=a*w
                fl=2.2*sin(1.6*pi*a+t*2.4+g*.25)+2.6*a*a
                fl+=.9*sin(1*pi*t+.55*a)+g*(3+1.5*sin(t*2))
                tip=t**5*(18*(1-abs(a-.14)*1.05)-14)
                row.append((g*(cx+.90*u)+2.5*sin(t*3.5),cy+.52*u+(1-t*t*.46)*fl,v+tip))
            rows.append(row)
        grid('领巾 · 燕尾'+side,rows,[red],solid=1.08,bevel=.24)
    rows=[]
    for t,r in [(-14,.79),(-13,.95),(-12,1),(-9,1.06),(-4,1.01),(2,1.02),(7,.99),(9,.93),(10,.87),(11,.72)]:
        row=[]
        for i in range(56):
            a=i*T/56
            row.append((r*20*cos(a),126+.47*t+11.5*r*sin(a),368+t-4*r*sin(a)+1.4*cos(a+.3)))
        rows.append(row)
    grid('领巾 · 卷结',rows,[red],True,seal=True,bevel=1.6)

def build():
    global navy,sk,red,gold,ivory,group,liner,thread
    group=bpy.data.collections.new('水手服 | Sailor')
    bpy.context.scene.collection.children.link(group)
    navy=material('午夜蓝',(0.0175,.018,.030),.79,weave=.25)
    sk=material('绀青',(0.017,.0175,.029),.80,weave=.23)
    ivory=material('象牙',(0.82,.74,.57),.65,weave=.17)
    gold=material('月金',(.88,.57,.19),.37,.52,.15)
    red=material('暗红绸',(.216,.022,.028),.56,weave=.15)
    liner=material('藏青内衬',(.008,.009,.015),.91)
    thread=material('缝线',(.040,.041,.069),.75)
    blouse();skirt()
    sleeve(-1,'左');sleeve(1,'右')
    collar();scarf()
    bpy.context.view_layer.update()
    return group
