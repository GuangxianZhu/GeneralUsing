import sys, math,json,struct,heapq
from pathlib import Path
sys.path.insert(0,'plan')
import villa_plan as vp
data=json.loads(Path("web/assets/villa_data.json").read_text("utf8"))
g=Path('web/assets/soft.glb').read_bytes()
assert g[:4]==b'glTF' and len(g)==struct.unpack_from('<I',g,8)[0] and len(g)<=20_000_000
m=json.loads(g[20:20+struct.unpack_from('<I',g,12)[0]])
boxes={}
for obj in m['nodes']:
    aid=obj['name'][:4]
    a=next(a for a in vp.SOFT_ANCHORS if a[0]==aid)
    assert not any(k in obj for k in ('rotation','scale','matrix','translation'))
    acc=[m['accessors'][p['attributes']['POSITION']] for p in m['meshes'][obj['mesh']]['primitives']]
    x,z,v=map(min,zip(*(b['min'] for b in acc)))
    X,Z,V=map(max,zip(*(b['max'] for b in acc)))
    y,Y=-V,-v
    assert x>=a[3] and y>=a[4] and X<=a[5] and Y<=a[6] and abs(z-vp.soft_floor_z(a))<1e-5
    boxes[aid]=(x,y,X,Y)
assert len(boxes)==9
nodes={n['id']:(*n['pos'],data['levels'][n['level']]['z']+.02) for n in data['nav']['nodes']}
adj={k:[] for k in nodes}
closest=(math.inf,None,None)
for a,b in data['nav']['edges']:
    p,q=nodes[a],nodes[b]
    length=math.dist(p[:2],q[:2])+1.5*abs(p[2]-q[2])
    adj[a].append((length,b))
    adj[b].append((length,a))
    steps=math.ceil(length/.01)
    for i in range(steps+1):
        u,v,h=[val+(end-val)*i/steps for val,end in zip(p,q)]
        if h>2.16 or h+1.8<.02:continue
        for aid,(x,y,X,Y) in boxes.items():
            distance=math.hypot(max(0,x-u,u-X),max(0,y-v,v-Y))
            closest=min(closest,(distance,aid,(a,b)))
            assert distance>=.4
tour=[t['node'] for t in data['tour']]
for a,b in zip(tour,tour[1:]):
    pending=[(0,a)]
    seen=set()
    while pending:
        d,t=heapq.heappop(pending)
        if t in seen: continue
        seen.add(t)
        if t==b:break
        for cost,n in adj[t]:
            if n not in seen:heapq.heappush(pending,(d+cost,n))
    assert b in seen
print('Route stops, total edges, closest, size:',len(tour),len(data['nav']['edges']),closest,len(g))
print('Circulation between coffee and chairs, coffee and sofa, sofa and cabinet:',boxes['L-02'][0]-boxes['L-04'][2],boxes['L-01'][1]-boxes['L-04'][3],17.24-boxes['L-01'][3])
print('Remaining IDs:',','.join(a[0] for a in vp.SOFT_ANCHORS if a[0] not in boxes))
