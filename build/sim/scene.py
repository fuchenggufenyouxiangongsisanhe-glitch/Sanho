import sys; sys.path.insert(0,'/tmp/bpylib')
import bpy, math, os
from mathutils import Vector
M='/tmp/sim/models/'
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.device='CPU'
    s.cycles.use_denoising=True; s.cycles.seed=7
    s.view_settings.view_transform='Standard'; s.view_settings.look='None'
    s.render.threads_mode='AUTO'
    return s
def mat(name, color=(0.8,0.8,0.8), rough=0.5, metal=0.0, emit=None, trans=0.0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*color,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if emit: b.inputs['Emission Color'].default_value=(*emit[0],1); b.inputs['Emission Strength'].default_value=emit[1]
    if trans: b.inputs['Transmission Weight'].default_value=trans
    return m
def box(name, lo, hi, m, tile=0, bevel=0):
    lo=Vector(lo); hi=Vector(hi); c=(lo+hi)/2; d=hi-lo
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o=bpy.context.object; o.name=name
    o.scale=d; bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md=o.modifiers.new('b','BEVEL'); md.width=bevel; md.segments=4; bpy.ops.object.shade_smooth()
        try: o.data.use_auto_smooth=True
        except Exception: pass
    o.data.materials.append(m); o.pass_index=tile
    return o
def model(name, loc, rz=0, scale=1.0, pick=False):
    from mathutils import Matrix
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f'{M}{name}/{name}.gltf')
    new=[o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    if pick:
        ms=[o for o in new if o.type=='MESH']
        def cx(o): return sum(((o.matrix_world@Vector(c)).x for c in o.bound_box))/8
        def ht(o): return max((o.matrix_world@Vector(c)).z for c in o.bound_box)
        best=max(ms,key=ht); bx=cx(best); w=max((best.matrix_world@Vector(c)).x for c in best.bound_box)-min((best.matrix_world@Vector(c)).x for c in best.bound_box)
        for o in ms:
            if abs(cx(o)-bx)>w*0.6: new.remove(o); bpy.data.objects.remove(o)
    pts=[o.matrix_world@Vector(c) for o in new if o.type=='MESH' for c in o.bound_box]
    mn=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts))); mx=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
    piv=Vector(((mn.x+mx.x)/2,(mn.y+mx.y)/2,mn.z))
    T=Matrix.Translation(Vector(loc))@Matrix.Rotation(math.radians(rz),4,'Z')@Matrix.Scale(scale,4)@Matrix.Translation(-piv)
    for o in new:
        if o.parent is None: o.matrix_world=T@o.matrix_world
    bpy.context.view_layer.update()
    return new,(mx-mn)
def camera(loc, target, lens=24):
    cd=bpy.data.cameras.new('cam'); cd.lens=lens; cd.sensor_width=36
    c=bpy.data.objects.new('cam',cd); bpy.context.scene.collection.objects.link(c)
    c.location=loc; d=Vector(target)-Vector(loc); c.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    bpy.context.scene.camera=c; return c
