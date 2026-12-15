"""全屋软装。单位 m，全部顶点写入世界坐标。无外部依赖。"""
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
    finish('浅橡木细纹',(.42,.26,.136),.52,4,.32,.0003,95,(9,9,.88))
    finish('象牙棉缎',(.84,.784,.674),.72,145,.11,.0013,322,sheen=.26)
    finish('细纺亚麻',(.646,.541,.412),.86,82,.23,.0017,267,(4,4,1),sheen=.15)
    finish('鼠尾草绒',(.18,.192,.101),.82,100,.16,.0012,sheen=.2)
    finish('炭黑橡胶',(.018,.016,.014),.67,60,.12,.0005)
    finish('拉丝铝',(.39,.38,.365),.26,metal=.88)
    finish('象牙釉',(.81,.762,.65),.29,coat=.32)
    finish('磨砂瓷',(.51,.46,.38),.55,18,.21,.0006)
    finish('书页',(.64,.55,.42),.88)
    finish('车漆月白',(.66,.635,.568),.255,metal=.36,coat=.8)
    finish('车漆深炭',(.046,.043,.042),.23,metal=.62,coat=.92)
    finish('车漆暖灰',(.285,.235,.186),.24,metal=.58,coat=.85)
    finish('熏黑晶面',(.011,.015,.017),.12,metal=.28,coat=.8)
    finish('灯带瓷白',(.84,.82,.76),.17,emit=.75)
    finish('远山暖灰',(.218,.236,.199),1,1,.22)
    finish('远山淡灰',(.352,.359,.321),1,.62,.11)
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
        self.z=mount_z(anchor)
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
        xy=[self.rot@Vector((x+u*(r+.0013),y+v*(r+.0013),0)) for u,v in ring]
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


def clearance(box,level):
    """同层线段到实际包围矩形的最短距离，包含斜线及跨层边在本层的端点。"""
    x,y,X,Y=box
    def point(u,v):
        return math.hypot(max(0,x-u,u-X),max(0,y-v,v-Y))
    def segment(a,b):
        l,u,v,*_=vp.NAV_NODES[a]
        r,s,t,*_=vp.NAV_NODES[b]
        if l!=level:
            return point(s,t) if r==level else math.inf
        if r!=level:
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
    assert abs(lo[2]-mount_z(anchor))<1e-5,(aid,lo[2],mount_z(anchor))
    dist,a,b=clearance((*lo[:2],*hi[:2]),l)
    print('CHECK',aid,*(round(v,4) for v in (*lo,*hi)),round(dist,4),a,b)
    assert dist>=.4,(aid,dist)
    if aid in ('L-01','L-02','L-03','L-04','L-07'):
        assert hi[2]-lo[2]<=.9


def living(mats):
    col=bpy.data.collections.new('Soft_客厅')
    bpy.context.scene.collection.children.link(col)
    anchors={a[0]:a for a in vp.SOFT_ANCHORS}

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
        for obj in soft_objects():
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

# ---- 共用几何与安装面 ----------------------------------------------------
NUT, OAK, STEEL, ALU = '胡桃木旋切','浅橡木细纹','炭灰磨砂钢','拉丝铝'
CLAY, IVORY, LINEN, WOOL = '黑陶','象牙棉缎','细纺亚麻','米白圈绒'
MOSS, DARK, TAN, LEATHER = '鼠尾草绒','炭灰羊绒','燕麦混纺','焦糖鞍革'
RUBBER, PANE, CHINA = '炭黑橡胶','熏黑晶面','象牙釉'


def mount_z(a):
    kind=vp.SOFT_KINDS[a[2]]
    return round(vp.soft_floor_z(a)+(kind[2] if len(kind)>2 else 0),5)


def soft_objects():
    return [o for c in bpy.data.collections if c.name.startswith('Soft_') for o in c.objects]


def slab(p,mat,x,y,z,w,d,h,r=.013,edge=.004,angle=0):
    """z 为下表面。圆弧侧缘和倒角分开控制。"""
    e=min(edge,r*.72,h*.36,min(w,d)*.22)
    u,v=cos(angle),sin(angle)
    rows=[]
    for t,k in ((0,e),(e,0),(h-e,0),(h,e)):
        rows.append([(x+a*u-b*v,y+a*v+b*u,z+t) for a,b in outline(w-2*k,d-2*k,r-k,3)])
    p.loft(mat,rows,caps=False)
    if z>1e-6 and not (p.anchor[2]=='library' and abs(z-round(z/.419)*.419)<.002):
        p.face(mat,p.points(rows[0][::-1]),False)
    p.face(mat,p.points(rows[-1]),False)


def disc(p,mat,x,y,z,r,h,n=24):
    e=min(.004,h*.32,r*.14)
    p.turn(mat,x,y,[(z,r-e),(z+e,r),(z+h-e,r),(z+h,r-e)],n,caps=False)
    for height,sign in ((z,-1),(z+h,1)):
        if height>1e-6:
            p.face(mat,p.points([(x+a*(r-e),y+sign*b*(r-e),height) for a,b in circle(n)]),False)


def ball(p,mat,x,y,z,rx,ry,rz,n=16):
    p.loft(mat,[[(x+rx*u*cos(t),y+ry*v*cos(t),z+rz*sin(t)) for u,v in circle(n)]
                for t in (-1.54,-1.22,-.78,-.4,0,.4,.78,1.22,1.54)])


