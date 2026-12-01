"""Building blocks for the "In dieser Stadt schreibt jeder Fließtext" video.

Works in two ways:
  * here in the cloud:  python3 blender/lookdev.py ...          (Blender as the `bpy` module)
  * at home:            blender -b -P blender/lookdev.py -- ...   (or run it in Blender's Scripting tab)

Everything is built from code: own blocky characters (no Roblox assets), town, paper ribbons,
lights and cameras. Units: 1 Blender unit = 1 m; characters are ~2.7 m tall.
"""
from __future__ import annotations

import math
import random
import warnings
from pathlib import Path

import bpy  # noqa: I001  (must come first: the bpy module provides bmesh/mathutils)
import bmesh
from mathutils import Euler, Vector

warnings.filterwarnings("ignore", category=DeprecationWarning)

ROOT = Path(__file__).resolve().parent
TEX = ROOT / "assets" / "tex"
D = math.radians

# --------------------------------------------------------------------------- palette
C = {
    "night_zenith": (0.006, 0.009, 0.035),
    "night_horizon": (0.10, 0.05, 0.20),
    "grass": (0.05, 0.16, 0.06),
    "asphalt": (0.035, 0.035, 0.045),
    "sidewalk": (0.25, 0.23, 0.27),
    "walls": [(0.92, 0.86, 0.95), (0.80, 0.74, 0.93), (0.96, 0.82, 0.86),
              (0.83, 0.90, 0.95), (0.95, 0.90, 0.78)],
    "roofs": [(0.32, 0.12, 0.16), (0.18, 0.16, 0.30), (0.12, 0.20, 0.30)],
    "window": (1.0, 0.78, 0.55),
    "window_pink": (1.0, 0.55, 0.85),
    "bulbs": [(1.0, 0.35, 0.65), (0.35, 0.85, 1.0), (1.0, 0.85, 0.35), (0.6, 1.0, 0.5)],
    "skin": [(0.95, 0.76, 0.60), (0.80, 0.56, 0.40), (0.55, 0.36, 0.24), (0.36, 0.23, 0.15),
             (0.98, 0.84, 0.70)],
    "moon": (1.0, 0.93, 0.78),
}


# --------------------------------------------------------------------------- scene
_SCENE = None


def reset():
    global _SCENE
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MAT_CACHE.clear()
    _MESH_CACHE.clear()
    _SCENE = None
    return bpy.context.scene


def use_scene(sc):
    """Make all builder functions put objects into scene `sc` (one file, many sets)."""
    global _SCENE
    _SCENE = sc
    return sc


def new_set(name, frames):
    sc = bpy.data.scenes.new(name)
    sc.frame_start, sc.frame_end = 1, frames
    use_scene(sc)
    return sc


def scene():
    return _SCENE or bpy.context.scene


def collection():
    return scene().collection


def link(obj):
    collection().objects.link(obj)
    return obj


def empty(name, loc=(0, 0, 0), parent=None):
    o = link(bpy.data.objects.new(name, None))
    o.empty_display_size = 0.2
    o.location = loc
    if parent:
        o.parent = parent
    return o


# --------------------------------------------------------------------------- materials
_MAT_CACHE: dict = {}


def mat(color, rough=0.55, emit=0.0, metal=0.0, name=None, coat=0.0):
    key = (tuple(round(c, 3) for c in color), rough, emit, metal, coat)
    if key in _MAT_CACHE:
        return _MAT_CACHE[key]
    m = bpy.data.materials.new(name or f"m_{len(_MAT_CACHE)}")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    _MAT_CACHE[key] = m
    return m


def image_mat(png, emit=0.0, rough=0.7, repeat=True, name=None, flow=0.0):
    """Material from one of the generated PNGs (paper, posters, screens).
    flow: texture scrolls along U by this much per frame (the text 'flows')."""
    key = ("img", png, emit, rough, flow)
    if key in _MAT_CACHE:
        return _MAT_CACHE[key]
    m = bpy.data.materials.new(name or Path(png).stem)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEX / png), check_existing=True)
    tex.extension = "REPEAT" if repeat else "EXTEND"
    tex.interpolation = "Cubic"
    if flow:
        uv = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        fc = mp.inputs["Location"].driver_add("default_value", 0)
        fc.driver.type = "SCRIPTED"
        fc.driver.expression = f"-frame*{flow}"   # simple expression: no Python auto-run needed
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if emit:
        nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emit
    _MAT_CACHE[key] = m
    return m


