"""Draws the made-up photos of oak chairs with Blender (pip install bpy, Python 3.13).

    python scripts/draw_chairs.py OUTPUT_FOLDER still
    python scripts/draw_chairs.py OUTPUT_FOLDER video

Only needed to change the pictures. Not part of requirements.txt: Blender is big and slow.
"""
import math, random, sys
import bpy
from mathutils import Euler, Vector
OUT, WHAT = sys.argv[1], sys.argv[2]

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def material(name, base, rough=0.5, wood=False, scale=1.0, dark=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = next(x for x in n if x.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough
    if wood:
        c = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (14*scale, 14*scale, 1.2*scale)
        no = n.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 3; no.inputs["Detail"].default_value = 8; no.inputs["Distortion"].default_value = 1.2
        r = n.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = (*dark, 1); r.color_ramp.elements[1].color = (*base, 1)
        r.color_ramp.elements[0].position = .35; r.color_ramp.elements[1].position = .65
        l.new(c.outputs["Object"], mp.inputs["Vector"]); l.new(mp.outputs[0], no.inputs["Vector"]); l.new(no.outputs[0], r.inputs[0]); l.new(r.outputs[0], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*base, 1)
    return m

def beam(name, a, b, w, d, mat, w2=None, jag_end=False, seed=1):
    """a wooden beam from a to b, along its own z axis; jag_end: a splintered end at b"""
    a, b = Vector(a), Vector(b); L = (b-a).length; w2 = w2 or w; k = w2/w
    rnd = random.Random(seed); N = 7 if jag_end else 1
    v, f = [], []
    bottom, top = [], []
    for i in range(N+1):
        for j in range(N+1):
            x, y = (i/N-.5)*w, (j/N-.5)*d
            bottom.append(len(v)); v.append((x, y, 0))
    for i in range(N+1):
        for j in range(N+1):
            x, y = (i/N-.5)*w*k, (j/N-.5)*d*k
            z = L + (rnd.uniform(-.035, .045) + (i/N-.5)*.05 if jag_end else 0)
            top.append(len(v)); v.append((x, y, z))
    ix = lambda i, j: i*(N+1)+j
    for i in range(N):
        for j in range(N):
            f.append((bottom[ix(i,j)], bottom[ix(i,j+1)], bottom[ix(i+1,j+1)], bottom[ix(i+1,j)]))
            f.append((top[ix(i,j)], top[ix(i+1,j)], top[ix(i+1,j+1)], top[ix(i,j+1)]))
    for i in range(N):
        f.append((bottom[ix(i,0)], bottom[ix(i+1,0)], top[ix(i+1,0)], top[ix(i,0)]))
        f.append((bottom[ix(i+1,N)], bottom[ix(i,N)], top[ix(i,N)], top[ix(i+1,N)]))
        f.append((bottom[ix(0,i+1)], bottom[ix(0,i)], top[ix(0,i)], top[ix(0,i+1)]))
        f.append((bottom[ix(N,i)], bottom[ix(N,i+1)], top[ix(N,i+1)], top[ix(N,i)]))
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location = a; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (b-a).to_track_quat("Z", "Y")
    me.materials.append(mat)
    if not jag_end:
        bv = o.modifiers.new("b", "BEVEL"); bv.width = .004; bv.segments = 2
    return o

def chair(oak, raw, x=0, y=0, turn=0, broken=None):
    parts = []
    H, W, D = .46, .43, .42
    P = lambda *a, **k: parts.append(beam(*a, **k))
    legs = {"front left": (-W/2+.03, -D/2+.03), "front right": (W/2-.03, -D/2+.03), "back left": (-W/2+.03, D/2-.03), "back right": (W/2-.03, D/2-.03)}
    for name, (lx, ly) in legs.items():
        sx, sy = (.02 if lx > 0 else -.02), (.03 if ly > 0 else -.02)
        top, foot = Vector((lx, ly, H)), Vector((lx+sx, ly+sy, 0))
        if broken == name:
            mid = top.lerp(foot, .42)
            P(name, top, mid, .042, .042, raw_mix(oak, raw), jag_end=True, seed=4)
        else:
            P(name, top, foot, .042, .042, oak, w2=.028)
    P("seat", (0, 0, H-.005), (0, 0, H+.03), W+.03, D+.03, oak)
    for s in (-1, 1): P("rail", (-W/2+.03, s*(D/2-.03), H-.045), (W/2-.03, s*(D/2-.03), H-.045), .05, .02, oak)
    for s in (-1, 1): P("rail2", (s*(W/2-.03), -D/2+.03, H-.045), (s*(W/2-.03), D/2-.03, H-.045), .02, .05, oak)
    for s in (-1, 1): P("post", (s*(W/2-.02), D/2-.02, H), (s*(W/2-.02), D/2+.07, .93), .036, .03, oak, w2=.028)
    for i, z in enumerate((.62, .74, .86)):
        yy = D/2-.02 + .09*(z-H)/(.93-H)
        if broken == "slat" and i == 1:
            P("s1", (-W/2+.02, yy, z), (-.03, yy-.01, z-.03), .018, .06, raw_mix(oak, raw), jag_end=True, seed=2)
            P("s2", (W/2-.02, yy, z), (.05, yy+.02, z-.05), .018, .06, raw_mix(oak, raw), jag_end=True, seed=3)
        else:
            P("slat", (-W/2+.02, yy, z), (W/2-.02, yy, z), .018, .06, oak)
    root = bpy.data.objects.new("root", None); bpy.context.collection.objects.link(root)
    for p in parts: p.parent = root
    root.location = (x, y, 0); root.rotation_euler = (0, 0, turn)
    if broken == "front left":
        root.rotation_euler = Euler((.05, -.06, turn)); root.location.z = .004
        beam("piece", (x-.42, y-.38, .024), (x-.22, y-.52, .024), .030, .030, raw_mix(oak, raw), w2=.042, jag_end=True, seed=9)
        for i in range(9):
            rnd = random.Random(i); px, py = x-.24+rnd.uniform(-.12, .1), y-.42+rnd.uniform(-.1, .12); an = rnd.uniform(0, 6)
            beam("splinter", (px, py, .003), (px+.03*math.cos(an), py+.03*math.sin(an), .004), .004, .003, raw)
    return root

_mix = {}
def raw_mix(oak, raw): return oak

def room(kind):
    s = bpy.context.scene
    floors = {"hotel": ((.42, .42, .40), .5), "cafe": ((.23, .11, .06), .35), "office": ((.16, .19, .24), .9)}
    walls = {"hotel": (.75, .70, .60), "cafe": (.35, .48, .42), "office": (.80, .82, .84)}
    c, r = floors[kind]
    bpy.ops.mesh.primitive_plane_add(size=12); bpy.context.object.data.materials.append(material("floor", c, r, wood=(kind == "cafe"), dark=(.10, .045, .02), scale=.4))
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 1.5, 0), rotation=(math.pi/2, 0, 0)); bpy.context.object.data.materials.append(material("wall", walls[kind], .9))
    beam("skirting", (-6, 1.47, .05), (6, 1.47, .05), .1, .03, material("sk", (.8, .8, .78), .5))
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    bg = next(x for x in w.node_tree.nodes if x.type == "BACKGROUND"); bg.inputs[0].default_value = (.75, .85, 1, 1); bg.inputs[1].default_value = .35
    d = bpy.data.lights.new("window", "AREA"); d.energy = 95; d.size = 1.6; d.color = (1, .95, .87)
    o = bpy.data.objects.new("window", d); bpy.context.collection.objects.link(o); o.location = (-2.2, -1.4, 2.4); o.rotation_euler = (Vector((0, 0, .3))-o.location).to_track_quat("-Z", "Y").to_euler()