def surface(p,mat,rows):
    last=None
    for row in rows:
        ids=p.points(row)
        if last:
            for j in range(1,len(ids)):
                p.face(mat,(last[j-1],last[j],ids[j],ids[j-1]))
        last=ids


def chair(p):
    bar=p.anchor[2]=='bar_stool'
    desk=p.anchor[2]=='desk_chair'
    r=.168 if bar else .267 if desk else .215
    h=.662 if bar else .458
    wood=OAK if desk else NUT
    for s,t in ((-1,-1),(1,-1),(-1,1),(1,1)):
        x,y=s*r*.85,t*r*.84
        disc(p,RUBBER,x,y,0,.014,.012,10)
        p.pipe(wood,[(x,y,.009),(x*.87,y*.9,h-.086),(x*.83,y*.86,h-.061)],[.014,.024,.02],10)
        if t==1 and not bar:
            p.pipe(wood,[(x*.87,y*.9,h-.083),(x*.91,r*.895,h+.235),
                         (x*.87,r*.95,h+.353)], [.016,.017,.014],10)
    if bar:
        p.pipe(STEEL,[(a*.144,b*.144,.222) for a,b in circle(24)],.009,8,True)
        disc(p,NUT,0,0,h-.087,.173,.042)
        pad(p,LEATHER,(0,0,h-.029),(.343,.343,.063),.166,.025,.008,welt='焦糖包边')
        return
    slab(p,wood,0,-.008,h-.092,2*r,2*r,.047,.091,.01)
    pad(p,LEATHER if desk else LINEN,(0,-.009,h-.025),(2*r,2*r,.07),.105,.029,.013)
    for m,dz,thick,length in ((wood,.325,.077,1.03),(LEATHER if desk else wood,.213,.14,.86)):
        rows=[]
        for j in range(19):
            k=2*j/18-1
            rows.append([(r*k*length,r*(.94-.43*k*k)+v,h+dz+w-.027*k*k)
                        for v,w in outline(.043,thick,.019,3)])
        p.loft(m,rows)


def table(p):
    tea=p.anchor[2]=='tea_table'
    w,d,h=(.976,.67,.30) if tea else (2.77,.987,.75)
    for s in (-1,1):
        x=s*w*.31
        slab(p,STEEL,x,0,0,w*.1,d*.64,.016,.024)
        for j in range(2 if not tea else 1):
            dx=(j-.5)*.145 if not tea else 0
            slab(p,NUT,x+dx,0,.013,.137 if not tea else .096,d*.70,h-.064,.047,.007)
    slab(p,NUT,0,0,h-.077,w*.89,d*.84,.046,.096,.009)
    slab(p,NUT if tea else '米灰洞石',0,0,h-.047,w,d,.047,.16 if not tea else .069,.012)


def bed(p,holes):
    aid=p.anchor[0]
    w,d={'G-01':(1.778,2.01),'A-01':(1.679,1.916),
         'M-01':(1.974,2.05),'B-01':(1.775,2.01)}[aid]
    accent={'G-01':TAN,'M-01':MOSS,'A-01':LEATHER,'B-01':DARK}[aid]
    for s in (-1,1):
        for t in (-1,1):
            x,y=s*(w/2-.205),t*(d/2-.192)
            p.foot(x,y,.043,holes)
            disc(p,NUT,x,y,.016,.046,.142)
    slab(p,NUT,0,0,.127,w-.086,d-.07,.128,.089,.012)
    pad(p,LINEN,(0,.015,.27),(w-.072,d-.043,.114),.072,.032,welt='亚麻滚边')
    pad(p,IVORY,(0,.024,.414),(w-.135,d-.074,.204),.076,.043,.014,welt='细纺亚麻')
    # 被面从床尾连续翻落，两侧与脚端使用弧形垂边。
    def cloth(u,v,lift=0):
        x=(w/2-.096)*u
        y=-d/2+.11+v*(d-.716)
        z=.579+.016*sin(8*u+3*v)*cos(6*v)+.008*sin(23*u-4*v)
        z+=.005*sin(45*u+6*v)*(.5+abs(v-.5))+.022*cos(u*pi/2)
        a=max(0,abs(u)-1)
        b=max(0,-v)
        if a:
            x=math.copysign(w/2-.096+(.079+lift*.45)*sin(a*pi/2)+.006*sin(24*v)*a,u)
            z-=.21*a**1.7
        if b:
            y=-d/2+.11-.095*sin(b*pi/2)+.005*sin(28*u)*b
            z-=.224*b**1.7*(1-.87*a)
        return (x,y,z+lift)
    us=[-2,-1.8,-1.58,-1.38,-1.17]+[j/24 for j in range(-24,25)]+[1.17,1.38,1.58,1.8,2]
    vs=[-1,-.78,-.54,-.32,-.15]+[j/27 for j in range(28)]
    surface(p,IVORY,[[cloth(u,v) for u in us] for v in vs])
    p.pipe(IVORY,[cloth(u,1) for u in us],.012,6)
    p.pipe(LINEN,[cloth(u,-1) for u in us],.006,5)
    for start,end,m in ((.77,.985,LINEN),(.09,.404,accent if accent!=LEATHER else TAN)):
        strip=[]
        for j in range(15):
            v=start+(end-start)*j/14
            strip.append([cloth(u,v+.011*sin(u*6),.013+.008*sin(pi*j/14)+.002*sin(u*24+j)) for u in us])
        surface(p,m,strip)
        for edge in (strip[0],strip[-1]):
            p.pipe(m,edge,.006,6)
    for s in (-1,1):
        x=s*(w-.14)/4
        pillow(p,IVORY,(x,d/2-.231,.693),(w-.18)*.49,.385,(-.378,s*.035,s*.034),4+s)
        pillow(p,LINEN,(x,d/2-.448,.661),(w-.224)*.47,.321,(-.49,-s*.052,s*.05),2+s)
    pillow(p,accent,(0,d/2-.653,.667),w*.42,.235,(-.322,.019,.023),7)


