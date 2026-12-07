# gen.py <dir>: seeded inputs for Geo.java
import random, sys, os
d=sys.argv[1]; os.makedirs(d,exist_ok=True); r=random.Random(17)
def w(x,y): return "POINT (%.6f %.6f)"%(x,y)
shapes={
 "box_mid":"POLYGON ((0 40, 10 40, 10 50, 0 50, 0 40))",
 "hole":"POLYGON ((-30 -30, 30 -30, 30 30, -30 30, -30 -30), (-10 -10, 10 -10, 10 10, -10 10, -10 -10))",
 "tiny":"POLYGON ((12.3 41.7, 12.3001 41.7, 12.3001 41.7001, 12.3 41.7001, 12.3 41.7))",
 "huge":"POLYGON ((-179 -85, 179 -85, 179 85, -179 85, -179 -85))",
 "anti_east":"POLYGON ((170 -10, 180 -10, 180 10, 170 10, 170 -10))",
 "anti_west":"POLYGON ((-180 -10, -170 -10, -170 10, -180 10, -180 -10))",
 "anti_cross":"POLYGON ((170 -10, 190 -10, 190 10, 170 10, 170 -10))",
 "anti_multi":"MULTIPOLYGON (((170 -10, 180 -10, 180 10, 170 10, 170 -10)), ((-180 -10, -170 -10, -170 10, -180 10, -180 -10)))",
 "polar_n":"POLYGON ((-180 80, 180 80, 180 90, -180 90, -180 80))",
 "polar_s":"POLYGON ((-180 -90, 180 -90, 180 -80, -180 -80, -180 -90))",
 "equator":"POLYGON ((-20 -1, 20 -1, 20 1, -20 1, -20 -1))",
 "bowtie":"POLYGON ((0 0, 10 10, 10 0, 0 10, 0 0))",
 "triangle":"POLYGON ((50 20, 60 20, 55 30, 50 20))",
 "nested_hole_touch":"POLYGON ((70 0, 80 0, 80 10, 70 10, 70 0), (70 2, 75 2, 75 5, 70 5, 70 2))",
}
import shapely.wkt as sw
pts=[]
for _ in range(1500): pts.append((r.uniform(-180,180),r.uniform(-90,90)))
for _ in range(500): pts.append((r.uniform(-12,12),r.uniform(-12,12)))
for _ in range(300): pts.append((r.choice([-1,1])*r.uniform(165,180),r.uniform(-12,12)))
for _ in range(200): pts.append((r.uniform(-180,180),r.choice([-1,1])*r.uniform(78,90)))
pts+= [(180,0),(-180,0),(180,5),(-180,5),(0,90),(0,-90),(100,90),(-100,-90),(0,0),(180,90),(180,-90)]
for n,s in shapes.items():  # every vertex, edge midpoint
    g=sw.loads(s); polys=[g] if g.geom_type=="Polygon" else list(g.geoms)
    for p in polys:
        for ring in [p.exterior]+list(p.interiors):
            c=list(ring.coords)
            for a,b in zip(c,c[1:]):
                pts.append(a); pts.append(((a[0]+b[0])/2,(a[1]+b[1])/2))
pts+= [(12.30005,41.70005),(12.3,41.7),(12.3001,41.7001),(72,3),(75,3),(74.9999,3.5)]
pts=[(round(x,6),round(y,6)) for x,y in pts if abs(x)<=180 and abs(y)<=90]
open(d+"/pts.tsv","w").write("".join("%d\t%s\n"%(i,w(x,y)) for i,(x,y) in enumerate(pts)))
n=len(pts); ids=list(range(n)); r.shuffle(ids)
dele=ids[:n//10]; mv=ids[n//10:n//5]
open(d+"/del.txt","w").write("".join("%d\n"%i for i in dele))
upd=[]
for i in mv:
    x,y=(r.uniform(-12,12),r.uniform(-12,12)) if r.random()<.5 else (r.choice([-1,1])*r.uniform(170,180),r.uniform(-12,12))
    upd.append((i,round(x,6),round(y,6)))
open(d+"/upd.tsv","w").write("".join("%d\t%s\n"%(i,w(x,y)) for i,x,y in upd))
open(d+"/shapes.tsv","w").write("".join("%s\t%s\n"%kv for kv in shapes.items()))
inv=["POINT (10 95)","POINT (10 -91)","POINT (181 0)","POINT (200 10)","POINT (-200 10)"]
open(d+"/invalid.tsv","w").write("".join("%d\t%s\n"%(100000+i,s) for i,s in enumerate(inv)))
pr=[((0,0),(0,0)),((0,0),(180,0)),((179.9,0),(-179.9,0)),((0,90),(0,-90)),((0,90),(120,90)),((0,0),(0,1)),((10,10),(10.00001,10)),((-180,0),(180,0)),((0,89.9),(180,89.9)),((12,41),(-74,40)),((0,95),(0,0)),((0,0),(0,-95)),((190,0),(-170,0))]
open(d+"/pairs.tsv","w").write("".join("%s\t%s\n"%(w(*a),w(*b)) for a,b in pr))