def world(strength=1.0, rot=0, hdr='/tmp/sim/hdri/kloofendal_48d_partly_cloudy_puresky.hdr'):
    w=bpy.data.worlds.new('w'); bpy.context.scene.world=w; w.use_nodes=True; nt=w.node_tree
    bg=nt.nodes['Background']; env=nt.nodes.new('ShaderNodeTexEnvironment'); env.image=bpy.data.images.load(hdr)
    mp=nt.nodes.new('ShaderNodeMapping'); tc=nt.nodes.new('ShaderNodeTexCoord'); mp.inputs['Rotation'].default_value=(0,0,math.radians(rot))
    nt.links.new(tc.outputs['Generated'],mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'],env.inputs['Vector']); nt.links.new(env.outputs['Color'],bg.inputs['Color'])
    bg.inputs['Strength'].default_value=strength
def sun(rot, strength=4, angle=2):
    l=bpy.data.lights.new('sun','SUN'); l.energy=strength; l.angle=math.radians(angle)
    o=bpy.data.objects.new('sun',l); bpy.context.scene.collection.objects.link(o); o.rotation_euler=[math.radians(a) for a in rot]; return o
def area(loc, size, power, rot=(0,0,0), color=(1,0.95,0.88)):
    l=bpy.data.lights.new('a','AREA'); l.energy=power; l.shape='RECTANGLE'; l.size=size[0]; l.size_y=size[1]; l.color=color
    o=bpy.data.objects.new('a',l); bpy.context.scene.collection.objects.link(o); o.location=loc; o.rotation_euler=[math.radians(a) for a in rot]; return o
def render(name, res=(1600,1000), samples=160, tile_rough=0.35):
    s=bpy.context.scene; s.render.resolution_x,s.render.resolution_y=res; s.render.resolution_percentage=100
    s.cycles.samples=samples; s.cycles.use_adaptive_sampling=True; s.cycles.adaptive_threshold=0.01
    vl=s.view_layers[0]; vl.use_pass_position=True; vl.use_pass_normal=True; vl.use_pass_object_index=True
    s.render.image_settings.media_type='MULTI_LAYER_IMAGE'; s.render.image_settings.file_format='OPEN_EXR_MULTILAYER'; s.render.image_settings.color_depth='32'
    T=bpy.data.materials['TILE']; b=T.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=tile_rough
    for tag,alb in (('A',0.0),('B',0.8)):
        b.inputs['Base Color'].default_value=(alb,alb,alb,1)
        s.render.filepath=f'/tmp/sim/out/{name}_{tag}.exr'; bpy.ops.render.render(write_still=True)

def boolcut(o, lo, hi):
    c=box('cut',lo,hi,o.data.materials[0]); md=o.modifiers.new('bool','BOOLEAN'); md.object=c; md.operation='DIFFERENCE'
    bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier='bool'); bpy.data.objects.remove(c)
def cyl(name, loc, r, h, m, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, vertices=48, rotation=[math.radians(a) for a in rot]); o=bpy.context.object; o.name=name
    bpy.ops.object.shade_smooth(); o.data.materials.append(m); return o

def living():
    reset(); T=mat('TILE'); W=mat('wall',(0.80,0.79,0.77),0.9); C=mat('ceil',(0.85,0.85,0.85),0.9)
    X,Y,H=7.0,5.6,2.9
    box('floor',(0,0,-0.1),(X,Y,0),T,tile=1)
    box('ceil',(0,0,H),(X,Y,H+0.1),C)
    box('back',(0,Y,0),(X,Y+0.1,H),W); box('left',(-0.1,0,0),(0,Y,H),mat('accent',(0.42,0.41,0.39),0.9)); box('front',(0,-0.1,0),(X,0,H),W)
    box('r1',(X,0,0),(X+0.1,0.5,H),W); box('r2',(X,Y-0.5,0),(X+0.1,Y,H),W); box('r3',(X,0,2.55),(X+0.1,Y,H),W)
    F=mat('frame',(0.05,0.05,0.05),0.4,0.8)
    for y in (0.5,2.1,3.5,Y-0.55): box('mull',(X,y,0),(X+0.06,y+0.05,2.55),F)
    box('sill',(X,0.5,0),(X+0.06,Y-0.5,0.05),F)
    box('skirtb',(0,Y-0.015,0),(X,Y,0.08),mat('skirt',(0.85,0.85,0.85),0.5))
    # balcony outside + hedge
    box('deck',(X+0.1,-3,-0.1),(X+2.6,Y+3,-0.01),mat('deck',(0.36,0.27,0.19),0.7))
    box('lawn',(X+2.6,-30,-0.12),(X+40,Y+30,-0.03),mat('lawn',(0.06,0.13,0.035),1.0))
    box('hedge',(X+9,-30,-0.1),(X+10.2,Y+30,1.7),mat('hedge',(0.05,0.14,0.035),1.0),bevel=0.1)
    model('jacaranda_tree',(X+19,Y+3.0,0),20,0.9); model('jacaranda_tree',(X+17,-9,0),200,0.8)
    model('planter_box_01',(X+1.6,Y-0.2,0),90,1.2)
    cu=mat('curtain',(0.75,0.73,0.68),0.95)
    for i in range(9): box('cu',(X-0.12,Y-0.55-0.07*i-0.05,0.02),(X-0.05,Y-0.55-0.07*i,2.6),cu,bevel=0.02)
    model('sofa_02',(2.6,Y-0.8,0),0)
    model('modern_coffee_table_01',(2.7,Y-2.5,0),0)
    model('mid_century_lounge_chair',(5.0,Y-2.2,0),-115)
    model('side_table_01',(0.7,Y-0.75,0),0)
    model('potted_plant_02',(0.7,Y-0.75,0.55),0)
    model('pachira_aquatica_01',(5.9,Y-0.7,0),30,1.3,pick=True)
    box('art',(1.9,Y-0.04,1.25),(3.3,Y,2.15),mat('art',(0.72,0.55,0.38),0.8)); box('art2',(2.05,Y-0.045,1.4),(3.15,Y-0.01,2.0),mat('art2',(0.9,0.88,0.82),0.8))
    world(0.8,rot=200); sun((52,0,118),3.0,3)
    area((3.2,2.5,H-0.02),(3,2),60,(0,0,0))
    camera((1.0,0.45,1.2),(4.1,Y-1.4,0.5),lens=20)
    box('art3',(2.25,Y-0.05,1.55),(2.95,Y-0.012,1.85),mat('art3',(0.25,0.33,0.3),0.8))
    return dict(tile_rough=0.3)