def carpet(p,holes):
    # 主卧地毯与床共轴，裁切两只床尾支脚。
    loops=[outline(1.978-2*k,2.74-2*k,.119-k,6) for k in (0,.019,.066,.079)]
    p.loft('褐灰平织',[[(x,y,z) for x,y in loops[0]] for z in (0,.011)],False)
    for a,b,m in zip(loops,loops[1:],('褐灰平织','原色羊毛','羊毛本白')):
        p.loft(m,[[(x,y,.011) for x,y in r] for r in (a,b)],False,smooth=False)
    verts,faces=[],[]
    for loop in [loops[-1]]+[[(x-p.x,y-p.y) for x,y in ring] for ring in holes if ring[0][1]<4.6]:
        faces.append(list(range(len(verts),len(verts)+len(loop))))
        verts.extend(map(Vector,loop))
    v,_,f,_,_,src=delaunay_2d_cdt(verts,[],faces,1,1e-7)
    ids=p.points([(x,y,.011) for x,y in v])
    for tri,origin in zip(f,src):
        if list(origin)==[0]:
            p.face('原色羊毛',[ids[i] for i in tri],False)


def drapes(p):
    a=p.anchor
    w,d=sorted((a[5]-a[3],a[6]-a[4]),reverse=True)
    h=vp.SOFT_KINDS[a[2]][1]-.0011
    track=a[2] in ('drape6','sheer','veil','guest_drape')
    if track:
        slab(p,STEEL,0,0,h-.016,w-.008,.018,.016,.004,.001)
    n=max(4,round(w/.103))
    # 逐幅压褶，顶部收紧，帘脚微张；帘布不使用透射材质。
    rows=[]
    for i in range(15):
        t=i/14
        row=[]
        for j in range(n*9+1):
            u=j/(n*9)
            ang=tau*u*n+.25*sin(t*4+u*8)
            x=(u-.5)*(w-.012)*(1-.087*t)+.009*t*sin(t*4+u*9)
            y=d*(.359*sin(ang)+.069*sin(2*ang)+.049*cos(9*u+t*6))
            z=t*(h-(.015 if track else 0))+.004*(1-t)*(1+cos(ang))
            row.append((x,y,z))
        rows.append(row)
    # 让最低褶边准确落到帘底标高
    low=min(z for x,y,z in rows[0])
    rows[0]=[(x,y,z-low) for x,y,z in rows[0]]
    surface(p,'细纺亚麻' if a[2] not in ('sheer','veil') else IVORY,rows)
    p.pipe('亚麻滚边',rows[0],.0018,4)
    p.v=[(x,y,max(z,0)) for x,y,z in p.v]


# ---- 小件陈设 -------------------------------------------------------------
def vessel(p,x,y,z,h,r,mat=CLAY,stem=False):
    profile=[(0,.51),(.04,.60),(.22,.87),(.47,1),(.59,.958),(.73,.73),
             (.84,.35),(.97,.32),(1,.34),(1,.26),(.91,.252),(.76,.29)]
    p.turn(mat,x,y,[(z+t*h,r*f) for t,f in profile],24,caps=False)
    if stem:
        for i in range(4):
            a=i*2.39
            path=[(x+cos(a)*r*1.95*k*k,y+sin(a)*r*1.47*k*k,z+h*(.91+k*(1.21-i*.124)))
                  for k in (0,.25,.5,.75,1)]
            p.pipe('枝皮',path,[.003,.003,.002,.0018,.001],5)
            for j in range(1,12):
                t=j/12
                b=j*2.4+i
                c=Vector(path[int(4*t)]).lerp(Vector(path[int(4*t)+1]),4*t%1)
                u=Vector((cos(b),sin(b),.62))*r*.63
                v=Vector((-sin(b),cos(b),.21))*r*.14
                ids=p.points([c,c+.47*u-v,c+.51*u+Vector((0,0,.012)),c+.47*u+v,c+u])
                for tri in ((0,1,2),(0,2,3),(3,2,4),(2,1,4)):
                    p.face('橄榄叶'+str((j+i)%4),[ids[k] for k in tri])


def bowl(p,x,y,z,r,h,mat):
    p.turn(mat,x,y,[(z+h*a,r*b) for a,b in [(0,.39),(.08,.42),(.2,.67),(.43,.85),
           (.93,1),(1,.99),(1,.936),(.5,.789),(.27,.61),(.22,.32)]],28,caps=False)
    p.face(mat,p.points([(x+u*r*.32,y+v*r*.32,z+h*.22) for u,v in circle(28)]),False)


