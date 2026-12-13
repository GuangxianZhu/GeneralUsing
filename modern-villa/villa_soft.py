"""客厅软装。单位 m，全部顶点写入世界坐标。无外部依赖。"""
import math
import os
import random
from math import sin, cos, pi, tau, sqrt
import bpy
from mathutils import Vector, Euler
from mathutils.geometry import delaunay_2d_cdt
import villa_plan as vp


def palette():
    """Cycles 用米制纹理，GLB 用同色 PBR 基色。"""
    mats = {}
    def finish(name, rgb, rough, scale=0, variation=.14, bump=0, grain=260,
               stretch=(1, 1, 1), sheen=0, metal=0, emit=0, coat=0):
        m = bpy.data.materials.new(name)
        mats[name] = m
        m.diffuse_color = (*rgb, 1)
        m.roughness, m.metallic = rough, metal
        m.use_nodes = True
        tree = m.node_tree
        bs = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        for key, val in [('Base Color', (*rgb, 1)), ('Roughness', rough),
                         ('Sheen Weight', sheen), ('Metallic', metal), ('Coat Weight', coat),
                         ('Emission Color', (1,.75,.46,1)), ('Emission Strength', emit)]:
            bs.inputs[key].default_value = val
        if not scale:
            return
        link = tree.links.new
        tc = tree.nodes.new('ShaderNodeTexCoord')
        mp = tree.nodes.new('ShaderNodeMapping')
        link(tc.outputs['Object'], mp.inputs['Vector'])
        mp.inputs['Scale'].default_value = stretch
        def noise(freq, socket):
            node = tree.nodes.new('ShaderNodeTexNoise')
            node.inputs['Scale'].default_value = freq
            node.inputs['Detail'].default_value = 3
            link(socket, node.inputs['Vector'])
            return node.outputs['Fac']
        ramp = tree.nodes.new('ShaderNodeValToRGB')
        link(noise(scale, mp.outputs[0]), ramp.inputs[0])
        for i, e in enumerate(ramp.color_ramp.elements):
            e.position = .32+i*.36
            e.color = (*[c*(1+variation*(2*i-1)) for c in rgb], 1)
        link(ramp.outputs[0], bs.inputs['Base Color'])
        if bump:
            b = tree.nodes.new('ShaderNodeBump')
            b.inputs['Distance'].default_value = bump
            b.inputs['Strength'].default_value = .68
            link(noise(grain, tc.outputs['Object']), b.inputs['Height'])
            link(b.outputs[0], bs.inputs['Normal'])
    finish('米白圈绒', (.75,.66,.53), .84, 132,.24,.0028,324,sheen=.23)
    finish('亚麻滚边', (.47,.39,.28), .8, 94,.22,.001)
    finish('燕麦混纺', (.47,.36,.25), .83, 96,.26,.002,sheen=.18)
    finish('炭灰羊绒', (.053,.046,.042), .86, 142,.33,.002,sheen=.18)
    finish('橄榄亚麻', (.138,.152,.073), .82, 125,.29,.002,sheen=.17)
    finish('焦糖鞍革', (.267,.084,.029), .53, 8,.16,.0011,390,coat=.045)
    finish('焦糖包边', (.215,.057,.017), .49, 9,.12,.00055)
    finish('胡桃木旋切', (.145,.064,.029), .39, 4,.45,.00035,92,(12,12,.72))
    finish('炭灰磨砂钢', (.032,.028,.024), .36,metal=.76)
    finish('炭灰石灰岩', (.048,.042,.038), .365, 3.3,.54,.00055,100,(1,3,2),coat=.08)
    finish('米灰洞石', (.55,.456,.34), .51, 7,.21,.0014,108,(1,1,8))
    finish('原色羊毛', (.415,.352,.273), .94, 108,.31,.0045,265,sheen=.12)
    finish('羊毛本白', (.587,.538,.441), .96, 129,.32,.004,310,sheen=.1)
    finish('褐灰平织', (.213,.172,.123), .95, 118,.33,.003,240)
    finish('暖白纸绢', (.88,.78,.59), .72, 124,.08,.0004,emit=1.85)
    finish('纸绢横骨', (.51,.401,.26), .68,emit=.84)
    finish('粗砂陶', (.405,.336,.249), .87, 41,.24,.0026,160)
    finish('黑陶', (.064,.055,.047), .85, 58,.3,.002,150)
    finish('枝皮', (.105,.061,.027), .79, 12,.38,.001)
    finish('盆土', (.04,.026,.016), .96, 85,.46,.004)
    for i,rgb in enumerate([(.048,.078,.025),(.094,.14,.046),(.166,.21,.067),(.073,.101,.041)]):
        finish('橄榄叶'+str(i),rgb,.51,47,.19,.00035)
    return mats