def bath():
    reset(); T=mat('TILE'); Wh=mat('white',(0.9,0.9,0.9),0.15); C=mat('ceil',(0.85,0.85,0.85),0.9)
    X,Y,H=3.6,2.8,2.6
    box('floor',(0,0,-0.1),(X,Y,0),T,tile=1)
    box('back',(0,Y,0),(X,Y+0.1,H),T,tile=2); box('left',(-0.1,0,0),(0,Y,H),T,tile=2)
    box('right',(X,0,0),(X+0.1,Y,H),mat('wall',(0.8,0.8,0.78),0.9)); box('front',(0,-0.1,0),(X,0,H),mat('wall2',(0.8,0.8,0.78),0.9)); box('ceil',(0,0,H),(X,Y,H+0.1),C)
    # bathtub along left wall
    tub=box('tub',(0.12,0.9,0),(0.95,Y-0.12,0.58),Wh,bevel=0.07); 
    bpy.context.view_layer.objects.active=tub; bpy.ops.object.modifier_apply(modifier='b'); boolcut(tub,(0.2,0.98,0.14),(0.87,Y-0.2,0.7))
    Bk=mat('black',(0.02,0.02,0.02),0.35,0.9)
    cyl('tap1',(0.53,Y-0.06,0.75),0.012,0.5,Bk); cyl('tap2',(0.53,Y-0.14,0.98),0.012,0.18,Bk,(90,0,0))
    # vanity on back wall
    Wd=mat('wood',(0.42,0.27,0.15),0.5)
    box('vanity',(1.7,Y-0.5,0.45),(2.9,Y,0.8),Wd,bevel=0.004); box('top',(1.68,Y-0.52,0.8),(2.92,Y,0.83),mat('stone',(0.92,0.92,0.9),0.2))
    bas=box('basin',(2.05,Y-0.44,0.83),(2.55,Y-0.1,0.96),Wh,bevel=0.04); bpy.context.view_layer.objects.active=bas; bpy.ops.object.modifier_apply(modifier='b'); boolcut(bas,(2.08,Y-0.41,0.87),(2.52,Y-0.13,1.0))
    cyl('f1',(2.3,Y-0.06,0.98),0.012,0.3,Bk); cyl('f2',(2.3,Y-0.12,1.12),0.012,0.14,Bk,(90,0,0))
    box('mirror',(1.85,Y-0.03,1.15),(2.75,Y-0.012,2.0),mat('mirror',(0.9,0.9,0.9),0.02,1.0))
    box('mframe',(1.83,Y-0.012,1.13),(2.77,Y,2.02),Bk)
    box('towel',(1.75,Y-0.45,0.83),(2.0,Y-0.2,0.9),mat('towel',(0.75,0.72,0.66),1.0),bevel=0.02)
    model('potted_plant_04',(2.75,Y-0.25,0.83),0)
    box('mat',(1.15,1.1,0),(1.75,1.9,0.015),mat('bm',(0.7,0.68,0.63),1.0),bevel=0.006)
    # window on right wall (frosted light)
    area((X-0.02,1.4,1.6),(1.2,1.4),45,(0,-90,0),(1,1,1)); area((1.8,1.4,H-0.02),(1.6,1.2),28,(0,0,0))
    box('strip',(1.7,Y-0.06,2.1),(2.9,Y-0.02,2.13),mat('led',(1,1,1),0.5,emit=((1,0.93,0.82),3)))
    world(0.3); camera((3.25,0.25,1.35),(0.9,Y-0.2,0.85),lens=17)
    return dict(tile_rough=0.3)