def still_life(p):
    kind=p.anchor[2]
    if kind=='lamp':
        disc(p,'米灰洞石',0,0,0,.079,.039)
        p.turn(NUT,0,0,[(.035,.053),(.063,.048),(.144,.023),(.18,.022)],20)
        ball(p,'暖白纸绢',0,0,.248,.101,.101,.111,28)
        disc(p,STEEL,0,0,.355,.019,.006)
    elif kind=='folio':
        for j,m in enumerate((DARK,TAN,IVORY)):
            z=j*.031
            slab(p,m,-.207,0,z,.331,.258,.033,.007,.002,j*.094)
            slab(p,'书页',-.202,0,z+.004,.329,.259,.023,.004,.001,j*.094)
        bowl(p,.225,0,0,.173,.082,CLAY)
    elif kind=='tableware':
        for x in (-.85,0,.85):
            for s in (-1,1):
                y=s*.291
                bowl(p,x,y,0,.139,.026,CHINA)
                bowl(p,x,y,.015,.085,.045,'磨砂瓷')
                for u in (-1,1):
                    slab(p,ALU,x+u*.174,y,0,.013,.185,.005,.006,.001)
                    ball(p,ALU,x+u*.174,y-s*.093,.009,.013,.027,.008,10)
                bowl(p,x+.202,y-s*.172,0,.04,.077,CLAY)
        vessel(p,-.194,.006,0,.28,.087,'粗砂陶',True)
        vessel(p,.157,0,0,.17,.073,CLAY)
    elif kind=='tea':
        slab(p,NUT,0,0,0,.615,.351,.019,.045)
        for x in (-.205,.205):
            bowl(p,x,0,.019,.058,.055,CHINA)
        vessel(p,0,0,.019,.135,.087,CLAY)
        disc(p,CLAY,0,0,.153,.036,.012)
        ball(p,NUT,0,0,.172,.013,.013,.013)
        p.pipe(CLAY,[(0,-.065,.068),(0,-.109,.101),(0,-.13,.144)],[.023,.017,.012],12)
        p.pipe(NUT,[(.077*cos(t),0,.099+.113*sin(t)) for t in [j*pi/14 for j in range(15)]],.007,7)
    elif kind=='ikebana':
        vessel(p,0,0,0,.407,.109,CLAY,True)
    elif kind=='vase':
        vessel(p,0,0,0,.404,.123,CLAY)
    elif kind=='bowl':
        bowl(p,0,0,0,.201,.094,'磨砂瓷')
        for u,v in circle(6):
            ball(p,MOSS,.099*u,.099*v,.086,.047,.046,.052)
        ball(p,'橄榄亚麻',0,0,.108,.054,.054,.059)
    elif kind=='soap':
        for i in (-1,1):
            x=i*.052
            h=.132+i*.019
            disc(p,CLAY if i<0 else '磨砂瓷',x,0,0,.041,h)
            disc(p,STEEL,x,0,h-.002,.017,.028)
            slab(p,STEEL,x+.012,0,h+.023,.053,.014,.009,.006,.002)
    elif kind=='deskset':
        slab(p,LEATHER,0,0,0,.819,.423,.006,.026,.001)
        for j,m in enumerate((DARK,IVORY)):
            slab(p,m,.074,0,.005+j*.016,.311,.224,.017,.014,.002,-.16)
        disc(p,CLAY,-.594,0,0,.099,.029)
        p.pipe(STEEL,[(-.594,0,.025),(-.594,0,.375),(-.504,0,.419),(-.324,0,.419)],.008)
        p.turn(STEEL,-.324,0,[(.328,.105),(.348,.098),(.415,.051),(.429,.014)],24)
        disc(p,'暖白纸绢',-.324,0,.324,.098,.007)
        vessel(p,.569,.063,0,.168,.065,'磨砂瓷',True)


def art(p):
    a=p.anchor
    w,d=sorted((a[5]-a[3],a[6]-a[4]),reverse=True)
    h=vp.SOFT_KINDS[a[2]][1]
    slab(p,NUT,0,.007,0,w-.004,d-.018,h,.005,.001)
    front=-d/2
    slab(p,IVORY,0,front+.014,.016,w-.038,.006,h-.032,.002,.0007)
    # 以圆形、山脊和纸本留白构成抽象风景。图层按深度分开。
    k=ord(a[0][0])
    def layer(mat,pts,i):
        p.face(mat,p.points([(u*w,front+.009-.0016*i,v*h) for u,v in pts]),False)
    if a[0] in ('D-08','B-05'):
        for j,(u,v,r,m) in enumerate([(-.182,.51,.20,TAN),(.056,.47,.184,CLAY),(.273,.63,.094,MOSS)]):
            layer(m,[(u+r*x,v+r*w/h*y) for x,y in circle(52)],1+j)
        layer(LEATHER,[(-.338,.315),(.305,.315),(.305,.327),(-.338,.327)],4)
        return
    if a[0]=='M-05':
        for j,m in enumerate([TAN,CLAY,MOSS]):
            left=-.39+.27*j
            layer(m,[(left,.13),(left+.231,.13)]+
                  [(left+.116+.115*cos(t),.50+.1*(j%2)+.20*sin(t)) for t in [b*pi/24 for b in range(25)]],j+1)
        return
    layer(LEATHER,[(.175+.109*u,.68+.109*w/h*v) for u,v in circle(56)],1)
    for i,m in enumerate((TAN,MOSS if k%2 else '粗砂陶',CLAY)):
        vertices=[(-.433,.108),(.433,.108)]
        for j in range(45):
            u=.433-.866*j/44
            v=.486-.109*i+.093*sin(6*u+k*.4+i*1.81)+.053*cos(13*u-i+2)
            vertices.append((u,v))
        layer(m,vertices,2+i)