def circle(n):
    return [(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]


def outline(w,d,r,n=7):
    """圆角矩形的逆时针轮廓。"""
    a,b=w/2,d/2
    r=min(r,a-.0001,b-.0001)
    return [(sx*(a-r)+r*cos(t),sy*(b-r)+r*sin(t))
            for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for k in range(n+1) for t in [(j+k/n)*pi/2]]


class Piece:
    def __init__(self,anchor,label,xy=None):
        aid,level,kind,x,y,X,Y,face,room=anchor
        self.name=aid+'_'+label
        self.anchor=anchor
        self.x,self.y=xy or ((x+X)/2,(y+Y)/2)
        self.z=vp.soft_floor_z(anchor)
        self.rot=Euler((0,0,{'S':0,'W':-pi/2,'N':pi,'E':pi/2,'-':0}[face])).to_matrix()
        self.v,self.f,self.mi,self.flat=[],[],[],[]
        self.names=[]

    def points(self,points):
        start=len(self.v)
        self.v.extend(points)
        return list(range(start,len(self.v)))

    def face(self,mat,ids,smooth=True):
        if mat not in self.names:
            self.names.append(mat)
        if not smooth:
            self.flat.append(len(self.f))
        self.f.append(ids)
        self.mi.append(self.names.index(mat))

    def loft(self,mat,rows,caps=True,closed=False,smooth=True):
        loops=[self.points(row) for row in rows]
        if caps:
            self.face(mat,loops[0][::-1],False)
            self.face(mat,loops[-1],False)
        for a,b in zip(loops,loops[1:]+(loops[:1] if closed else [])):
            for i in range(len(a)):
                self.face(mat,(a[i-1],a[i],b[i],b[i-1]),smooth)

    def turn(self,mat,x,y,profile,n=40,ratio=1,ribs=0,amp=0,caps=True):
        ring=circle(n)
        self.loft(mat,[[(x+u*(r+amp*cos(tau*i*ribs/n)),y+v*ratio*(r+amp*cos(tau*i*ribs/n)),z)
                        for i,(u,v) in enumerate(ring)] for z,r in profile],caps)

    def pipe(self,mat,path,r,n=6,loop=False):
        pts=list(map(Vector,path))
        rows=[]
        normal=None
        for i,p in enumerate(pts):
            a=pts[i-1] if i or loop else p
            b=pts[(i+1)%len(pts)] if i<len(pts)-1 or loop else p
            t=(b-a).normalized()
            if normal is None:
                normal=t.orthogonal().normalized()
            normal=(normal-t*normal.dot(t)).normalized()
            other=t.cross(normal)
            rad=r[i] if isinstance(r,list) else r
            rows.append([tuple(p+rad*(u*normal+v*other)) for u,v in circle(n)])
        self.loft(mat,rows,not loop,loop)

    def foot(self,x,y,r,holes):
        # 地毯在承重点收边。接触圈下沿与定位表落地标高一致。
        ring=circle(32)
        xy=[self.rot@Vector((x+u*r,y+v*r,0)) for u,v in ring]
        holes.append([(self.x+p.x,self.y+p.y) for p in xy])
        self.turn('炭灰磨砂钢',x,y,[(0,r),(.013,r),(.017,r*.98),(.019,r*.92)],32,caps=False)
        self.face('炭灰磨砂钢',self.points([(x+u*r*.92,y+v*r*.92,.019) for u,v in ring]),False)

    def finish(self,col,mats):
        origin=Vector((self.x,self.y,self.z))
        verts=[tuple(origin+self.rot@Vector(v)) for v in self.v]
        mesh=bpy.data.meshes.new("mesh_"+self.name)  # Three.js 子网格不能重复触发编号计数
        mesh.from_pydata(verts,[],self.f)
        for m in self.names:
            mesh.materials.append(mats[m])
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',[True]*len(self.f))
        for i in self.flat:
            mesh.polygons[i].use_smooth=False
        mesh.update()
        assert not mesh.validate(verbose=True),self.name
        obj=bpy.data.objects.new(self.name,mesh)
        col.objects.link(obj)
        return obj


def pad(p,mat,center,size,corner,edge,puff=0,tilt=0,welt=None):
    """带拱度的软包与收边，局部 z 轴为厚度方向。"""
    w,d,h=size
    e=min(edge,h*.48,corner*.96)
    rot=Euler((tilt,0,0)).to_matrix()
    def ring(z,inset):
        pts=outline(w-2*inset,d-2*inset,max(.002,corner-inset),9)
        return [tuple(Vector(center)+rot@Vector((x,y,z))) for x,y in pts]
    rows=[]
    for sign in (-1,1):
        side=[]
        for j in range(5):
            t=pi*j/8
            side.append(ring(sign*(h/2-e+e*sin(t)),e*(1-cos(t))))
        if puff:
            for f in (.85,.58,.28,.08):
                pts=outline(w-2*e,d-2*e,corner-e,9)
                side.append([tuple(Vector(center)+rot@Vector((x*f,y*f,sign*(h/2+puff*(1-f*f)))))
                             for x,y in pts])
        rows.extend(side[::-1] if sign<0 else side)
    p.loft(mat,rows)
    if welt:
        p.pipe(welt,ring(h/2-e*.4,e*.20),.0027,6,True)


def pillow(p,mat,center,w,h,rot,seed):
    """靠枕有收紧的四角、羽绒鼓度、短褶及外缝。"""
    R=Euler(rot).to_matrix()
    def pt(u,v,s):
        a,b=abs(u),abs(v)
        m=max(a,b)
        x=u*w/2*(.918+.082*v*v)
        z=v*h/2*(.914+.086*u*u)
        bulge=max(0,(1-u*u)*(1-v*v))**.56
        crease=(sin(19*u+seed+v*4)+.55*sin(33*v-2*u+seed))*m**4
        y=s*(.004+.102*bulge+.013*bulge*crease)
        z+=.009*u*u*v+.005*sin(u*8+seed)*b**4
        return tuple(Vector(center)+R@Vector((x,y,z)))
    n=18
    sides=[]
    for s in (-1,1):
        grid=[p.points([pt(2*i/n-1,2*j/n-1,s) for i in range(n+1)]) for j in range(n+1)]
        for a,b in zip(grid,grid[1:]):
            for i in range(n):
                q=[a[i],a[i+1],b[i+1],b[i]]
                p.face(mat,q if s<0 else q[::-1])
        sides.append(grid[0][:-1]+[row[-1] for row in grid[:-1]]+grid[-1][:0:-1]+[row[0] for row in grid[:0:-1]])
    a,b=sides
    for i in range(len(a)):
        p.face(mat,(a[i],a[i-1],b[i-1],b[i]))
    p.pipe(mat,[(Vector(p.v[i])+Vector(p.v[j]))*.5 for i,j in zip(a,b)],.005,5,True)


def sofa(p,holes):
    wool='米白圈绒'
    for x in (-1.32,0,1.32):
        for y in (-.36,.36):
            p.foot(x,y,.032,holes)
            p.turn('炭灰磨砂钢',x,y,[(.016,.028),(.086,.034)],12)
    pad(p,'胡桃木旋切',(0,0,.092),(2.86,.90,.045),.091,.009)
    pad(p,wool,(0,0,.171),(2.976,.97,.146),.112,.043,welt='亚麻滚边')
    pad(p,wool,(0,.397,.443),(2.95,.198,.445),.093,.059,.011)
    for sign in (-1,1):
        pad(p,wool,(sign*1.361,-.067,.396),(.264,.838,.35),.12,.087,.022,welt='亚麻滚边')
    for i in (-1,0,1):
        pad(p,wool,(i*.82,-.09,.322),(.816,.804,.176),.087,.057,.024,welt='亚麻滚边')
        pad(p,wool,(i*.82,.216,.594),(.817,.467,.203),.099,.072,.028,pi/2-.213,'亚麻滚边')
    pillow(p,'燕麦混纺',(-1.014,-.053,.615),.432,.426,(-.27,.09,.36),3)
    pillow(p,'橄榄亚麻',(-.745,-.131,.561),.435,.315,(-.33,-.15,.18),7)
    pillow(p,'炭灰羊绒',(1.005,-.059,.615),.449,.424,(-.29,-.15,-.43),5)
    pillow(p,'燕麦混纺',(.663,-.128,.554),.49,.277,(-.34,.075,-.13),1)


def lounge(p,holes):
    leather='焦糖鞍革'
    p.foot(0,0,.206,holes)
    p.turn('炭灰磨砂钢',0,0,[(.016,.202),(.026,.24),(.042,.239),(.051,.214),(.062,.18),(.092,.176)])
    p.turn('胡桃木旋切',0,0,[(.079,.265),(.083,.317),(.09,.328),(.132,.338),(.143,.337)])
    pad(p,leather,(0,-.005,.197),(.774,.785,.153),.35,.052,.011,welt='焦糖包边')
    # 收拢的马蹄形靠背，顶线从扶手自然上扬。
    rows=[]
    for j in range(49):
        u=j/48
        t=-.81+(pi+1.62)*u
        end=min(u,1-u)*4.76*.35
        bevel=.046
        shrink=bevel-sqrt(max(0,bevel**2-max(0,bevel-end)**2))
        h=.514+.266*(sin(pi*u)**1.58)-shrink
        b=.188+shrink
        section=outline(.154-2*shrink,h-b,min(.073,.075-shrink),6)
        rows.append([((.332+r+.014*z)*cos(t),(.328+r+.014*z)*sin(t)+.004,z+(b+h)/2)
                     for r,z in section[::-1]])
    p.loft(leather,rows)
    for index in (3,17):
        p.pipe('焦糖包边',[r[index] for r in rows[1:-1]],.00225)
    pad(p,leather,(0,-.093,.327),(.584,.645,.143),.277,.059,.024,welt='焦糖包边')
    pad(p,leather,(0,.183,.539),(.478,.326,.147),.139,.062,.025,pi/2-.31,'焦糖包边')


def coffee(p,holes):
    for x in (-.448,.448):
        p.foot(x,0,.166,holes)
        p.turn('炭灰磨砂钢',x,0,[(.016,.164),(.033,.166),(.038,.164)])
        p.turn('胡桃木旋切',x,0,[(.032,.176),(.04,.195),(.051,.201),(.331,.201),(.346,.19)],96,1,32,.003)
    pad(p,'胡桃木旋切',(0,0,.349),(1.424,.71,.045),.35,.013)
    pad(p,'炭灰石灰岩',(0,0,.385),(1.592,.883,.05),.435,.016)


def side(p,holes):
    p.foot(0,0,.139,holes)
    p.turn('米灰洞石',0,0,[(.016,.136),(.024,.155),(.035,.16),(.065,.16),
            (.274,.108),(.345,.088),(.383,.084),(.415,.09),(.443,.114),(.46,.17),(.47,.197)],56)
    p.turn('胡桃木旋切',0,0,[(.466,.192),(.475,.209),(.484,.218),(.502,.218),
            (.507,.215),(.507,.205),(.504,.201),(.495,.195),(.494,.19)],64)


def lamp(p,holes):
    steel='炭灰磨砂钢'
    p.foot(0,0,.138,holes)
    p.turn(steel,0,0,[(.017,.136),(.024,.152),(.031,.155),(.04,.15),(.047,.1),(.051,.023),(.067,.019),(.081,.012),(1.688,.012)])
    p.turn('胡桃木旋切',0,0,[(.133,.015),(.14,.026),(.175,.032),(.705,.021),(.721,.015)])
    profile=[]
    for i in range(53):
        t=i/52
        z=1.113+.566*t
        r=.05+.115*sin(pi*t)**.52
        profile.append((z,r-.0016*(i%2)))
        if i%2==0 and i not in (0,52):
            p.turn('纸绢横骨',0,0,[(z-.001,r+.0007),(z+.001,r+.0007)],32,caps=False)
    p.turn('暖白纸绢',0,0,profile,32)
    for z in (1.11,1.679):
        p.turn(steel,0,0,[(z-.004,.052),(z+.004,.052)],32)


def rug(p,holes):
    # 在承重点处裁切毛圈，底下保持开口，避免与完成面共面。
    mats=['褐灰平织','羊毛本白','原色羊毛','褐灰平织','原色羊毛','羊毛本白','原色羊毛']
    loops=[]
    for inset in (0,.014,.038,.133,.145,.179,.196,.204):
        loops.append(outline(5.19-2*inset,4.37-2*inset,.29-inset,10))
    p.loft('褐灰平织',[[(x,y,z) for x,y in loops[0]] for z in (0,.012)],False)
    for a,b,m in zip(loops,loops[1:],mats):
        p.loft(m,[[(x,y,.012) for x,y in ring] for ring in (a,b)],False,smooth=False)
    points,faces=[],[]
    for ring in [loops[-1]]+[[(x-p.x,y-p.y) for x,y in hole] for hole in holes]:
        faces.append(list(range(len(points),len(points)+len(ring))))
        points.extend(map(Vector,ring))
    v,_,f,_,_,sources=delaunay_2d_cdt(points,[],faces,1,1.e-7)
    ids=p.points([(x,y,.012) for x,y in v])
    for tri,src in zip(f,sources):
        if len(src)==1 and src[0]==0:
            p.face('原色羊毛',[ids[i] for i in tri],False)


def plant(p,seed):
    """窄冠橄榄。按通行净距约束枝叶，不超出花盆所在的定位框。"""
    rng=random.Random(seed)
    rand=rng.uniform
    narrow=seed==8
    height=1.58 if narrow else 1.99
    radius=.118 if narrow else .198
    pot='黑陶' if narrow else '粗砂陶'
    bottom=.405 if narrow else .48
    p.turn(pot,0,0,[(bottom*t,radius*r) for t,r in
           [(0,.69),(.022,.72),(.044,.79),(.135,.87),(.34,.95),(.64,.999),(.91,.989),
            (.984,.974),(1,.948),(1,.874),(.981,.856),(.86,.84)]],48,caps=False)
    p.turn('盆土',0,0,[(bottom*.864,radius*.858),(bottom*.9,radius*.858)],32)
    for k in range(3):
        phase=k*2.11+rand(-.25,.25)
        top=height*(1-k*.133)
        def stem(t):
            a=phase+.32*sin(t*8+phase)
            d=radius*(.080+.29*t+.06*sin(11*t+phase))
            return Vector((d*cos(a),d*sin(a),bottom*.88+(top-bottom)*t))
        p.pipe('枝皮',[stem(j/14) for j in range(15)],[.009*(1-j/17) for j in range(15)],7)
        for j in range(15):
            t=.31+.68*(j+rand(0,.6))/15
            a=phase+j*2.4+rand(-.5,.5)
            start=stem(t)
            reach=radius*rand(.42,.74)
            tip=Vector((reach*cos(a),reach*sin(a),start.z+rand(.075,.206)))
            mid=start.lerp(tip,.51)-Vector((0,0,.024))
            p.pipe('枝皮',[start,mid,tip],[.0027,.0017,.00065],4)
            for q in range(11):
                u=(q+1)/11
                base=start.lerp(mid,u*2) if u<.5 else mid.lerp(tip,2*u-1)
                az=a+q*2.4+rand(-.31,.31)
                direction=Vector((cos(az),sin(az),rand(-.85,1.4))).normalized()
                length=rand(.056,.118)
                cross=Vector((-sin(az),cos(az),rand(-.54,.54)))*length*.146
                def blade(s,r=0):
                    v=base+direction*(s*length)+cross*r+Vector((0,0,length*(.27*sin(pi*s)-.065*abs(r))))
                    v.x=radius*1.063*math.tanh(v.x/(radius*1.063))
                    v.y=(.217 if narrow else radius)*1.063*math.tanh(v.y/(radius*1.063))
                    return tuple(v)
                ii=p.points([blade(0),blade(.41,-1),blade(.48),blade(.41,1),blade(1)])
                mat='橄榄叶'+str(rng.randrange(4))
                for tri in [(0,1,2),(0,2,3),(2,1,4),(3,2,4)]:
                    p.face(mat,[ii[idx] for idx in tri])


def clearance(box):
    """同层线段到实际包围矩形的最短距离，包含斜线及跨层边在本层的端点。"""
    x,y,X,Y=box
    def point(u,v):
        return math.hypot(max(0,x-u,u-X),max(0,y-v,v-Y))
    def segment(a,b):
        l,u,v,*_=vp.NAV_NODES[a]
        r,s,t,*_=vp.NAV_NODES[b]
        if l!='1F':
            return point(s,t) if r=='1F' else math.inf
        if r!='1F':
            return point(u,v)
        du,dv=s-u,t-v
        bounds=[0,1]
        if du:
            bounds.extend([(x-u)/du,(X-u)/du])
        if dv:
            bounds.extend([(y-v)/dv,(Y-v)/dv])
        for i in (x,X):
            for j in (y,Y):
                bounds.append(((i-u)*du+(j-v)*dv)/(du*du+dv*dv))
        return min(point(u+k*du,v+k*dv) for k in bounds if 0<=k<=1)
    return min((segment(a,b),a,b) for a,b in vp.NAV_EDGES)


def validate(obj,anchor):
    aid,l,_,x,y,X,Y,*_=anchor
    lo,hi=[tuple(map(fn,zip(*obj.bound_box))) for fn in (min,max)]
    assert lo[0]>=x-1e-5 and lo[1]>=y-1e-5 and hi[0]<=X+1e-5 and hi[1]<=Y+1e-5,(aid,lo,hi)
    assert abs(lo[2]-vp.soft_floor_z(anchor))<1e-5
    dist,a,b=clearance((*lo[:2],*hi[:2]))
    print('CHECK',aid,*(round(v,4) for v in (*lo,*hi)),round(dist,4),a,b)
    assert dist>=.4,(aid,dist)
    if aid in ('L-01','L-02','L-03','L-04','L-07'):
        assert hi[2]-lo[2]<=.9


def build_all(B):
    col=bpy.data.collections.new('Soft_客厅')
    bpy.context.scene.collection.children.link(col)
    anchors={a[0]:a for a in vp.SOFT_ANCHORS}
    mats=palette()
    holes=[]
    axis=(anchors['L-01'][3]+anchors['L-01'][5])*.5
    for number,label,fn in [(1,'sofa',sofa),(2,'lounge',lounge),(3,'lounge',lounge),
                            (4,'coffee',coffee),(6,'lamp',lamp),(7,'side',side),
                            (8,'olive',plant),(9,'olive',plant),(5,'rug',rug)]:
        a=anchors['L-%02d'%number]
        x,y,X,Y=a[3:7]
        xy={4:(axis,(y+Y)/2),5:(axis,(y+Y)/2),8:(x+.121,(y+Y)/2),
            9:((x+X)/2,Y-.217)}.get(number)
        piece=Piece(a,label,xy)
        fn(piece,number if fn==plant else holes)
        validate(piece.finish(col,mats),a)


def export_glb(path):
    path=os.path.abspath(path)
    os.makedirs(os.path.dirname(path),exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    # 导出用临时 PBR 材质，不改变场景中的程序纹理。
    slots=[]
    copies={}
    try:
        for obj in bpy.data.collections['Soft_客厅'].objects:
            obj.select_set(True)
            for slot in obj.material_slots:
                original=slot.material
                if original not in copies:
                    label=original.name
                    original.name='Cycles_'+label
                    m=original.copy()
                    m.name=label
                    copies[original]=m
                    nt=m.node_tree
                    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
                    for key in ('Base Color','Normal'):
                        for link in list(bs.inputs[key].links):
                            nt.links.remove(link)
                slots.append((slot,original))
                slot.material=copies[original]
        result=bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',use_selection=True,
                   export_yup=True,export_apply=True,export_animations=False,export_cameras=False,
                   export_lights=False,export_texcoords=False,export_normals=True)
        assert 'FINISHED' in result and os.path.getsize(path)<20_000_000
    finally:
        for slot,original in slots:
            slot.material=original
        for original,m in copies.items():
            label=m.name
            bpy.data.materials.remove(m)
            original.name=label