def terrace():
    reset(); T=mat('TILE'); St=mat('stucco',(0.82,0.81,0.78),0.9)
    box('floor',(-6,-8,-0.1),(8,5,0),T,tile=1)
    box('lawn',(-30,-40,-0.12),(30,-8,-0.02),mat('lawn',(0.10,0.22,0.05),1.0)); box('lawn2',(8,-8,-0.12),(30,30,-0.02),mat('lawn3',(0.10,0.22,0.05),1.0)); box('lawn4',(-30,-8,-0.12),(-6,30,-0.02),mat('lawn5',(0.10,0.22,0.05),1.0))
    # house
    box('house',(-6,5,0),(8,11,6.4),St); G=mat('glass',(0.02,0.03,0.04),0.03,0.9); F=mat('frame',(0.03,0.03,0.03),0.4,0.8)
    box('door',(-2.5,4.96,0.02),(3.5,5.0,2.6),G)
    for x in (-2.5,-0.52,1.48,3.46): box('fr',(x,4.93,0),(x+0.06,5.0,2.62),F)
    box('frt',(-2.5,4.93,2.6),(3.52,5.0,2.66),F)
    box('canopy',(-3.2,2.4,2.9),(4.2,5,3.05),mat('can',(0.25,0.17,0.1),0.6))
    box('win2',(4.8,4.96,1.0),(7.0,5.0,2.4),G)
    box('wallL',(-6.2,-8,0),(-6,5,1.5),mat('conc',(0.5,0.5,0.49),0.8))
    model('outdoor_table_chair_set_01',(1.4,0.2,0),20)
    for x in (-5.3,-5.3,-5.3):
        pass
    model('planter_box_01',(5.6,4.3,0),0,1.3); model('planter_box_01',(-4.2,4.3,0),0,1.3)
    box('hedge',(-5.9,-7.5,0),(-5.0,4.5,1.1),mat('hedge',(0.06,0.16,0.04),1.0),bevel=0.08)
    model('pachira_aquatica_01',(4.4,4.2,0),0,1.5,pick=True)
    model('jacaranda_tree',(-10,9,0),0,1.0)
    world(0.8,rot=60); sun((50,0,-140),2.6,2)
    camera((5.6,-4.6,1.5),(-0.3,3.4,0.55),lens=22)
    return dict(tile_rough=0.55)