def library(p):
    rnd=random.Random(35)
    s0,s1=vp.STUDY_SHELF
    f=(s1-s0)/5.05          # 书架变窄时，每格里的书按比例收
    for i in (0,2,3,5):
        for k in range(4):
            left=s0+i*(s1-s0)/6+.064*f-p.x
            z=k*(2.90-.78-.025)/5+(.0012 if k else 0)
            if (i+k)%4==0:
                vessel(p,left+.283*f,0,z,.298,.111,CLAY if k%2 else '磨砂瓷')
                continue
            x=left+.018*f
            for j in range(rnd.randint(6,12)):
                w=rnd.uniform(.025,.055)*f
                h=rnd.uniform(.219,.346)
                m=rnd.choice([DARK,IVORY,LINEN,NUT,MOSS,'粗砂陶'])
                slab(p,m,x,0,z,w,.222,h,.004,.001)
                for t in (.034,.048,h-.036):
                    ids=p.points([(x+u*w,-.112,z+t+v) for u,v in [(-.36,0),(.36,0),(.36,.004),(-.36,.004)]])
                    p.face('书页' if m!=IVORY else CLAY,ids,False)
                x+=w+.005*f
            if x<left+.53*f:
                for j in range(3):
                    slab(p,(IVORY,DARK,TAN)[j],left+.614*f,0,z+j*.035,.198*f,.228,.034,.006,.002)


def coats(p):
    for ix in range(2):
        for j in range(6):
            x=(ix-.5)*.825+(j-2.5)*.112
            m=(IVORY,LINEN,TAN,MOSS,DARK,DARK)[(j+ix)%6]
            p.pipe(ALU,[(x,-.021,1.03),(x,-.022,1.055),(x,0,1.067),(x,.023,1.056),
                        (x,.021,1.012),(x,0,.995),(x,0,.953)],.0028,6)
            p.pipe(OAK,[(x,-.199,.858),(x,0,.964),(x,.199,.858)],.009,6)
            hem=.027*j+.013*ix
            rings=[]
            for z,breadth,depth in [(hem,.054,.229),(.34,.047,.21),(.74,.05,.218),(.85,.054,.213),(.938,.042,.073),(.967,.037,.06)]:
                rings.append([(x+u*breadth*(.89+.099*cos(17*v+ix)),v*depth,z+.007*sin(7*v)*min(z,1)) for u,v in circle(22)])
            p.loft(m,rings,False)
            p.pipe(m,[(x,-.21,.838),(x,-.224,.704),(x,-.206,hem+.12)],[.037,.034,.027],8)


def build_all(B):
    mats=palette()
    living(mats)
    holes=[]
    for index,a in enumerate(vp.SOFT_ANCHORS[9:],10):
        aid,level,k,x,y,X,Y,facing,room=a
        col=bpy.data.collections.get('Soft_'+room)
        if not col:
            col=bpy.data.collections.new('Soft_'+room)
            bpy.context.scene.collection.children.link(col)
        pos={'S-02':(3.911,6.424),'M-03':(5.60,3.20),'A-01':(1.7,16.658)}
        p=Piece(a,k,pos.get(aid))
        if k in ('dining_chair','bar_stool','desk_chair'):
            chair(p)
        elif k in ('tea_table','dining_table'):
            table(p)
        elif k=='armchair':
            lounge(p,[])
            if aid=='S-02':
                p.v=[(u,v*.735,z) for u,v,z in p.v]
        elif k=='floor_cushion':
            pad(p,MOSS,(0,0,.049),(.475,.465,.082),.081,.039,.008,welt='亚麻滚边')
        elif k=='bed':
            bed(p,holes if aid=='M-01' else [])
        elif k=='rug':
            carpet(p,holes)
        elif k in ('drape','drape2','drape6','sheer','veil','guest_drape'):
            drapes(p)
        elif k in ('art','print'):
            art(p)
        elif k=='library':
            library(p)
        elif k=='coats':
            coats(p)
        elif k in ('lamp','folio','tableware','vase','tea','ikebana','bowl','soap','deskset'):
            still_life(p)
        elif k in ('sun_lounger','outdoor_sofa'):
            outside(p)
        elif k=='cinema_sofa':
            cinema(p)
            p.v=[(x,y*.914,z) for x,y,z in p.v]
        elif k in ('treadmill','weight_bench','yoga_mat'):
            fitness(p)
        elif k=='car':
            car(p)
        elif k=='grove':
            grove(p)
        elif k=='ridge':
            ridge(p)
        else:
            raise KeyError(k)
        if k in ("floor_cushion","coats"):
            base=min(v[2] for v in p.v)
            p.v=[(u,v,z-base) for u,v,z in p.v]
        obj=p.finish(col,mats)
        validate(obj,a)