# --------------------------------------------------------------------------- meshes
_MESH_CACHE: dict = {}


def _finish(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def box_mesh(size, bevel=0.04, segs=3):
    key = ("box", tuple(round(s, 4) for s in size), bevel, segs)
    if key in _MESH_CACHE:
        return _MESH_CACHE[key]
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bevel = min(bevel, min(size) * 0.49)
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=segs,
                        affect="EDGES", profile=0.5)
    for f in bm.faces:
        f.smooth = True
    me = _finish(bm, "box")
    me.set_sharp_from_angle(angle=D(35))
    _MESH_CACHE[key] = me
    return me


def sphere_mesh(r, segs=24):
    key = ("sph", r, segs)
    if key not in _MESH_CACHE:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2, radius=r)
        for f in bm.faces:
            f.smooth = True
        _MESH_CACHE[key] = _finish(bm, "sphere")
    return _MESH_CACHE[key]


def cone_mesh(r1, r2, depth, segs=24, smooth=True):
    key = ("cone", r1, r2, depth, segs)
    if key not in _MESH_CACHE:
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=depth)
        for f in bm.faces:
            f.smooth = smooth
        me = _finish(bm, "cone")
        me.set_sharp_from_angle(angle=D(40))
        _MESH_CACHE[key] = me
    return _MESH_CACHE[key]