def facade():
    reset(); T=mat('TILE'); G=mat('glass',(0.03,0.045,0.06),0.02,0.9); F=mat('frame',(0.03,0.03,0.03),0.4,0.8)
    Wt=mat('white',(0.85,0.85,0.83),0.8); Dk=mat('dark',(0.12,0.12,0.12),0.6); Wd=mat('wood',(0.35,0.2,0.1),0.5)
    Wd_,D,Hh=10.0,9.0,10.2
    box('bldg',(0,0,0.5),(Wd_,D,Hh),T,tile=2)
    box('plinth',(-0.03,-0.03,0),(Wd_+0.03,D+0.03,0.5),Dk)
    box('cap',(-0.1,-0.1,Hh),(Wd_+0.1,D+0.1,Hh+0.15),Wt)
    def win(x0,x1,z0,z1,side=False):
        if not side:
            box('w',(x0,-0.02,z0),(x1,0.05,z1),G); 
            for a,b,c,d in ((x0-0.05,x1+0.05,z0-0.05,z0),(x0-0.05,x1+0.05,z1,z1+0.05),(x0-0.05,x0,z0,z1),(x1,x1+0.05,z0,z1),((x0+x1)/2-0.025,(x0+x1)/2+0.025,z0,z1)): box('f',(a,-0.05,c),(b,0.02,d),F)
        else:
            box('w',(Wd_-0.05,x0,z0),(Wd_+0.02,x1,z1),G)
            for a,b,c,d in ((x0-0.05,x1+0.05,z0-0.05,z0),(x0-0.05,x1+0.05,z1,z1+0.05),(x0-0.05,x0,z0,z1),(x1,x1+0.05,z0,z1)): box('f',(Wd_-0.02,a,c),(Wd_+0.05,b,d),F)
    for fl in range(3):
        z=0.5+fl*3.2
        if fl>0:
            win(0.9,3.3,z+0.9,z+2.5); win(5.2,8.8,z+0.3,z+2.6)
            box('balc',(4.9,-1.3,z-0.05),(9.2,0,z+0.12),Wt); box('brail',(4.9,-1.3,z+0.12),(9.2,-1.26,z+1.1),mat('rg%d'%fl,(0.8,0.9,0.9),0.03,trans=1.0)); box('bside',(4.9,-1.3,z+0.12),(4.94,0,z+1.1),bpy.data.materials['rg%d'%fl])
        else:
            box('garage',(5.2,-0.04,0.5),(8.8,0.03,z+2.5),Dk); box('doorf',(1.4,-0.05,0.5),(2.8,0.03,z+2.45),Wd); box('canopy',(0.9,-1.2,z+2.6),(3.3,0,z+2.72),Wt)
            for k in range(7): box('gl',(5.2,-0.05,0.8+k*0.33),(8.8,-0.04,0.82+k*0.33),F)
        for y in ((1.5,3.2),(5.4,7.4)): win(y[0],y[1],z+0.9,z+2.4,True)
    box('ground',(-40,-40,-0.1),(50,40,0),mat('pave',(0.42,0.42,0.41),0.8))
    box('road',(-40,-40,-0.09),(50,-7,0.005),mat('road',(0.12,0.12,0.125),0.7))
    box('grassR',(Wd_+0.6,-2,0),(Wd_+4.5,D,0.06),mat('lawn',(0.10,0.22,0.05),1.0)); box('grassF',(-0.5,-3.6,0),(4.6,-2.5,0.06),bpy.data.materials['lawn'])
    box('hedge',(-0.4,-3.4,0.05),(4.4,-2.7,0.6),mat('hedge',(0.06,0.16,0.04),1.0),bevel=0.08)
    model('pachira_aquatica_01',(3.6,-0.7,0.06),0,1.6,pick=True)
    model('planter_box_01',(0.6,-0.55,0.0),90,1.2)
    model('jacaranda_tree',(-9,6,0),40,0.9)
    box('nb1',(-14,-0.6,0),(-0.6,-0.4,2.3),mat('nb',(0.42,0.42,0.41),0.85)); box('nb1b',(-14,6,0),(-3,16,7.5),mat('nbb',(0.5,0.48,0.45),0.9)); box('nb2',(Wd_+7,3,0),(Wd_+20,16,12),mat('nb_',(0.66,0.65,0.62),0.9))
    world(0.8,rot=150); sun((52,0,38),2.6,2)
    c=camera((9.6,-8.2,1.65),(3.4,0,1.65),lens=24); c.data.shift_y=0.2
    return dict(tile_rough=0.6)

SCENES=dict(living=living,bath=bath,terrace=terrace,facade=facade)
if __name__=='__main__':
    name=sys.argv[1]; samples=int(sys.argv[2]); scale=float(sys.argv[3]) if len(sys.argv)>3 else 1
    os.makedirs('/tmp/sim/out',exist_ok=True)
    kw=SCENES[name](); render(name,(int(1600*scale),int(1000*scale)),samples,**kw)