# ---- 庭院家具、影音室和训练区 -------------------------------------------
def cinema(p):
    m=DARK
    for i in range(4):
        x=(i-1.5)*.91
        slab(p,RUBBER,x,0,0,.68,.704,.136,.079,.016)
        pad(p,m,(x,-.045,.217),(.758,.778,.199),.082,.051)
        pad(p,m,(x,-.076,.376),(.752,.695,.17),.081,.06,.024,welt=CLAY)
        pad(p,m,(x,.267,.684),(.774,.757,.2),.122,.081,.027,pi/2-.164,CLAY)
        pad(p,'炭灰磨砂钢',(x,.235,.951),(.612,.255,.165),.082,.063,.016,pi/2-.163)
        pad(p,m,(x,.151,.947),(.605,.257,.105),.08,.043,.012,pi/2-.163,CLAY)
        pad(p,m,(x,-.372,.29),(.706,.276,.104),.073,.046,.017,pi/2+.08)
    for j in range(5):
        x=(j-2)*.91
        slab(p,NUT,x,.008,.075,.132,.756,.455,.052,.014)
        pad(p,m,(x,-.006,.559),(.149,.744,.088),.069,.035,.009)
        disc(p,STEEL,x,-.226,.607,.061,.012)
        disc(p,RUBBER,x,-.226,.617,.051,.006)


def outside(p):
    lounger=p.anchor[2]=='sun_lounger'
    w,d=(.682,1.945) if lounger else (2.56,.886)
    for s in (-1,1):
        for t in (-1,1):
            x,y=s*(w/2-.068),t*(d/2-.119)
            slab(p,OAK,x,y,0,.062,.063,.20)
        slab(p,OAK,s*(w/2-.052),0,.161,.082,d,.087)
    for j in range(19 if lounger else 10):
        y=(j-(9 if lounger else 4.5))*(.1 if lounger else .086)
        slab(p,OAK,0,y,.216,w-.017,.079,.048,.014)
    if lounger:
        pad(p,IVORY,(0,-.325,.313),(.631,1.254,.122),.067,.044,.017,welt='亚麻滚边')
        pad(p,IVORY,(0,.59,.424),(.633,.672,.125),.058,.042,.013,.354,'亚麻滚边')
        pad(p,MOSS,(0,.761,.574),(.492,.203,.084),.053,.034,.016,.354)
        for s in (-1,1):
            p.pipe(STEEL,[(s*.251,.547,.248),(s*.251,.804,.432)],.014,8)
    else:
        for j in (-1,0,1):
            pad(p,LINEN,(j*.792,-.04,.334),(.785,.773,.164),.074,.052,.015,welt=IVORY)
            pad(p,IVORY,(j*.792,.218,.58),(.786,.454,.17),.073,.055,.025,pi/2-.248,'亚麻滚边')
        for j in range(17):
            slab(p,OAK,(j-8)*.147,.396,.257,.073,.044,.41)
        slab(p,OAK,0,.394,.644,2.51,.082,.059)
        for s in (-1,1):
            slab(p,OAK,s*1.232,0,.535,.097,.816,.052)
            for t in (-1,1):
                slab(p,OAK,s*1.232,t*.339,.26,.057,.06,.287)
            pillow(p,MOSS,(s*.966,-.067,.581),.324,.32,(-.29,-s*.105,-s*.235),5+s)


def fitness(p):
    if p.anchor[2]=='yoga_mat':
        # 看房点位于展开毯中央，沿南端平放一段，其余卷绕在同一连续曲面上。
        rows=[]
        for i in range(134):
            if i<6:
                y,z=.845-i*.061,.00015*(i-3)**2
            else:
                t=(i-6)*.205
                r=.058-.00162*t
                y=.54-r*sin(t)
                z=.058-r*cos(t)
            rows.append([(-.329,y,z),(.329,y,z)])
        surface(p,MOSS,rows)
        surface(p,MOSS,[[(x,y,z+.003) for x,y,z in row] for row in rows][::-1])
        for s in (0,1):
            surface(p,'橄榄亚麻',[[row[s],(row[s][0],row[s][1],row[s][2]+.003)] for row in rows])
        # N 朝向旋转后，卷毯位于南端。
        return
    if p.anchor[2]=='weight_bench':
        for y in (-.579,.579):
            slab(p,STEEL,0,y,.017,.546,.084,.062)
            for s in (-1,1):
                slab(p,RUBBER,s*.239,y,0,.094,.106,.054)
            slab(p,STEEL,0,y,.071,.082,.093,.298)
        slab(p,STEEL,0,.01,.297,.082,1.345,.067)
        for d,y in ((.456,-.49),(.94,.228)):
            pad(p,DARK,(0,y,.396),(.387,d,.108),.048,.035,.01,welt='亚麻滚边')
        for s in (-1,1):
            p.pipe(ALU,[(s*.037,.285,.321),(s*.037,.537,.142),(s*.037,.575,.142)],.022,8)
        return
    for s in (-1,1):
        for t in (-1,1):
            disc(p,RUBBER,s*.314,t*.836,0,.054,.067)
        slab(p,STEEL,s*.337,0,.052,.088,1.897,.129,.043,.014)
        p.pipe(STEEL,[(s*.341,-.589,.128),(s*.332,-.741,.962),(s*.317,-.704,1.091)],.038,10)
        p.pipe(RUBBER,[(s*.336,-.732,.95),(s*.342,-.281,.964)],.028,10)
    slab(p,RUBBER,0,.063,.064,.623,1.74,.092,.044,.017)
    slab(p,STEEL,0,-.793,.082,.735,.287,.146,.059,.025)
    for j in range(12):
        slab(p,CLAY,0,-.895+j*.016,.227,.421,.009,.003,.003,.0008)
    slab(p,STEEL,0,-.671,1.063,.734,.245,.073,.042,.013)
    pad(p,RUBBER,(0,-.718,1.22),(.519,.298,.056),.038,.017,pi*0,-1.17)
    pad(p,PANE,(0,-.684,1.232),(.465,.237,.015),.024,.005,0,-1.17)
    for s in (-1,1):
        disc(p,CLAY,s*.294,-.666,1.134,.05,.012)