def camera(at, look, lens=32):
    s = bpy.context.scene
    c = bpy.data.cameras.new("c"); c.lens = lens; o = bpy.data.objects.new("c", c); bpy.context.collection.objects.link(o)
    s.camera = o; aim(at, look); return o

def aim(at, look):
    o = bpy.context.scene.camera; o.location = at; o.rotation_euler = (Vector(look)-Vector(at)).to_track_quat("-Z", "Y").to_euler()

def render(path, w, h, samples):
    s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.device = "CPU"; s.cycles.samples = samples; s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = w, h; s.render.image_settings.file_format = "PNG"; s.render.filepath = path
    s.view_settings.view_transform = "AgX"
    bpy.ops.render.render(write_still=True)

def scene(kind, **k):
    clear(); room(kind)
    oak = material("oak", (.52, .31, .15), .45, wood=True, dark=(.33, .17, .07)); raw = material("raw", (.80, .62, .40), .9)
    chair(oak, raw, **k)

if WHAT == "still":
    scene("hotel", turn=.45, broken="front left"); camera((-.75, -1.95, 1.15), (-.03, -.08, .40)); render(f"{OUT}/hotel_1.png", 1000, 1200, 40)
    aim((-.80, -1.15, .42), (-.16, -.22, .22)); render(f"{OUT}/hotel_2.png", 1000, 750, 40)
    scene("office", turn=-.5); camera((.7, -1.9, 1.1), (0, 0, .43)); render(f"{OUT}/office_1.png", 1000, 1200, 40)
else:
    scene("cafe", turn=2.5, broken="slat"); camera((0, -2, 1), (0, 0, .45))
    n = 60
    for i in range(n):
        t = i/(n-1); a = -math.pi/2 + 1.15 - 2.1*(t*t*(3-2*t))
        r = 1.75 - .55*max(0, t-.55)/.45
        aim((r*math.cos(a), r*math.sin(a), .35+.75*t), (0, 0, .18+.52*min(1, t*1.5))); render(f"{OUT}/frame_{i:03d}.png", 640, 480, 10)
