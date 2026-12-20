"""search the floor plan's pose in the right hand: a corner pinched between the thumb pad (front) and the fingers
(behind), no intersection (C30, review rmxvtv347). Prints the best pose; paste it as GRIP_OFF in scenes/h1_final.py.
Run: .venv/bin/python tools/h1_grip_search.py"""
import sys, bpy, importlib.util, math, pickle, time
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
sys.path.insert(0, ".")
spec = importlib.util.spec_from_file_location("h1", "scenes/h1_final.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
bpy.ops.wm.read_factory_settings(use_empty=True)
m.setup_render(bpy.context.scene, m.FPS, 4)
m.Scene().build()
s=bpy.context.scene
fp=bpy.data.objects["floor_plan"]; rig=bpy.data.objects["rig_hand.R"]; hand=bpy.data.objects["hand.R"]
def mesh_world(o):
    dg=bpy.context.evaluated_depsgraph_get(); oe=o.evaluated_get(dg); me=oe.to_mesh()
    V=[oe.matrix_world@v.co for v in me.vertices]; P=[list(p.vertices) for p in me.polygons]
    G={}
    for v in me.vertices:
        for g in v.groups:
            G.setdefault(o.vertex_groups[g.group].name,[]).append((v.index,g.weight))
    oe.to_mesh_clear(); return V,P,G
s.frame_set(700)
HV,HP,HG=mesh_world(hand); bh=BVHTree.FromPolygons(HV,HP)
thumb=[HV[i] for i,w in HG["thumb_03.R"] if w>0.6]
fing=[HV[i] for g in ("index_03.R","index_02.R","middle_03.R","middle_02.R") for i,w in HG.get(g,[]) if w>0.6]
tc=sum(thumb,Vector())/len(thumb)
# the sheet as a coarse grid on its own surface (local), from rays along local z
PL=[v.co.copy() for v in fp.data.vertices]; PP=[list(p.vertices) for p in fp.data.polygons]
bl=BVHTree.FromPolygons(PL,PP)
lo=Vector(fp.bound_box[0]); hi=Vector(fp.bound_box[6])
NX,NY=16,12; G=[]
for j in range(NY+1):
    for i in range(NX+1):
        x=lo.x+(hi.x-lo.x)*i/NX; y=lo.y+(hi.y-lo.y)*j/NY
        h=bl.ray_cast(Vector((x,y,hi.z+0.1)),Vector((0,0,-1)))
        G.append(h[0] if h[0] is not None else Vector((x,y,(lo.z+hi.z)/2)))
GP=[]
for j in range(NY):
    for i in range(NX):
        a=j*(NX+1)+i; GP+= [[a,a+1,a+NX+2],[a,a+NX+2,a+NX+1]]
Mfp=fp.matrix_world.copy()
cam=s.camera.matrix_world.translation
n=(Mfp.to_3x3()@Vector((0,0,1))).normalized()
if (cam-Mfp.translation).dot(n)<0: n=-n
u=(Mfp.to_3x3()@Vector((1,0,0))).normalized(); v=n.cross(u)
corners=[Vector((x,y,0)) for x in (lo.x,hi.x) for y in (lo.y,hi.y)]
cen=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,0))
t0=time.time(); best=None; tested=0
Rot0=Mfp.to_3x3().normalized()
for ci,cn in enumerate(corners):
  for inset in (0.02,0.03):
    tgt=cn+(cen-cn).normalized()*inset*1.41
    tgt.z=0
    for th in range(0,360,20):
      for ta in (-30,-15,0,15,30):
        for tb in (-30,-15,0,15,30):
          R=(Matrix.Rotation(math.radians(th),3,n)@Matrix.Rotation(math.radians(ta),3,u)@Matrix.Rotation(math.radians(tb),3,v))@Rot0
          nn=(R@Vector((0,0,1))).normalized()
          if (cam-tc).dot(nn)<0: nn=-nn
          for dz in [x*0.003 for x in range(-12,13)]:
            # local target point sits at the thumb pad, pushed dz along the sheet normal
            loc=tc - R@tgt + nn*dz
            M=Matrix.Translation(loc)@R.to_4x4()
            W=[M@p for p in G]; tested+=1
            bp=BVHTree.FromPolygons(W,GP)
            if bp.overlap(bh): continue
            hit=bp.find_nearest(tc)
            if (tc-hit[0]).dot(hit[1] if (cam-hit[0]).dot(hit[1])>0 else -hit[1])<=0: continue
            tg=min(bp.find_nearest(p)[3] for p in thumb[::6])
            fs=[p for p in fing[::6]]
            # fingers behind the sheet: the ray from the camera to a fingertip crosses the sheet
            behind=sum(1 for p in fs if bp.ray_cast(cam,(p-cam).normalized(),(p-cam).length)[0] is not None)
            if behind < 0.3*len(fs): continue
            ig=min(bp.find_nearest(p)[3] for p in fs)
            sc=max(tg,ig)
            if best is None or sc<best[0]: best=(sc,tg,ig,behind/len(fs),M.copy(),ci,inset,th,ta,tb,dz)
print("TESTED",tested,"secs",round(time.time()-t0), "BEST", best and [round(x,4) if isinstance(x,float) else x for x in best[:4]], best and best[5:])
if best:
    B=rig.matrix_world@rig.pose.bones["hand.R"].matrix
    # M maps paper LOCAL coordinates to world: same convention as fp.matrix_world (scale 1)
    off=B.inverted()@best[4]
    pickle.dump([list(r) for r in off], open("out/h1/grip_off.pkl","wb"))