# ---- 无品牌车型。轴距、车顶与前后悬根据车位定义 ---------------------------
def car(p):
    typ=int(p.anchor[0][-1])-1
    paint=('车漆月白','车漆深炭','车漆暖灰')[typ]
    high=(0,.136,-.065)[typ]
    wheel=.333+high*.103
    wheelbase=1.378
    arch=wheel+.051
    def width(y):
        return .872-.157*(abs(y)/2.28)**7+.019*cos(y*4.5)
    def hood(y):
        return .848+high*.55-.182*(max(0,-y)/2.27)**4-.096*(max(0,y)/2.27)**5
    def base(y):
        gap=abs(abs(y)-wheelbase)
        return wheel+sqrt(max(0,arch**2-gap**2)) if gap<arch else .197
    ys=sorted(set([j*2.268/32 for j in range(-32,33)]+
              [s*(wheelbase+arch*cos(j*pi/24)) for s in (-1,1) for j in range(25)]))
    body=[]
    for y in ys:
        w=width(y)
        z=hood(y)
        b=base(y)
        z=max(z,b+.068)
        section=[(0,b),(.945*w,b),(.993*w,b+.022),(w,max(b+.032,z-.162)),
                 (.991*w,z-.024),(.941*w,z+.022),(.789*w,z+.053),(.35*w,z+.074)]
        body.append([(x,y,t) for x,t in section+[(0,z+.076)]+[(-x,t) for x,t in section[1:][::-1]]][::-1])
    p.loft(paint,body)
    # 引擎盖压线、窗框、车顶与 A/B/C 柱
    sections=[(-1.177,.784,.903),(-1.083,.784,.967),(-.523,.695,1.359+high),
              (-.377,.665,1.411+high),(-.167,.645,1.439+high),(.58,.642,1.444+high),
              (1.00,.686,1.378+high),(1.569,.776,1.017+high*.39),(1.792,.78,.892)]
    if typ==1:
        sections[6:8]=[(1.253,.679,1.41+high),(1.796,.765,1.108+high)]
        sections[-1]=(1.955,.78,.88)
    def cabin(y,w,z):
        outline1=[(0,.733),(.79,.757),(.838,.857),(.825,.889),(w,z-.025),
                  (w-.045,z+.009),(w*.66,z+.033)]
        return [(x,y,t) for x,t in (outline1+[(0,z+.045)]+[(-x,t) for x,t in outline1[1:][::-1]])[::-1]]
    p.loft(PANE,[cabin(*s) for s in sections])
    roof=[]
    for y,w,z in sections[3:7]:
        roof.append([(w*u,y,z+.055-.045*u*u) for u in (1,.86,.5,0,-.5,-.86,-1)]+
                    [(-w,y,z-.041),(w,y,z-.041)])
    p.loft(paint,roof)
    for s in (-1,1):
        for rng in (sections[:4],sections[5:]):
            p.pipe(paint,[(s*w,y,z-.017) for y,w,z in rng],.037,8)
        p.pipe(STEEL,[(s*.83,.144,.885),(s*.662,.144,1.43+high)],.038,8)
        p.pipe(ALU,[(s*.837,-1.059,.886),(s*.843,.76,.893),(s*.814,1.41,.941)],.008,6)
        for y in (.009,1.151):
            slab(p,STEEL,s*(width(y)+.001),y,.737+high*.46,.028,.179,.028,.012,.005)
        p.pipe(STEEL,[(s*.78,-.794,.904),(s*.888,-.751,.97)],.026)
        ball(p,paint,s*.877,-.762,.994,.066,.113,.047)
        ball(p,PANE,s*.873,-.698,.997,.057,.055,.036)
        slab(p,STEEL,s*.855,0,.169,.089,1.923,.081,.033,.012)
        for y in (-.963,.15,.96):
            p.pipe(STEEL,[(s*(width(y)*.993),y,.226),(s*width(y),y,.611),
                          (s*(width(y)*.988),y,.847+high*.5)],.0035,4)
        for ax in (-wheelbase,wheelbase):
            # 轮胎使用封闭旋转截面，轮辐和轮心分层。
            def spin(m,prof,n=36):
                rows=[[(s*x,ax+u*r,wheel+v*r) for u,v in circle(n)] for x,r in prof]
                p.loft(m,rows if s>0 else rows[::-1],False)
            spin(RUBBER,[(.68,wheel*.68),(.681,wheel-.04),(.714,wheel-.006),
                         (.74,wheel),(.849,wheel),(.871,wheel-.017),(.879,wheel-.05),(.88,wheel*.68)])
            spin(ALU,[(.814,.22),(.879,.235),(.886,.225),(.886,.211),(.866,.202)])
            spin(STEEL,[(.81,.001),(.821,.201),(.87,.204)])
            spin(ALU,[(.871,.001),(.89,.039),(.882,.052)])
            for u,v in circle(10):
                p.pipe(ALU,[(s*.883,ax+.036*u,wheel+.036*v),(s*.877,ax+.148*u-.023*v,wheel+.148*v+.023*u),
                            (s*.88,ax+.218*u,wheel+.218*v)],[.017,.013,.009],6)
            points=[]
            for j in range(29):
                t=j*pi/28
                y=ax+arch*cos(t)
                points.append((s*width(y)*.982,y,wheel+arch*sin(t)+.004))
            p.pipe(STEEL,points,.012,6)
        p.pipe('灯带瓷白',[(s*.386,-2.274,.573),(s*.649,-2.273,.587),
                    (s*.764,-2.108,.632),(s*.832,-1.94,.705)],.023,8)
        p.pipe('车漆暖灰',[(s*.255,2.269,.64),(s*.621,2.271,.662),(s*.795,2.04,.74)],.029,8)
    slab(p,STEEL,0,-2.269,.248,1.272,.051,.211,.024,.009)
    for j in range(6):
        slab(p,ALU,0,-2.296,.255+j*.032,1.136,.013,.006,.003,.001)
    for s in (-1,1):
        slab(p,STEEL,0,2.247*s,.177,1.424,.113,.064,.05,.014)
        slab(p,'磨砂瓷',0,2.309*s,.314,.407,.023,.121,.011)
    # 调整车宽，使相邻车身及后视镜之间留出通道。
    p.v=[(x*.992,y,max(0,z)) for x,y,z in p.v]