def obj(name, mesh, material, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    o = link(bpy.data.objects.new(name, mesh))
    if not mesh.materials:
        mesh.materials.append(None)
    o.material_slots[0].link = "OBJECT"
    o.material_slots[0].material = material
    if parent:
        o.parent = parent
    o.location, o.rotation_euler, o.scale = loc, rot, scale
    return o


def box(name, size, loc, material, bevel=0.04, rot=(0, 0, 0), parent=None):
    return obj(name, box_mesh(size, bevel), material, loc, rot, parent=parent)


def sphere(name, r, loc, material, scale=(1, 1, 1), parent=None):
    return obj(name, sphere_mesh(r), material, loc, scale=scale, parent=parent)


def cyl(name, r, depth, loc, material, r2=None, rot=(0, 0, 0), parent=None, segs=24):
    return obj(name, cone_mesh(r, r if r2 is None else r2, depth, segs), material, loc, rot,
               parent=parent)


def poly(name, verts, faces, material, uvs=None, loc=(0, 0, 0), parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if uvs:
        uv = me.uv_layers.new(name="UV")
        for poly_ in me.polygons:
            for li in poly_.loop_indices:
                uv.data[li].uv = uvs[me.loops[li].vertex_index]
    for p in me.polygons:
        p.use_smooth = smooth
    return obj(name, me, material, loc, parent=parent)


def plane(name, w, h, loc, material, rot=(0, 0, 0), parent=None):
    """Upright plane (w along x, h along z) facing -y, UV 0..1."""
    v = [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
    o = poly(name, v, [(0, 1, 2, 3)], material, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)],
             loc=loc, parent=parent)
    o.rotation_euler = rot
    return o


# --------------------------------------------------------------------------- characters
POSES = {
    # joint: (rx, ry, rz) in degrees. Front of a character is -y.
    # arms: rx<0 swings the arm forward/up; ry>0 raises the left arm sideways (ry<0 the right).
    "idle":   {"armL": (0, 6, 0), "armR": (0, -6, 0)},
    "chop":   {"armR": (-165, -12, 0), "armL": (25, 12, 0), "head": (-8, 0, -6),
               "legL": (-8, 0, 0), "legR": (8, 0, 0)},
    "chop_down": {"armR": (-70, -8, 0), "armL": (20, 10, 0), "head": (10, 0, 0)},
    "write_sit": {"legL": (-90, 0, 0), "legR": (-90, 0, 0), "armR": (-62, 0, 8),
                  "armL": (-55, 0, -12), "head": (16, 0, 0)},
    "sit_look": {"legL": (-90, 0, 4), "legR": (-90, 0, -4), "armR": (-40, 0, 10),
                 "armL": (-40, 0, -10), "head": (-14, 0, 0)},
    "cheer":  {"armL": (-170, 25, 0), "armR": (-170, -25, 0), "head": (-10, 0, 0)},
    "point":  {"armR": (-90, 0, 0), "armL": (0, 6, 0)},
    "speech": {"armR": (-115, -20, 0), "armL": (-45, 0, 0), "head": (-6, 0, 0)},
    "hold_up": {"armL": (-150, 12, 0), "armR": (-150, -12, 0), "head": (-12, 0, 0)},
    "present": {"armL": (-78, 0, -6), "armR": (-78, 0, 6), "head": (-6, 0, 0)},
    "mic":    {"armR": (-75, 0, 20), "armL": (0, 6, 0), "head": (-4, 0, 0)},
    "walk":   {"legL": (-25, 0, 0), "legR": (25, 0, 0), "armL": (25, 0, 0), "armR": (-25, 0, 0)},
    "shrug":  {"armL": (-20, 45, 0), "armR": (-20, -45, 0), "head": (0, 10, 0)},
}


def character(name, *, skin=0, shirt=(0.1, 0.55, 0.55), sleeves=None, pants=(0.12, 0.14, 0.3),
              shoes=(0.08, 0.08, 0.1), hair=(0.08, 0.05, 0.04), hair_style="short",
              hat=None, hat_color=(0.9, 0.45, 0.2), brows=0.0, mouth="smile", extras=(),
              loc=(0, 0, 0), rot_z=0.0, pose="idle", scale=1.0):
    """Blocky character, ~2.7 m. Returns the root empty; joints are child empties
    named <name>.armL/.armR/.legL/.legR/.head so they can be posed or animated."""
    skin_c = C["skin"][skin] if isinstance(skin, int) else skin
    m_skin, m_shirt = mat(skin_c, 0.5), mat(shirt, 0.65)
    m_sleeve = mat(sleeves or shirt, 0.65)
    m_pants, m_shoes = mat(pants, 0.7), mat(shoes, 0.4)
    m_dark, m_white = mat((0.02, 0.02, 0.025), 0.25), mat((1, 1, 1), 0.3, emit=0.3)
    m_hair = mat(hair, 0.6)

    root = empty(name, loc)
    root.rotation_euler[2] = rot_z
    root.scale = (scale,) * 3
    j = {}
    j["torso"] = empty(f"{name}.torso", (0, 0, 1.0), root)
    box(f"{name}_torso", (1.0, 0.5, 1.0), (0, 0, 0.5), m_shirt, 0.05, parent=j["torso"])
    for side, sx in (("L", -1), ("R", 1)):
        a = j[f"arm{side}"] = empty(f"{name}.arm{side}", (0.75 * sx, 0, 0.88), j["torso"])
        box(f"{name}_sleeve{side}", (0.48, 0.48, 0.76), (0, 0, -0.28), m_sleeve, 0.05, parent=a)
        box(f"{name}_hand{side}", (0.44, 0.44, 0.24), (0, 0, -0.79), m_skin, 0.07, parent=a)
        lg = j[f"leg{side}"] = empty(f"{name}.leg{side}", (0.25 * sx, 0, 1.0), root)
        box(f"{name}_leg{side}", (0.49, 0.5, 0.84), (0, 0, -0.42), m_pants, 0.04, parent=lg)
        box(f"{name}_shoe{side}", (0.5, 0.58, 0.18), (0, -0.04, -0.91), m_shoes, 0.06, parent=lg)
    h = j["head"] = empty(f"{name}.head", (0, 0, 1.0), j["torso"])
    box(f"{name}_head", (0.64, 0.62, 0.62), (0, 0, 0.33), m_skin, 0.14, parent=h)
    # face (front = -y)
    fy = -0.315
    for sx in (-1, 1):
        box(f"{name}_eye", (0.085, 0.03, 0.135), (0.12 * sx, fy, 0.36), m_dark, 0.03, parent=h)
        box(f"{name}_glint", (0.028, 0.01, 0.035), (0.12 * sx + 0.018, fy - 0.017, 0.395),
            m_white, 0.0, parent=h)
        if brows is not None:
            box(f"{name}_brow", (0.14, 0.03, 0.035), (0.12 * sx, fy, 0.5), m_hair, 0.012,
                rot=(0, D(brows) * sx, 0), parent=h)
    if mouth == "smile":
        for i in range(5):
            t = (i - 2) / 2
            box(f"{name}_mouth", (0.045, 0.025, 0.03), (t * 0.09, fy, 0.21 - 0.03 * (1 - t * t)),
                m_dark, 0.01, parent=h)
    elif mouth == "open":
        box(f"{name}_mouth", (0.1, 0.03, 0.1), (0, fy, 0.2), m_dark, 0.04, parent=h)
    elif mouth == "flat":
        box(f"{name}_mouth", (0.14, 0.025, 0.03), (0, fy, 0.2), m_dark, 0.01, parent=h)
    # hair
    covered = hat in ("beanie", "tophat", "chef", "beret")
    if hair_style == "short":
        if not covered:
            box(f"{name}_hair", (0.68, 0.66, 0.16), (0, 0.01, 0.66), m_hair, 0.06, parent=h)
        box(f"{name}_hairback", (0.68, 0.18, 0.4), (0, 0.25, 0.5), m_hair, 0.06, parent=h)
    elif hair_style == "puffy":
        rnd = random.Random(name)
        for _ in range(14):
            sphere(f"{name}_curl", 0.13, (rnd.uniform(-0.28, 0.28), rnd.uniform(-0.2, 0.3),
                                          rnd.uniform(0.62, 0.78)), m_hair, parent=h)
    elif hair_style == "long":
        box(f"{name}_hair", (0.7, 0.68, 0.17), (0, 0.01, 0.66), m_hair, 0.07, parent=h)
        box(f"{name}_hairback", (0.72, 0.2, 0.85), (0, 0.27, 0.3), m_hair, 0.07, parent=h)
    # hats
    m_hat = mat(hat_color, 0.6)
    if hat == "beanie":
        sphere(f"{name}_beanie", 0.36, (0, 0.01, 0.62), m_hat, scale=(1, 0.98, 0.62), parent=h)
        cyl(f"{name}_beaniebrim", 0.36, 0.13, (0, 0.01, 0.6), mat([c * 0.8 for c in hat_color]),
            parent=h)
    elif hat == "tophat":
        m_black = mat((0.03, 0.03, 0.035), 0.35)
        cyl(f"{name}_brim", 0.47, 0.04, (0, 0, 0.66), m_black, parent=h)
        cyl(f"{name}_crown", 0.28, 0.55, (0, 0, 0.94), m_black, parent=h)
        cyl(f"{name}_band", 0.285, 0.09, (0, 0, 0.73), mat((0.7, 0.08, 0.12)), parent=h)
    elif hat == "chef":
        m_w = mat((0.97, 0.97, 0.95), 0.7)
        cyl(f"{name}_chef", 0.31, 0.24, (0, 0, 0.75), m_w, parent=h)
        sphere(f"{name}_chefpuff", 0.42, (0, 0, 0.98), m_w, scale=(1, 1, 0.62), parent=h)
    elif hat == "beret":
        sphere(f"{name}_beret", 0.4, (0.05, 0, 0.67), m_hat, scale=(1, 1, 0.3), parent=h)
    elif hat == "party":
        cyl(f"{name}_party", 0.16, 0.42, (0, 0, 0.86), m_hat, r2=0.0, parent=h)
    # extras
    for ex in extras:
        if ex == "sash":
            box(f"{name}_sash", (1.08, 0.53, 0.16), (0, 0, 0.5), mat((0.75, 0.1, 0.15)), 0.02,
                rot=(0, D(-40), 0), parent=j["torso"])
        elif ex == "apron":
            box(f"{name}_apron", (0.86, 0.04, 1.2), (0, -0.27, 0.3), mat((0.97, 0.97, 0.95)),
                0.02, parent=j["torso"])
        elif ex == "notebook":
            box(f"{name}_notebook", (0.5, 0.06, 0.62), (0, -0.25, -0.95), mat((0.1, 0.55, 0.55)),
                0.02, rot=(D(-80), 0, 0), parent=j["armL"])
            box(f"{name}_pages", (0.46, 0.065, 0.58), (0, -0.21, -0.95), mat((0.97, 0.95, 0.9)),
                0.01, rot=(D(-80), 0, 0), parent=j["armL"])
        elif ex == "pen":
            cyl(f"{name}_pen", 0.025, 0.4, (0, -0.2, -0.95), mat((0.9, 0.2, 0.25)),
                rot=(D(60), 0, 0), parent=j["armR"])
        elif ex == "bread":  # presented in front of the chest, fits the "present" pose
            box(f"{name}_bread", (1.5, 0.55, 0.45), (0, -0.95, 1.95), mat((0.62, 0.33, 0.1), 0.8),
                0.2, parent=root)
        elif ex == "mic":
            cyl(f"{name}_mic", 0.06, 0.32, (0, -0.15, -1.0), mat((0.1, 0.1, 0.12), 0.3, metal=0.8),
                rot=(D(70), 0, 0), parent=j["armR"])
            sphere(f"{name}_micball", 0.1, (0, -0.31, -1.05), mat((0.5, 0.5, 0.55), 0.35, metal=0.9),
                   parent=j["armR"])
        elif ex == "suitcase":
            box(f"{name}_case", (0.2, 0.75, 0.55), (0, 0, -1.25), mat((0.45, 0.22, 0.1), 0.6), 0.05,
                parent=j["armR"])
        elif ex == "glasses":
            for sx in (-1, 1):
                box(f"{name}_lens", (0.2, 0.02, 0.16), (0.12 * sx, -0.335, 0.37),
                    mat((0.05, 0.05, 0.06), 0.15), 0.02, parent=h)
    root["joints"] = list(j)
    apply_pose(name, pose)
    return root


def joint(name, part):
    return bpy.data.objects[f"{name}.{part}"]


def apply_pose(name, pose, frame=None):
    """Set a pose from POSES (or a dict). With frame=..., also keyframes it."""
    p = POSES.get(pose, {}) if isinstance(pose, str) else pose
    for part in ("armL", "armR", "legL", "legR", "head"):
        o = joint(name, part)
        o.rotation_euler = Euler([D(a) for a in p.get(part, (0, 0, 0))])
        if frame is not None:
            o.keyframe_insert("rotation_euler", frame=frame)


# --------------------------------------------------------------------------- world
def night_sky(strength=1.0, stars=True):
    w = bpy.data.worlds.new("night")
    scene().world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*C["night_horizon"], 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (*C["night_zenith"], 1)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    color_out = ramp.outputs["Color"]
    if stars:
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 90
        st = nt.nodes.new("ShaderNodeMapRange")
        st.inputs["From Min"].default_value = 0.05
        st.inputs["From Max"].default_value = 0.0
        st.inputs["To Max"].default_value = 5.0
        nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], st.inputs["Value"])
        mask = nt.nodes.new("ShaderNodeMath")
        mask.operation = "MULTIPLY"
        nt.links.new(st.outputs["Result"], mask.inputs[0])
        nt.links.new(sep.outputs["Z"], mask.inputs[1])   # no stars at the horizon
        add = nt.nodes.new("ShaderNodeMix")
        add.data_type = "RGBA"
        add.blend_type = "ADD"
        add.inputs["Factor"].default_value = 1.0
        nt.links.new(color_out, add.inputs[6])
        nt.links.new(mask.outputs[0], add.inputs[7])
        color_out = add.outputs[2]
    nt.links.new(color_out, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength


def moonlight(energy=0.5, rot=(55, 0, 160)):
    s = bpy.data.lights.new("moonlight", "SUN")
    s.energy, s.color, s.angle = energy, (0.55, 0.62, 1.0), D(1.5)
    o = link(bpy.data.objects.new("moonlight", s))
    o.rotation_euler = Euler([D(a) for a in rot])
    return o


def area(name, loc, target, energy, color=(1, 1, 1), size=3.0):
    l = bpy.data.lights.new(name, "AREA")
    l.energy, l.color, l.size = energy, color, size
    o = link(bpy.data.objects.new(name, l))
    o.location = loc
    aim(o, target)
    return o


def point(name, loc, energy, color=(1, 1, 1), radius=0.3):
    l = bpy.data.lights.new(name, "POINT")
    l.energy, l.color, l.shadow_soft_size = energy, color, radius
    o = link(bpy.data.objects.new(name, l))
    o.location = loc
    return o


def spot(name, loc, target, energy, color=(1, 1, 1), size_deg=35, blend=0.3):
    l = bpy.data.lights.new(name, "SPOT")
    l.energy, l.color, l.spot_size, l.spot_blend = energy, color, D(size_deg), blend
    l.shadow_soft_size = 0.2
    o = link(bpy.data.objects.new(name, l))
    o.location = loc
    aim(o, target)
    return o


def aim(o, target):
    d = Vector(target) - Vector(o.location)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=35, fstop=None, focus=None, name="cam"):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_end = 2000
    o = link(bpy.data.objects.new(name, cd))
    o.location = loc
    aim(o, target)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = focus or (Vector(target) - Vector(loc)).length
    scene().camera = o
    return o


def moon(loc=(40, 220, 70), r=14, strength=6.0):
    m = bpy.data.materials.new("moon")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.82, 0.76, 0.62, 1)
    ramp.color_ramp.elements[1].color = (*C["moon"], 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    o = sphere("moon", r, loc, m)
    o.visible_shadow = False
    return o


# --------------------------------------------------------------------------- town
def house(name, x, y, w, d, h, wall, roof, facing=1, rnd=None, poster=False):
    """House centered at (x, y); facing=+1: front looks to +x (street at +x), -1: to -x."""
    rnd = rnd or random.Random(name)
    box(f"{name}_body", (w, d, h), (x, y, h / 2), mat(wall, 0.85), 0.06)
    rh = w * 0.42
    verts = [(-w / 2 - 0.25, -d / 2 - 0.25, 0), (w / 2 + 0.25, -d / 2 - 0.25, 0), (0, -d / 2 - 0.25, rh),
             (-w / 2 - 0.25, d / 2 + 0.25, 0), (w / 2 + 0.25, d / 2 + 0.25, 0), (0, d / 2 + 0.25, rh)]
    faces = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    poly(f"{name}_roof", verts, faces, mat(roof, 0.6), loc=(x, y, h))
    fx = x + facing * (w / 2 + 0.03)
    floors = max(1, int((h - 0.6) // 2.4))
    m_win = mat(C["window"], 0.4, emit=rnd.choice([3.0, 4.5, 6.0]))
    m_win_off = mat((0.08, 0.09, 0.14), 0.2)
    m_pink = mat(C["window_pink"], 0.4, emit=5.0)
    m_frame = mat((0.95, 0.95, 0.97), 0.6)
    for f in range(floors):
        z = 1.6 + f * 2.4
        for k in (-1, 1):
            if f == 0 and k == 1:
                continue
            yy = y + k * d * 0.25
            r = rnd.random()
            m_w = m_win if r < 0.62 else (m_pink if r < 0.75 else m_win_off)
            box(f"{name}_winframe", (0.08, 1.15, 1.45), (fx, yy, z), m_frame, 0.02)
            box(f"{name}_win", (0.1, 0.95, 1.25), (fx + facing * 0.01, yy, z), m_w, 0.0)
    box(f"{name}_door", (0.12, 1.1, 2.0), (fx, y + d * 0.25, 1.0), mat((0.3, 0.16, 0.1), 0.6), 0.03)
    if poster:
        plane(f"{name}_poster", 2.2, 3.3, (fx + facing * 0.05, y - d * 0.25, max(h * 0.55, 3.3)),
              image_mat("poster.png", emit=0.35, repeat=False),
              rot=(0, 0, D(90) * facing))


def ribbon(name, pts, width=1.2, tile=None, z_wave=0.0, emit=0.35, material=None, upright=False,
           u0=0.0, flow=0.0):
    """Paper ribbon with endless text along a polyline of (x, y, z) points.
    upright=True: the ribbon stands like a banner (text faces -y) instead of lying flat."""
    tile = tile or width * (4096 / 192)
    verts, uvs, faces = [], [], []
    acc = 0.0
    pts = [Vector(p) for p in pts]
    for i, p in enumerate(pts):
        if i:
            acc += (p - pts[i - 1]).length
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = Vector((0, 0, width / 2)) if upright else Vector((-t.y, t.x, 0)).normalized() * (width / 2)
        z = math.sin(acc * 0.6) * z_wave
        for s, v in ((-1, 0.0), (1, 1.0)):
            verts.append(tuple(p + side * s + Vector((0, 0, z))))
            uvs.append((u0 + acc / tile, v))
    for i in range(len(pts) - 1):
        a = i * 2
        faces.append((a, a + 2, a + 3, a + 1))
    m = material or image_mat("ribbon.png", emit=emit, flow=flow)
    o = poly(name, verts, faces, m, uvs=uvs, smooth=True)
    return o


def meander(y0, y1, x_amp=1.6, z=0.04, step=0.5, phase=0.0, freq=0.12):
    n = int(abs(y1 - y0) / step) + 1
    return [(math.sin(phase + (y0 + i * step) * freq) * x_amp, y0 + i * step, z) for i in range(n)]


def string_lights(name, a, b, n=18, sag=0.8, r=0.08, strength=7):
    a, b = Vector(a), Vector(b)
    bm_mesh = sphere_mesh(r, 12)
    wire = []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
        wire.append(p)
        if 0 < i < n:
            col = C["bulbs"][i % len(C["bulbs"])]
            obj(f"{name}_bulb", bm_mesh, mat(col, 0.3, emit=strength), tuple(p))
    for i in range(n):
        p, q = wire[i], wire[i + 1]
        mid, d = (p + q) / 2, q - p
        c = cyl(f"{name}_wire", 0.012, d.length, tuple(mid), mat((0.02, 0.02, 0.02)), segs=6)
        c.rotation_euler = d.to_track_quat("Z", "Y").to_euler()


def tree(name, x, y, s=1.0):
    cyl(f"{name}_trunk", 0.2 * s, 1.2 * s, (x, y, 0.6 * s), mat((0.25, 0.15, 0.08), 0.8), segs=8)
    green = mat((0.04, 0.14, 0.07), 0.8)
    for k, (r, z) in enumerate(((1.4, 1.8), (1.1, 2.8), (0.75, 3.7))):
        cyl(f"{name}_leaf{k}", r * s, 1.4 * s, (x, y, z * s), green, r2=0.05, segs=8)


def lamp(name, x, y, h=4.2):
    m = mat((0.06, 0.06, 0.07), 0.4, metal=0.6)
    cyl(f"{name}_pole", 0.08, h, (x, y, h / 2), m, segs=10)
    sphere(f"{name}_bulb", 0.28, (x, y, h + 0.1), mat((1.0, 0.82, 0.55), 0.3, emit=25))
    point(f"{name}_light", (x, y, h - 0.2), 220, (1.0, 0.8, 0.55), 0.3)


def town(length=110, street_w=9.0, seed=4, posters=True, ribbons=True, lights=True,
         ribbon_flow=0.0, trees=40):
    """Street along +y from y=0. Houses on both sides, ribbons flowing down the street."""
    rnd = random.Random(seed)
    box("ground", (400, 400, 0.2), (0, 60, -0.1), mat(C["grass"], 0.9), 0)
    box("street", (street_w, length + 40, 0.06), (0, length / 2, 0.0), mat(C["asphalt"], 0.6), 0)
    for sx in (-1, 1):
        box(f"sidewalk{sx}", (2.4, length + 40, 0.2), (sx * (street_w / 2 + 1.2), length / 2, 0.06),
            mat(C["sidewalk"], 0.8), 0.03)
    y = -6.0
    i = 0
    while y < length:
        for sx in (-1, 1):
            w, d, h = rnd.uniform(5.5, 7.5), rnd.uniform(6.5, 8.5), rnd.choice([5.2, 7.6, 7.6, 10.0])
            house(f"house{i}{'L' if sx < 0 else 'R'}", sx * (street_w / 2 + 2.4 + w / 2), y + d / 2, w, d,
                  h, rnd.choice(C["walls"]), rnd.choice(C["roofs"]), facing=-sx, rnd=rnd,
                  poster=posters and rnd.random() < 0.35)
        y += rnd.uniform(8.5, 10.0)
        i += 1
    if lights:
        for k, yy in enumerate(range(4, length, 9)):
            string_lights(f"lights{k}", (-street_w / 2 - 2.2, yy, 6.2), (street_w / 2 + 2.2, yy + 3, 6.4))
        for k, yy in enumerate(range(0, length, 18)):
            lamp(f"lampL{k}", -street_w / 2 - 0.6, yy)
            lamp(f"lampR{k}", street_w / 2 + 0.6, yy + 9)
    for k in range(trees):  # trees behind the houses
        sx = rnd.choice((-1, 1))
        tree(f"tree{k}", sx * rnd.uniform(18, 40), rnd.uniform(-10, length + 20), rnd.uniform(1.4, 2.4))
    if ribbons:
        ribbon("river1", meander(-15, length + 10, 1.8, 0.05, phase=0.0), width=1.3, z_wave=0.03,
               flow=ribbon_flow)
        ribbon("river2", meander(-15, length + 10, 1.2, 0.07, phase=2.2, freq=0.09), width=0.9,
               z_wave=0.02, flow=ribbon_flow)


# --------------------------------------------------------------------------- render
def render_settings(res=(1080, 1920), pct=50, samples=24, fps=24):
    sc = scene()
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = pct
    sc.render.fps = fps
    sc.render.use_persistent_data = True
    # PBR Neutral keeps the saturated toy colours (AgX washes bright orange out to peach)
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    sc.view_settings.exposure = 0.0
    return sc


def gpu_if_available():
    """At home: use the graphics card (CUDA/OptiX/HIP/Metal) if Blender finds one."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == backend
                scene().cycles.device = "GPU"
                return backend
        except TypeError:
            continue
    return "CPU"


def render_still(path):
    sc = scene()
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


# --------------------------------------------------------------------------- animation helpers
def ghost_mat(color=(0.55, 0.85, 1.0), alpha=0.35, emit=1.5):
    m = bpy.data.materials.new("ghost")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Alpha"].default_value = alpha
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = emit
    return m


def ghostify(root_name, material):
    """Give every mesh of a character the same (translucent) material."""
    root = bpy.data.objects[root_name]
    for o in root.children_recursive:
        if o.type == "MESH":
            for sl in o.material_slots:
                sl.material = material


def day_sky(strength=1.0, sun=4.0):
    w = bpy.data.worlds.new("day")
    scene().world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.85, 0.80, 0.70, 1)
    ramp.color_ramp.elements[1].position = 0.5
    ramp.color_ramp.elements[1].color = (0.30, 0.55, 0.95, 1)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    s_ = bpy.data.lights.new("sun", "SUN")
    s_.energy, s_.color, s_.angle = sun, (1.0, 0.93, 0.82), D(3)
    o = link(bpy.data.objects.new("sun", s_))
    o.rotation_euler = Euler((D(40), D(10), D(-35)))
    return o


def look_rot(loc, target):
    return (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def key_cam(cam, frame, loc, target, lens=None):
    rot = look_rot(loc, target)
    rot.make_compatible(cam.rotation_euler)   # no 360-degree spins between keys
    cam.location = loc
    cam.rotation_euler = rot
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
    if lens:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=frame)


def key_loc(o, frame, loc=None, rot_z=None):
    if loc is not None:
        o.location = loc
    o.keyframe_insert("location", frame=frame)
    if rot_z is not None:
        o.rotation_euler[2] = rot_z
        o.keyframe_insert("rotation_euler", index=2, frame=frame)


def key_scale(o, frame, s):
    o.scale = (s, s, s) if isinstance(s, (int, float)) else s
    o.keyframe_insert("scale", frame=frame)


def show_between(objs, f_on, f_off=None):
    """Object(s) only visible (in render) from frame f_on to f_off."""
    objs = objs if isinstance(objs, (list, tuple)) else [objs]
    for o in objs:
        for oo in [o, *o.children_recursive]:
            oo.hide_render = True
            oo.keyframe_insert("hide_render", frame=1)
            oo.hide_render = False
            oo.keyframe_insert("hide_render", frame=f_on)
            if f_off:
                oo.hide_render = True
                oo.keyframe_insert("hide_render", frame=f_off)
            constant(oo)


def constant(o):
    ad = o.animation_data
    if not ad or not ad.action:
        return
    for fc in _fcurves(ad.action):
        if fc.data_path == "hide_render":
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def _fcurves(action):
    """F-curves of an action (Blender 4.4+ layered actions and older flat actions)."""
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return list(action.fcurves)
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out += list(bag.fcurves)
    return out


def pose_keys(name, keys):
    """keys: [(frame, pose_name_or_dict), ...] - keyframe a sequence of poses."""
    for frame, pose in keys:
        apply_pose(name, pose, frame=frame)


def walk(name, f0, f1, start, end, step_frames=7):
    """Walk the character root from start to end (x, y, z) with a simple leg/arm swing."""
    root = bpy.data.objects[name]
    d = Vector(end) - Vector(start)
    rot = math.atan2(-d.x, d.y) + math.pi if d.length > 0.01 else root.rotation_euler[2]
    key_loc(root, f0, start, rot)
    key_loc(root, f1, end, rot)
    f, flip = f0, 1
    while f <= f1:
        apply_pose(name, {"legL": (-25 * flip, 0, 0), "legR": (25 * flip, 0, 0),
                          "armL": (25 * flip, 4, 0), "armR": (-25 * flip, -4, 0)}, frame=f)
        f += step_frames
        flip = -flip
    apply_pose(name, "idle", frame=f1 + 4)


def book(name, png, loc, size=(0.9, 0.25, 1.25), rot=(0, 0, 0), emit=0.6):
    """A book standing upright; cover = png on the front (-y)."""
    root = empty(name, loc)
    root.rotation_euler = Euler([D(a) for a in rot])
    box(f"{name}_body", size, (0, 0, size[2] / 2), mat((0.95, 0.92, 0.85), 0.8), 0.02, parent=root)
    plane(f"{name}_cover", size[0] * 0.98, size[2] * 0.98, (0, -size[1] / 2 - 0.006, size[2] / 2),
          image_mat(png, emit=emit, repeat=False), parent=root)
    return root