def grove(p):
    """骨架逐级分叉，树冠由连续的弯曲叶簇组成。"""
    rnd=random.Random(int(p.anchor[0][-2:])*557)
    a=p.anchor
    W,D=a[5]-a[3],a[6]-a[4]
    along=W>D
    length=max(W,D)
    r=min(W,D)*.462
    n=max(2,round(length/(r*1.91)))
    def clip(v):
        return (W*.49*math.tanh(v.x/(W*.49)) if abs(v.x)>W*.49 else v.x,
                D*.49*math.tanh(v.y/(D*.49)) if abs(v.y)>D*.49 else v.y,max(.018,v.z))
    def tuft(c,size,count):
        for _ in range(count):
            t=rnd.random()*tau
            dx=Vector((cos(t),sin(t),rnd.uniform(-.9,.91)))
            q=c+dx*size*rnd.uniform(.12,.84)
            span=Vector((-sin(t),cos(t),rnd.uniform(-.61,.61)))*size*rnd.uniform(.128,.242)
            mid=q+dx*size*.32
            top=q+dx*size*.71+Vector((0,0,rnd.uniform(-.24,.049)*size))
            ids=p.points([clip(i) for i in (q,mid-span,mid+Vector((0,0,.049*size)),mid+span,top)])
            m='橄榄叶'+str(rnd.choice((0,1,1,2,3)))
            p.face(m,[ids[j] for j in (0,1,4,2)])
            p.face(m,[ids[j] for j in (0,2,4,3)])
    for i in range(n):
        u=(i+.5)/n-.5
        offset=u*length
        origin=Vector((offset,0,0) if along else (0,offset,0))
        h=rnd.uniform(2.95,4.82)
        if i%3==0:
            h*=.75
        trunk=[origin+Vector((.108*sin(t*4),-.077*t*t,t*h)) for t in (0,.22,.41,.61,.83,.96)]
        p.pipe('枝皮',trunk,[.082,.063,.049,.037,.021,.006],7)
        for j in range(15):
            t=j*2.399+i
            k=j/15
            b=trunk[2] if j<6 else trunk[3] if j<12 else trunk[4]
            ray=Vector((cos(t),sin(t),0))
            end=origin+ray*(r*rnd.uniform(.43,.746)*(1-.51*k))+Vector((0,0,h*(.52+.465*k)))
            bend=b.lerp(end,.51)+Vector((.024,-.051,-.096))
            p.pipe('枝皮',[b,bend,end],[.024,.014,.004],5)
            for s in (-1,1):
                twig=end+Vector((-s*ray.y*.273,s*ray.x*.273,rnd.uniform(-.133,.242)))
                p.pipe('枝皮',[bend,twig],[.009,.003],4)
                tuft(twig,r*.378,30)
            tuft(end,r*.4,21)
        for j in range(7):
            x=rnd.uniform(-.83,.83)
            y=rnd.uniform(-.77,.77)
            tuft(origin+Vector((x,y,.244)),.403,38)
    p.v=[(max(-W*.49,min(W*.49,x)),max(-D*.49,min(D*.49,y)),max(0,z)) for x,y,z in p.v]


def ridge(p):
    a=p.anchor
    w,d=a[5]-a[3],a[6]-a[4]
    seed=int(a[0][-1])
    for i in range(2):
        rows=[]
        for k in range(11):
            v=k/10
            ring=[]
            for j in range(105):
                u=j/104
                x=(u-.5)*w
                y=d*(.46-.48*i-.47*v)
                z=(.53+.15*sin(16*u+seed+i)+.1*sin(31*u+i)+.045*sin(75*u+v*4)+
                   .011*cos(u*304))*(10+6*i)*sin(pi*v)**.7
                if seed==7:
                    x,y=-y*w/d,x*d/w
                elif seed==8:
                    x,y=y*w/d,-x*d/w
                ring.append((x,y,z))
            rows.append(ring[::-1])
        surface(p,'远山暖灰' if i==0 else '远山淡灰',rows)

