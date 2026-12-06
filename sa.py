from panda3d.core import loadPrcFileData
loadPrcFileData("", """
sync-video #f
textures-power-2 down
max-texture-dimension 1024
texture-minfilter linear
texture-magfilter linear
hardware-animated-vertices #f
framebuffer-multisample 0
multisamples 0
gl-check-errors #f
show-frame-rate-meter #t
""")

import functools
import glob
import json
import math
import os
import random
import struct
import wave

from direct.showbase.ShowBase import ShowBase
from direct.task import Task
from panda3d.core import (AmbientLight, BitMask32, CardMaker, ColorBlendAttrib, DirectionalLight, Filename,
                          Fog, Geom, GeomNode, GeomTriangles, GeomVertexData,
                          GeomVertexFormat, GeomVertexWriter, Mat4, NodePath,
                          OmniBoundingVolume, TexGenAttrib, TextNode,
                          PNMImage, Point3, Texture, TextureStage,
                          TransparencyAttrib, Vec3, WindowProperties)
try:
    from panda3d.bullet import (BulletBoxShape, BulletCapsuleShape,
                                BulletRigidBodyNode, BulletWorld, ZUp)
    _BULLET_OK = True
except Exception:
    _BULLET_OK = False

USE_BULLET = False
SUN_AZ_RISE = -50.0
SUN_AZ_SET = 130.0
WALK_SPEED_MPS = 1.588
RUN_SPEED_MPS = 5.136
SPRINT_SPEED_MPS = 8.334
PLAYER_HEIGHT_M = 1.77
PLAYER_MASS_KG = 68.0
MOUSE_SENS = 0.22
CAM_DIST_MIN, CAM_DIST_MAX = 2.6, 18.0
CAR_ROLL_SIGN = 1.0
CAR_VISUAL_STEER = True
SEAT_OVERRIDE = {
    "proc_roadster.proc": (-0.36, 0.00, -0.20),
    "proc_police.proc":   (-0.36, 0.00, -0.20),
    "proc_supercar.proc": (-0.36, 0.00, -0.20),
    "rx7.bam":            (-0.36, -0.24, -0.22),
    "challenger.bam":     (-0.38, -0.18, -0.13),
    "motorcycle.bam":     (0.00, -0.12, -0.14),
}

SEA_SIDE = "right"
INLAND_SIDE = "left"
HX_PROMENADE = 11.0
HX_ROAD = -1.5
HX_SIDEWALK = -13.0
HX_FACADE = -17.0
HX_SAND = 28.5


def corniche_to_world(y_pos, hx):
    return (500.0 - y_pos, hx - 11.0)


TURN_SPEED = 120.0
CAM_DIST = 3.55
CAM_HEIGHT = 1.44
STONE_GAP_X = (-30.0, 18.0, 180.0, 300.0, 320.0, 440.0, 470.0)
STAIR_X = (490.0, 200.0, -300.0)
STAIR_HALF = 2.0
FAV_STAIR_HALF = 3.0
PLAYER_RADIUS = 0.28
HEMI_FILL = True
EXTERNAL_CARS = {}
EXTERNAL_CAR_SPAWNS = []
CAR_DIMS_EXTRA = {}
STAIR_SAFE = 4.5
CROSS_STREET_W = 8.0
LEN = 1000.0
HX = LEN / 2.0
SEA_Y = 50.0
SEA_Z = -0.2
PORT_LEN = 300.0
BR_X0, BR_UP_END, BR_DOWN_START, BR_X1, BR_END = -540.0, -730.0, -1090.0, -1280.0, -1350.0
DECK_Z = 24.0
BR_Y0, BR_Y1 = -25.8, 4.8
LM_FOG_NEAR, LM_FOG_FAR = 220.0, 1250.0
WORLD_MIN_X = -1878.0
WORLD_MAX_X = HX + PORT_LEN
SHORE_Y = 29.0
WADE_MAX_DEPTH_M = 1.05
SWIM_MIN_DEPTH_M = 1.20
SWIM_SPEED_MPS = 2.0
SWIM_FLOAT_OFFSET = 0.95
SEABED_PROFILE = ((27.0, -0.25), (30.0, -0.6), (34.0, -1.4), (40.0, -2.6),
                  (48.0, -4.2), (58.0, -5.8), (70.0, -7.4), (85.0, -9.2),
                  (100.0, -10.5))

FEATURES = {
    "breakwater": True,
    "beach_props": True,
    "promenade_props": True,
    "background_buildings": True,
    "road_detail": True,
    "plaza": True,
    "furniture": True,
    "inland_facades": True,
    "landmarks": True,
    "stretch350": True,
    "vehicles": True,
}

GLASS_TEXTURE_FILES = {"window": "glass_window.png", "balcony": "glass_balcony.png"}
GLASS_TINT = (0.11, 0.15, 0.19)
GLASS_ALPHA = {"window": 0.46, "balcony": 0.30}
GLASS_WINDOWS_TRANSPARENT = False

BLDG_TEX_LIBRARY = {
    "brick":   ["brick_red.png", "brick_brown.png", "brick_grey.png", "brick_old.png"],
    "plaster": ["facade_white.png", "facade_yellow.png", "facade_beige.png", "concrete_worn.png"],
    "wood":    ["wood_dark.png", "wood_planks.png", "wood_old.png"],
    "glass":   ["glass_blue.png", "glass_dark.png", "glass_green.png", "glass_reflective.png"],
    "metal":   ["metal_rusty.png", "metal_painted.png", "corrugated_iron.png", "corrugated_white.png", "rough_metal.png"],
}
BLDG_TEX_SCALE = {"brick": (1.3, 2.0), "plaster": (0.7, 1.2), "wood": (1.0, 1.6), "glass": (0.6, 1.1), "metal": (0.8, 1.4)}
BLDG_TEX_MIPMAPS = False
BLDG_TEX_GAIN = 1.12
BLDG_FALLBACK_TINTS = {
    "brick":   [(1.00, 0.62, 0.50), (0.78, 0.50, 0.42), (0.70, 0.68, 0.66), (0.90, 0.58, 0.40)],
    "plaster": [(0.98, 0.97, 0.94), (1.00, 0.90, 0.62), (0.94, 0.86, 0.72), (0.74, 0.74, 0.76)],
    "wood":    [(0.55, 0.38, 0.26), (0.70, 0.50, 0.32), (0.45, 0.32, 0.24)],
    "glass":   [(0.45, 0.60, 0.78), (0.28, 0.34, 0.40), (0.40, 0.62, 0.58), (0.55, 0.65, 0.75)],
    "metal":   [(0.72, 0.42, 0.28), (0.52, 0.58, 0.66), (0.62, 0.62, 0.60)],
}
SKYSCRAPERS = True
TOWER_CHANCE = 0.45
TOWER_TYPES = ("setback", "curtain", "wrap", "classical")
FAVELA_DETAIL = 0.70
GLASS_ENV_REFLECTION = False

NEAR_SHADOWS = False
NEAR_SHADOW_RANGE = 22.0
NEAR_SHADOW_MIN_H = 3.0
NEAR_SHADOW_MAX_LEN = 12.0
NEAR_SHADOW_TINT = (0.74, 0.77, 0.83)
NEAR_SHADOW_RING_TINT = (0.91, 0.92, 0.94)
NEAR_SHADOW_REBUILD_M = 6.0

FOG_NEAR, FOG_FAR = 140.0, 680.0
GRID_CELL = 45.0
GRID_RANGE = 3
TRAFFIC_COUNT = 14
RAIN_DROPS = 110
RAIN_LEVEL = 0.0
RAIN_OVERLAY_FILE = "rain_streaks.png"
RAIN_OVERLAY_LAYERS = 1
WET_ROAD_FILE = "wet_asphalt.jpg"
WET_ROAD_BRIGHTNESS = 2.15
WET_ROAD_TILE = 2.6
LIGHTNING = True
RAIN_SFX = {"rain": "rain_loop", "thunder": "thunder", "wind": "wind_loop"}
FOG_SLICES = (
    (0.0, 48.0, 0.30, 0.16,  0.014, 0.006),
    (0.0, 56.0, 1.35, 0.10, -0.010, 0.005),
)
HORIZON_ROWS = ((-0.7, 1.0), (0.0, 0.88), (0.045, 0.42), (0.14, 0.0))
SKY_DIM = {"day": (0.90, 0.94, 1.0), "sunset": (1.0, 0.86, 0.72), "night": (0.35, 0.40, 0.55)}
METAL_TEXTURE_FILE = "rough_metal.png"
ROAD_BRIGHTNESS = 1.65
CHAR_SHADOW_ALPHA = 0.52
CAR_AO_STRENGTH = 3.4
CAMERA_FOV = 58.0
CAMERA_FAR = 1650.0
ROAD_MARKINGS = True
PAVE_TEX_SCALE = 5.5
STREET_LAMP_SPACING = 25.0
STREET_LAMP_HEIGHT = 8.0
STREET_LAMP_Y = -20.4
CONTACT_SHADOW_ALPHA = (0.0, 0.0)

RNG = random.Random(7)


def _base_dir():
    return os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()


@functools.lru_cache(maxsize=None)
def find_file(name):
    here = _base_dir()
    for p in (os.path.join(here, name), os.path.join(here, "character", name),
              os.path.join(here, "textures", name)):
        if os.path.exists(p):
            return p
    home = os.path.expanduser("~")
    for root in (os.path.join(home, "Desktop"), os.path.join(home, "Downloads")):
        if os.path.isdir(root):
            hits = glob.glob(os.path.join(root, "**", name), recursive=True)
            if hits:
                return hits[0]
    return None


def make_box(w, d, h, color):
    fmt = GeomVertexFormat.getV3n3c4t2()
    vd = GeomVertexData("box", fmt, Geom.UHStatic)
    vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
    x, y, z = w / 2.0, d / 2.0, h
    faces = [
        ((0, 0, 1), [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]),
        ((0, 0, -1), [(-x, y, 0), (x, y, 0), (x, -y, 0), (-x, -y, 0)]),
        ((0, -1, 0), [(-x, -y, 0), (x, -y, 0), (x, -y, z), (-x, -y, z)]),
        ((0, 1, 0), [(x, y, 0), (-x, y, 0), (-x, y, z), (x, y, z)]),
        ((-1, 0, 0), [(-x, y, 0), (-x, -y, 0), (-x, -y, z), (-x, y, z)]),
        ((1, 0, 0), [(x, -y, 0), (x, y, 0), (x, y, z), (x, -y, z)]),
    ]
    prim = GeomTriangles(Geom.UHStatic)
    i = 0
    for n, quad in faces:
        for p in quad:
            vw.addData3(*p)
            nw.addData3(*n)
            cw.addData4(*color)
            if n[2] != 0:
                tw.addData2((p[0] + x) / 4.0, (p[1] + y) / 4.0)
            elif n[1] != 0:
                tw.addData2((p[0] + x) / 4.0, p[2] / 4.0)
            else:
                tw.addData2((p[1] + y) / 4.0, p[2] / 4.0)
        prim.addVertices(i, i + 1, i + 2)
        prim.addVertices(i, i + 2, i + 3)
        i += 4
    geom = Geom(vd)
    geom.addPrimitive(prim)
    node = GeomNode("box")
    node.addGeom(geom)
    return NodePath(node)


def make_box_open(w, d, h, color, skip=()):
    fmt = GeomVertexFormat.getV3n3c4t2()
    vd = GeomVertexData("obox", fmt, Geom.UHStatic)
    vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
    x, y, z = w / 2.0, d / 2.0, h
    faces = [
        ((0, 0, 1), [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]),
        ((0, 0, -1), [(-x, y, 0), (x, y, 0), (x, -y, 0), (-x, -y, 0)]),
        ((0, -1, 0), [(-x, -y, 0), (x, -y, 0), (x, -y, z), (-x, -y, z)]),
        ((0, 1, 0), [(x, y, 0), (-x, y, 0), (-x, y, z), (x, y, z)]),
        ((-1, 0, 0), [(-x, y, 0), (-x, -y, 0), (-x, -y, z), (-x, y, z)]),
        ((1, 0, 0), [(x, -y, 0), (x, y, 0), (x, y, z), (x, -y, z)]),
    ]
    prim = GeomTriangles(Geom.UHStatic)
    i = 0
    for n, quad in faces:
        if n in skip:
            continue
        for pt in quad:
            vw.addData3(*pt)
            nw.addData3(*n)
            cw.addData4(*color)
            if n[2] != 0:
                tw.addData2((pt[0] + x) / 4.0, (pt[1] + y) / 4.0)
            elif n[1] != 0:
                tw.addData2((pt[0] + x) / 4.0, pt[2] / 4.0)
            else:
                tw.addData2((pt[1] + y) / 4.0, pt[2] / 4.0)
        prim.addVertices(i, i + 1, i + 2)
        prim.addVertices(i, i + 2, i + 3)
        i += 4
    geom = Geom(vd)
    geom.addPrimitive(prim)
    node = GeomNode("obox")
    node.addGeom(geom)
    return NodePath(node)


_SKIP_ALL_BUT_TOP = ((0, 0, -1), (0, -1, 0), (0, 1, 0), (-1, 0, 0), (1, 0, 0))


def make_cone(r, h, color, segs=9):
    fmt = GeomVertexFormat.getV3n3c4t2()
    vd = GeomVertexData("cone", fmt, Geom.UHStatic)
    vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
    prim = GeomTriangles(Geom.UHStatic)
    apex = (0, 0, h)
    ring = [(r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs), 0) for k in range(segs)]
    idx = 0
    for k in range(segs):
        a, b = ring[k], ring[(k + 1) % segs]
        n = (apex[0] - (a[0] + b[0]) / 2.0, apex[1] - (a[1] + b[1]) / 2.0, 0.4)
        ln = math.sqrt(sum(c * c for c in n)) or 1.0
        n = tuple(c / ln for c in n)
        for p, uv in ((a, (k / segs, 0.0)), (b, ((k + 1) / segs, 0.0)), (apex, ((k + 0.5) / segs, 1.0))):
            vw.addData3(*p)
            nw.addData3(*n)
            cw.addData4(*color)
            tw.addData2(*uv)
        prim.addVertices(idx, idx + 1, idx + 2)
        idx += 3
    geom = Geom(vd)
    geom.addPrimitive(prim)
    node = GeomNode("cone")
    node.addGeom(geom)
    return NodePath(node)


def make_cylinder(r, h, color, segs=10):
    fmt = GeomVertexFormat.getV3n3c4t2()
    vd = GeomVertexData("cyl", fmt, Geom.UHStatic)
    vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
    prim = GeomTriangles(Geom.UHStatic)
    idx = 0
    ring = [(r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs)) for k in range(segs)]
    for k in range(segs):
        a, b = ring[k], ring[(k + 1) % segs]
        n = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0, 0)
        ln = math.hypot(n[0], n[1]) or 1.0
        n = (n[0] / ln, n[1] / ln, 0)
        for p, uv in (((a[0], a[1], 0), (k / segs, 0.0)), ((b[0], b[1], 0), ((k + 1) / segs, 0.0)),
                      ((b[0], b[1], h), ((k + 1) / segs, 1.0)), ((a[0], a[1], h), (k / segs, 1.0))):
            vw.addData3(*p)
            nw.addData3(*n)
            cw.addData4(*color)
            tw.addData2(*uv)
        prim.addVertices(idx, idx + 1, idx + 2)
        prim.addVertices(idx, idx + 2, idx + 3)
        idx += 4
    for k in range(segs):
        a, b = ring[k], ring[(k + 1) % segs]
        for p in ((0, 0, h), (a[0], a[1], h), (b[0], b[1], h)):
            vw.addData3(*p)
            nw.addData3(0, 0, 1)
            cw.addData4(*color)
            tw.addData2(0.5, 0.5)
        prim.addVertices(idx, idx + 1, idx + 2)
        idx += 3
    geom = Geom(vd)
    geom.addPrimitive(prim)
    node = GeomNode("cyl")
    node.addGeom(geom)
    return NodePath(node)


def _build_smooth_grid_mesh(rings_pts, segs, colors_fn, uv_fn=None):
    n_rings = len(rings_pts)
    stride = segs + 1
    verts, cols, uvs = [], [], []
    for ri, rpts in enumerate(rings_pts):
        v_coord = 1.0 - (ri / max(1, n_rings - 1))
        for j in range(stride):
            p = rpts[j % segs]
            verts.append(p)
            cols.append(colors_fn(ri, n_rings, p))
            uvs.append(uv_fn(ri, n_rings, j, segs) if uv_fn else (j / float(segs), v_coord))

    tris = []
    for i in range(n_rings - 1):
        for j in range(segs):
            a = i * stride + j
            b = a + 1
            c = a + stride
            d = c + 1
            tris.append((a, c, b))
            tris.append((b, c, d))

    norms = [[0.0, 0.0, 0.0] for _ in range(len(verts))]
    for i0, i1, i2 in tris:
        p0, p1, p2 = verts[i0], verts[i1], verts[i2]
        e1x, e1y, e1z = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        e2x, e2y, e2z = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = e1y * e2z - e1z * e2y
        ny = e1z * e2x - e1x * e2z
        nz = e1x * e2y - e1y * e2x
        for idx in (i0, i1, i2):
            norms[idx][0] += nx
            norms[idx][1] += ny
            norms[idx][2] += nz

    for i in range(n_rings):
        a, b = i * stride, i * stride + segs
        sx = norms[a][0] + norms[b][0]
        sy = norms[a][1] + norms[b][1]
        sz = norms[a][2] + norms[b][2]
        norms[a] = [sx, sy, sz]
        norms[b] = [sx, sy, sz]

    fmt = GeomVertexFormat.getV3n3c4t2()
    vd = GeomVertexData("smooth_mesh", fmt, Geom.UHStatic)
    vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
    for p, n, col, uv in zip(verts, norms, cols, uvs):
        ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        if ln > 1e-8:
            nx, ny, nz = n[0] / ln, n[1] / ln, n[2] / ln
        else:
            nx, ny, nz = 0.0, 0.0, 1.0
        vw.addData3(*p)
        nw.addData3(nx, ny, nz)
        cw.addData4(*col)
        tw.addData2(*uv)

    prim = GeomTriangles(Geom.UHStatic)
    for i0, i1, i2 in tris:
        prim.addVertices(i0, i1, i2)
    geom = Geom(vd)
    geom.addPrimitive(prim)
    gn = GeomNode("organic")
    gn.addGeom(geom)
    return NodePath(gn)


def make_ellipsoid(rx, ry, rz, color=(1.0, 1.0, 1.0, 1.0), segs=18, rings=12, z_center=0.0, seam_back=False, uv_fn=None):
    a0 = math.pi * 0.5 if seam_back else 0.0
    rings_pts = []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        sp, cp = math.sin(phi), math.cos(phi)
        rings_pts.append([(rx * sp * math.cos(a0 + 2.0 * math.pi * j / segs),
                           ry * sp * math.sin(a0 + 2.0 * math.pi * j / segs),
                           z_center + rz * cp) for j in range(segs)])

    def _col(ri, nr, _p):
        u = ri / max(1, nr - 1)
        sh = 0.88 + 0.12 * (1.0 - u)
        return (color[0] * sh, color[1] * sh, color[2] * sh, color[3])

    return _build_smooth_grid_mesh(rings_pts, segs, _col, uv_fn=uv_fn)


def make_contoured_capsule(profile, length, color=(1.0, 1.0, 1.0, 1.0),
                           segs=16, cap_top=True, cap_bot=True, z_start=0.0, seam_back=False, uv_fn=None):
    a0 = math.pi * 0.5 if seam_back else 0.0
    rings_pts = []
    _, rx0, ry0 = profile[0]
    _, rx1, ry1 = profile[-1]
    if cap_top:
        cap_r = 0.5 * (rx0 + ry0)
        for ci in range(3):
            ang = math.pi * 0.5 * (ci / 3.0)
            s, c = math.sin(ang), math.cos(ang)
            rings_pts.append([(rx0 * s * math.cos(a0 + 2.0 * math.pi * j / segs),
                               ry0 * s * math.sin(a0 + 2.0 * math.pi * j / segs),
                               z_start + cap_r * 0.72 * c) for j in range(segs)])
    for u, rx, ry in profile:
        z = z_start - u * length
        rings_pts.append([(rx * math.cos(a0 + 2.0 * math.pi * j / segs),
                           ry * math.sin(a0 + 2.0 * math.pi * j / segs), z) for j in range(segs)])
    if cap_bot:
        cap_r = 0.5 * (rx1 + ry1)
        z_end = z_start - length
        for ci in range(1, 4):
            ang = math.pi * 0.5 * (ci / 3.0)
            s, c = math.cos(ang), math.sin(ang)
            rings_pts.append([(rx1 * s * math.cos(a0 + 2.0 * math.pi * j / segs),
                               ry1 * s * math.sin(a0 + 2.0 * math.pi * j / segs),
                               z_end - cap_r * 0.72 * c) for j in range(segs)])

    def _col(ri, nr, _p):
        u = ri / max(1, nr - 1)
        sh = 0.93 + 0.05 * math.sin(math.pi * u)
        return (color[0] * sh, color[1] * sh, color[2] * sh, color[3])

    return _build_smooth_grid_mesh(rings_pts, segs, _col, uv_fn=uv_fn)


def make_rounded_foot(segs=16):
    levels = [
        (-0.002,  0.006, 0.036, 0.044),
        (-0.018, -0.012, 0.041, 0.068),
        (-0.036, -0.044, 0.047, 0.105),
        (-0.054, -0.058, 0.050, 0.126),
        (-0.066, -0.060, 0.051, 0.130),
        (-0.075, -0.060, 0.047, 0.125),
    ]
    rings_pts = [[(0.0, 0.006, 0.004) for _ in range(segs)]]
    for z, yc, rx, ry in levels:
        rpts = []
        for j in range(segs):
            th = 2.0 * math.pi * j / segs
            cs, sn = math.cos(th), math.sin(th)
            taper = 0.84 if sn > 0.0 else (1.03 if sn > -0.6 else 0.92)
            rpts.append((rx * taper * cs, yc + ry * sn, z))
        rings_pts.append(rpts)
    rings_pts.append([(0.0, -0.060, -0.075) for _ in range(segs)])

    def _col(ri, nr, p):
        if p[2] < -0.064:
            return (0.72, 0.72, 0.74, 1.0)
        sh = 0.95 - 0.12 * (ri / max(1, nr - 1))
        return (sh, sh, sh, 1.0)

    return _build_smooth_grid_mesh(rings_pts, segs, _col)


def turn_towards(cur, target, max_step):
    diff = (target - cur + 180.0) % 360.0 - 180.0
    if abs(diff) <= max_step:
        return target
    return cur + (max_step if diff > 0 else -max_step)


CAR_SPECS = {
    "proc_roadster.proc": {
        "name": "Mercedes C200 Sedan", "tier": 0, "max_fwd": 34.0, "mass": 1480.0,
        "gear_top": (7.6, 13.2, 19.2, 25.5, 34.0),
        "gear_acc": (9.20, 7.45, 6.20, 5.15, 4.35),
        "grip": 7.80, "grip_hand": 0.88, "a_lat": 10.8, "steer_max": 0.63,
        "brake": 24.0, "shift_t": 0.10, "fwb": 52.0, "drag_m": 1.0,
        "torque_curve": (0.423, 0.581, 0.746, 1.0, 0.996, 0.881, 0.762, 0.673, 0.604),
        "top": {"max_fwd": 40.5, "gear_top": (9.0, 15.8, 23.0, 30.2, 40.5),
                "gear_acc": (9.20, 7.45, 6.20, 5.15, 4.35),
                "torque_curve": (0.423, 0.58, 0.747, 1.0, 0.997, 0.881, 0.763, 0.673, 0.603),
                "grip": 10.20, "a_lat": 14.2, "brake": 26.5},
        "max_hp": 110.0, "eng_pitch": (0.68, 1.25), "eng_vol": 0.34,
    },
    "proc_police.proc": {
        "name": "Mercedes E-Class Patrol", "tier": 2, "max_fwd": 60.0, "mass": 1780.0,
        "gear_top": (12.5, 18.0, 30.0, 42.1, 50.0, 60.0),
        "gear_acc": (14.55, 12.61, 10.96, 9.51, 8.2, 7.03),
        "grip": 8.68, "grip_hand": 0.82, "a_lat": 12.04, "steer_max": 0.68,
        "brake": 27.0, "shift_t": 0.25, "fwb": 54.0, "drag_m": 0.7,
        "torque_curve": (0.498, 0.59, 0.76, 0.878, 1.0, 0.97, 0.917, 0.865, 0.786),
        "top": {"max_fwd": 69.0, "gear_top": (14.4, 21.0, 34.5, 48.0, 57.5, 69.0),
                "gear_acc": (15.2, 13.2, 11.4, 9.9, 8.6, 7.4),
                "torque_curve": (0.498, 0.59, 0.76, 0.878, 1.0, 0.97, 0.917, 0.865, 0.786),
                "grip": 10.0, "a_lat": 13.4, "brake": 28.0},
        "max_hp": 175.0, "eng_pitch": (0.78, 1.60), "eng_vol": 0.40,
    },
    "proc_supercar.proc": {
        "name": "Mercedes E63 AMG", "tier": 3, "max_fwd": 73.0, "mass": 1820.0,
        "gear_top": (16.5, 26.2, 36.8, 47.0, 58.0, 73.0),
        "gear_acc": (18.85, 16.45, 14.45, 12.70, 11.08, 9.62),
        "grip": 11.2, "grip_hand": 0.85, "a_lat": 13.6, "steer_max": 0.72,
        "brake": 26.5, "shift_t": 0.25, "fwb": 54.0, "drag_m": 1.02,
        "torque_curve": (0.462, 0.531, 0.647, 0.832, 1.0, 0.962, 0.88, 0.788, 0.695),
        "top": {"max_fwd": 90.0, "gear_top": (20.4, 32.4, 45.4, 58.3, 71.5, 90.0),
                "gear_acc": (18.9, 16.5, 14.5, 12.7, 11.1, 9.65),
                "torque_curve": (0.463, 0.532, 0.647, 0.832, 1.0, 0.961, 0.879, 0.787, 0.695),
                "grip": 11.8, "a_lat": 14.2, "brake": 28.2},
        "max_hp": 150.0, "eng_pitch": (0.82, 1.85), "eng_vol": 0.45,
    },
    "challenger.bam": {
        "name": "Challenger V8", "tier": 1, "max_fwd": 54.0, "mass": 1880.0,
        "gear_top": (10.4, 19.9, 28.0, 36.0, 45.8, 54.0),
        "gear_acc": (17.65, 15.05, 12.71, 10.79, 9.26, 7.91),
        "grip": 7.37, "grip_hand": 0.72, "a_lat": 10.22, "steer_max": 0.598,
        "brake": 27.0, "shift_t": 0.25, "fwb": 51.0, "drag_m": 1.5,
        "torque_curve": (0.229, 0.459, 0.826, 1.0, 0.963, 0.836, 0.72, 0.638, 0.569),
        "top": {"max_fwd": 62.1, "gear_top": (12.0, 22.9, 31.7, 41.4, 51.1, 62.1),
                "gear_acc": (17.66, 15.06, 12.71, 10.79, 9.27, 7.91),
                "torque_curve": (0.229, 0.459, 0.826, 1.0, 0.963, 0.836, 0.719, 0.637, 0.568),
                "grip": 8.95, "a_lat": 12.41, "brake": 28.0},
        "max_hp": 170.0, "eng_pitch": (0.55, 1.32), "eng_vol": 0.48,
    },
    "rx7.bam": {
        "name": "Mazda RX-7 Drift", "tier": 2, "max_fwd": 58.0, "mass": 1280.0,
        "gear_top": (13.7, 23.6, 34.2, 42.5, 58.0),
        "gear_acc": (15.11, 12.81, 11.01, 9.35, 7.81),
        "grip": 7.5, "grip_hand": 0.52, "a_lat": 10.4, "steer_max": 0.68,
        "brake": 19.0, "shift_t": 0.10, "fwb": 53.0, "drag_m": 0.967,
        "torque_curve": (0.384, 0.54, 0.746, 1.0, 1.0, 0.897, 0.821, 0.772, 0.719),
        "top": {"max_fwd": 72.5, "gear_top": (17.1, 29.5, 42.8, 53.1, 72.5),
                "gear_acc": (15.88, 13.46, 11.57, 9.82, 8.21),
                "torque_curve": (0.384, 0.537, 0.744, 1.0, 1.0, 0.872, 0.744, 0.665, 0.602),
                "grip": 8.42, "a_lat": 11.68, "brake": 26.2},
        "max_hp": 115.0, "eng_pitch": (0.95, 2.05), "eng_vol": 0.42,
    },
    "motorcycle.bam": {
        "name": "Sport Moto", "tier": 1, "max_fwd": 55.0, "mass": 240.0,
        "gear_top": (14.0, 25.0, 36.0, 46.0, 55.0),
        "gear_acc": (13.0, 10.5, 8.5, 6.8, 5.4),
        "grip": 8.8, "grip_hand": 0.90, "a_lat": 10.5, "steer_max": 0.65,
        "max_hp": 75.0, "eng_pitch": (1.15, 2.35), "eng_vol": 0.35,
    },
}

_ENG_FAM = {
    "proc_roadster.proc": "small",
    "proc_police.proc":   "v8",
    "proc_supercar.proc": "gtr",
    "challenger.bam":     "v8",
    "rx7.bam":            "rotary",
    "motorcycle.bam":     "rotary",
}
_ENG_REAL = {
    "small": "engine_small.mp3", "v8": "engine_v8.mp3",
    "rotary": "engine_rx7.mp3", "gtr": "engine_gtr.mp3",
}


class CarDynamics:
    WHEELBASE = 2.9
    MAX_FWD = 32.0
    MAX_REV = 10.0
    GEAR_TOP = (10.0, 17.0, 23.0, 28.0, 32.0)
    GEAR_ACC = (6.8, 5.5, 4.6, 3.8, 3.2)
    REV_ACC = 5.2
    BRAKE = 19.0
    PARK_BRAKE = 10.0
    HAND_DECEL = 2.6
    COAST0 = 0.45
    GRIP = 8.0
    GRIP_HAND = 0.9
    A_LAT = 9.0
    STEER_MAX = 0.62
    SHIFT_T = 0.16
    TORQUE_CURVE = None
    A_AX = 1.40
    B_AX = 1.50
    DRAG_M = 1.0

    def __init__(self, x, y, yaw, spec=None):
        self.x, self.y, self.yaw = x, y, yaw
        if spec:
            self.MAX_FWD = spec["max_fwd"]
            self.GEAR_TOP = spec["gear_top"]
            self.GEAR_ACC = spec["gear_acc"]
            self.GRIP = spec["grip"]
            self.GRIP_HAND = spec["grip_hand"]
            self.A_LAT = spec["a_lat"]
            self.STEER_MAX = spec["steer_max"]
            self.BRAKE = spec.get("brake", 19.0)
            self.SHIFT_T = spec.get("shift_t", 0.16)
            self.TORQUE_CURVE = spec.get("torque_curve")
            _fwb = spec.get("fwb", 52.0) / 100.0
            self.A_AX = 2.9 * (1.0 - _fwb)
            self.B_AX = 2.9 * _fwb
            self.DRAG_M = spec.get("drag_m", 1.0)
        self.aero_k = (0.34 * self.GEAR_ACC[-1]) / max(self.MAX_FWD ** 2, 1.0) * self.DRAG_M * 0.72
        self.vx = self.vy = self.yawrate = self.steer = self.throttle = 0.0
        self.gear = 0
        self.shift_t = 0.0
        self.rpm = 0.22
        self.vf = self.vl = self.ax = self.al = 0.0
        self._rev_phase = 0.0
        self.burnout = False
        self._launch_t = 0.0
        self.wheel_spin_v = 0.0
        self._wob = self._wob_v = self._blip = self.slip_long = self.susp_z = self.susp_v = 0.0

    def steer_angle(self):
        vf = abs(self.vf)
        decay = vf * min(1.0, vf / 110.0) * 2.35
        div = decay / 10.0 + 1.0
        if self.steer * self.vl < 0.0:
            slide = abs(self.vl) / (abs(self.vf) + abs(self.vl) + 1.0)
            div /= (7.5 * slide + 1.0)
        ang = self.steer * self.STEER_MAX / div
        return ang * 1.35 if self.vf < 0.0 else ang

    def fwd(self):
        r = math.radians(self.yaw)
        return -math.sin(r), math.cos(r)

    def _project(self):
        fx, fy = self.fwd()
        self.vf = self.vx * fx + self.vy * fy
        self.vl = self.vx * (-fy) + self.vy * fx

    def stop(self):
        self.vx = self.vy = self.vf = self.vl = self.yawrate = 0.0

    def step(self, thr, steer_in, hand, dt, park=False, nitro=False, speed_mult=1.0, limp=False, grip_mult=1.0, drag_extra=0.0):
        if dt <= 0.0:
            return
        self._project()
        vf0, vf, vl = self.vf, self.vf, self.vl
        self.throttle += (max(thr, 0.0) - self.throttle) * min(1.0, 9.0 * dt)

        if vf < -0.5 or (thr < 0 and vf < 0.5):
            self.gear = 0
        else:
            if self.shift_t > 0.0:
                self.shift_t -= dt
            if self.gear < len(self.GEAR_TOP) - 1 and vf > 0.95 * self.GEAR_TOP[self.gear] * speed_mult and thr > 0:
                self.gear += 1
                self.shift_t = self.SHIFT_T
                self._wob_v += 2.4
            elif self.gear > 0 and vf < 0.50 * self.GEAR_TOP[self.gear - 1] * speed_mult:
                self.gear -= 1
                self.shift_t = self.SHIFT_T * 1.8
                self._blip = 0.35
                self._wob_v += 1.6

        top_g = self.GEAR_TOP[self.gear] * speed_mult
        rpm_n = max(0.0, min(vf / max(top_g, 1.0), 1.0)) if vf > 0 else 0.0
        max_v = 5.5 if limp else (self.MAX_FWD * speed_mult * (1.20 if nitro else 1.0))

        burnout = bool(hand and thr > 0 and abs(vf) < 3.0 and not limp and not park)
        if not burnout and self.burnout and thr > 0 and self.rpm > 0.65:
            self._launch_t = 0.48
        if self._launch_t > 0.0:
            self._launch_t = max(0.0, self._launch_t - dt)
        self.burnout = burnout
        self.wheel_spin_v = 24.0 if burnout else ((vf + (9.0 - abs(vf)) * self.throttle * 0.85) if (thr > 0 and abs(vf) < 9.0) else vf)
        self.slip_long = self.wheel_spin_v - vf

        a, braking, a_brake = 0.0, False, 0.0
        if park:
            braking, a_brake = True, self.PARK_BRAKE
        elif thr > 0:
            if vf < -0.5:
                braking, a_brake = True, self.BRAKE
            else:
                cut = 0.30 if self.shift_t > 0.0 else 1.0
                if self.TORQUE_CURVE:
                    _cx = min(1.0, rpm_n) * 8.0
                    _ci = int(_cx)
                    torque = self.TORQUE_CURVE[8] if _ci >= 8 else self.TORQUE_CURVE[_ci] * (1.0 - (_cx - _ci)) + self.TORQUE_CURVE[_ci + 1] * (_cx - _ci)
                else:
                    torque = 0.72 + 0.38 * math.sin(math.pi * min(1.0, rpm_n * 0.92))
                over = max(0.0, (vf / max(max_v, 1.0)) - 0.93) / 0.11
                top_taper = max(0.0, 1.0 - over * over)
                acc_mul = 0.35 if limp else (1.55 if nitro else (1.35 if self._launch_t > 0.0 else 1.0))
                a = self.GEAR_ACC[self.gear] * torque * cut * self.throttle * acc_mul * top_taper
        elif thr < 0:
            if vf > 0.5:
                braking, a_brake = True, self.BRAKE
            else:
                a = -self.REV_ACC * max(0.0, 1.0 - (abs(vf) / self.MAX_REV) ** 2)

        drag = self.COAST0 + drag_extra + self.aero_k * vf * abs(vf)
        if thr == 0 and vf > 0.5 and not park:
            drag += 2.4 * math.sqrt(self.GEAR_TOP[0] / max(top_g, 5.0))
        if braking:
            drag += a_brake
        if hand:
            drag += self.HAND_DECEL
        if vf > 0:
            vf = max(0.0, vf + (a - drag) * dt)
        elif vf < 0:
            vf = min(0.0, vf + (a + drag) * dt)
        else:
            vf += a * dt
        if thr == 0 and not park and abs(vf) < 0.05:
            vf = 0.0
        if burnout:
            vf = min(vf, 0.8)

        sp_scale = max(0.42, 1.0 - max(0.0, abs(vf) - 12.0) / 55.0)
        rate = (4.2 if (steer_in * self.steer < 0) else (2.75 if abs(steer_in) > abs(self.steer) else 5.2)) * sp_scale
        self.steer += max(-rate * dt, min(rate * dt, steer_in - self.steer))
        delta = self.steer_angle()

        # مزج سلس بين نموذج السرعة البطيئة ونموذج الانزلاق الجانبي العالي (بدون نتعة عند 11 كم/س)
        blend = min(1.0, max(0.0, (abs(vf) - 1.5) / 2.5)) if not park else 0.0
        yr_low = vf * math.tan(delta) / self.WHEELBASE
        if blend <= 0.01:
            self.yawrate += (yr_low - self.yawrate) * min(1.0, 10.0 * dt)
            self.yaw += math.degrees(self.yawrate * dt)
            vl_after = vl * math.exp(-16.0 * dt)
        else:
            a_ax, b_ax = self.A_AX, self.B_AX
            C_f, C_r = self.GRIP * grip_mult * 7.2, self.GRIP * grip_mult * 7.8
            max_grip = self.A_LAT * grip_mult * 2.6 * (1.0 + 0.30 * min(1.0, (abs(vf) / 60.0) ** 2))
            rear_grip = max_grip * (0.34 if hand else 1.0)
            sgn_v = 1.0 if vf >= 0.0 else -1.0
            v_eff = max(abs(vf), 1.6)
            alpha_f = math.atan2(vl + a_ax * self.yawrate, v_eff) - delta * sgn_v
            alpha_r = math.atan2(vl - b_ax * self.yawrate, v_eff)
            lat_f = -max(-max_grip, min(max_grip, alpha_f * C_f))
            lat_r = -max(-rear_grip, min(rear_grip, alpha_r * C_r))
            a_lat_tot = lat_f * math.cos(delta) + lat_r
            yr_high = self.yawrate + ((a_ax * lat_f * math.cos(delta) - b_ax * lat_r) / 2.10) * dt
            slide_r = abs(vl) / (abs(vf) + abs(vl) + 1.0)
            die = (1.1 + 2.2 * slide_r) * (0.7 + 0.3 * grip_mult) + (5.2 * grip_mult if (abs(steer_in) < 0.1 and not hand) else 0.0)
            yr_high *= math.exp(-die * dt)
            _max_yr = max(1.05, 2.25 - max(0.0, abs(vf) - 14.0) * 0.022) + (0.45 if hand else 0.0)
            yr_high = max(-_max_yr, min(_max_yr, yr_high))
            self.yawrate = yr_low * (1.0 - blend) + yr_high * blend
            self.yaw += math.degrees(self.yawrate * dt)
            d_rad = math.radians(self.yawrate * dt)
            vf_rot = vf * math.cos(d_rad) + vl * math.sin(d_rad)
            vl_rot = -vf * math.sin(d_rad) + vl * math.cos(d_rad)
            vf = vf_rot
            vl_high = vl_rot + a_lat_tot * dt
            if not hand:
                vl_high *= math.exp(-4.6 * dt)
            elif abs(vl_high) > 1.5:
                vf = max(0.0, vf - 0.4 * dt)
            vl_low = vl * math.exp(-16.0 * dt)
            vl_after = vl_low * (1.0 - blend) + vl_high * blend

        fx, fy = self.fwd()
        lx, ly = -fy, fx
        self.vx, self.vy = fx * vf + lx * vl_after, fy * vf + ly * vl_after
        self.vf, self.vl = vf, vl_after
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.ax += ((vf - vf0) / dt - self.ax) * min(1.0, 10.0 * dt)
        self.al += (vf * self.yawrate - self.al) * min(1.0, 10.0 * dt)

        if abs(vf) < 1.0:
            rpm_t = 0.22 + 0.55 * self.throttle
        else:
            prev_g = self.GEAR_TOP[self.gear - 1] * speed_mult if self.gear > 0 else 0.0
            span = max(top_g - prev_g * 0.55, 4.0)
            frac = max(0.0, min((abs(vf) - prev_g * 0.55) / span, 1.0)) if vf > 0 else min(abs(vf) / self.MAX_REV, 1.0)
            frac = frac * 0.5 + 0.5 - (1.0 - frac) * (1.0 - frac) * 0.5
            rpm_t = 0.34 + 0.64 * frac + (0.04 * self.throttle)
            if self.gear == len(self.GEAR_TOP) - 1 and vf >= max_v * 0.96 and thr > 0:
                self._rev_phase += dt * 28.0
                rpm_t = 0.965 + 0.03 * math.sin(self._rev_phase)
        if self._blip > 0.0 and self.shift_t > 0.0:
            rpm_t = max(rpm_t, 0.78)
        if burnout:
            self._rev_phase += dt * 30.0
            rpm_t = 0.88 + 0.10 * math.sin(self._rev_phase)
        self.rpm += (min(1.0, rpm_t) - self.rpm) * min(1.0, 10.0 * dt)
        if self._blip > 0.0:
            self._blip -= dt
        self._wob_v += (-140.0 * self._wob - 11.0 * self._wob_v) * dt
        self._wob += self._wob_v * dt
        self.rpm = max(0.0, min(1.05, self.rpm + self._wob * 0.05))


class GtaCamera:
    """كاميرا بأسلوب GTA IV: كتف جانبي ناعم عند المشي، وتتبع ديناميكي منخفض خلف السيارة مع الدرفت والسرعة."""
    def __init__(self, app, yaw):
        self.app = app
        self.yaw = yaw
        self.pitch = 6.5
        self.dist = self.target_dist = 3.2
        self.zoom_off = 0.0
        self._pivot = None
        self.locked = True
        self.pivot_h = 1.44
        self.idle = 0.0
        self._moved = False
        self.shake = 0.0
        self.look_back = False
        self._lb_yaw = self._base_fov = self._fov = None
        self._cam_pitch_lag = 0.0
        self._apply_cursor()

    def _apply_cursor(self):
        win = getattr(self.app, "win", None)
        if win is not None:
            props = WindowProperties()
            props.setCursorHidden(self.locked)
            win.requestProperties(props)

    def toggle_lock(self):
        self.locked = not self.locked
        self._apply_cursor()

    def lock(self):
        if not self.locked:
            self.locked = True
            self._apply_cursor()

    def zoom(self, delta):
        self.zoom_off = min(max(self.zoom_off + delta * 0.30, -0.50), 1.10)
        self.target_dist = self.dist

    def read_mouse(self):
        if not self.locked or self.look_back:
            return
        win = getattr(self.app, "win", None)
        if win is None:
            return
        try:
            md = win.getPointer(0)
            w, h = win.getXSize(), win.getYSize()
        except Exception:
            return
        if not md or w <= 0 or h <= 0:
            return
        cx, cy = w // 2, h // 2
        dx, dy = md.getX() - cx, md.getY() - cy
        if dx or dy:
            self._moved = True
            self.yaw -= dx * MOUSE_SENS
            self.pitch = min(max(self.pitch + dy * MOUSE_SENS, -75.0), 80.0)
            win.movePointer(0, cx, cy)

    def impact(self, strength):
        self.shake = min(max(self.shake, strength), 1.0)

    def _fov_update(self, dt, add):
        lens = getattr(self.app, "camLens", None)
        if lens is None:
            return
        try:
            if self._base_fov is None:
                self._base_fov = float(lens.getFov()[0])
                self._fov = self._base_fov
            self._fov += (self._base_fov + add - self._fov) * (1.0 - math.exp(-4.5 * max(dt, 0.0)))
            lens.setFov(self._fov)
        except Exception:
            self._base_fov = None

    def _blocked(self, x, y, z):
        bins = getattr(self.app, "_solid_bins", None)
        cand = bins.get(int(math.floor(x / 25.0)), ()) if bins is not None else (getattr(self.app, "solids", None) or ())
        for (x0, x1, y0, y1, z0, z1, _cx, _cy) in cand:
            if (x1 - x0) < 0.65 and (y1 - y0) < 0.65:
                continue  # تجاهل الأعمدة الرفيعة حتى لا تقفز الكاميرا فجأة
            if x0 - 0.25 < x < x1 + 0.25 and y0 - 0.25 < y < y1 + 0.25 and z0 - 0.2 < z < z1 + 0.2:
                return True
        return False

    def update(self, dt, px, py, pz, vehicle=False, speed=0.0, fwd=None):
        cam = getattr(self.app, "camera", None)
        if cam is None:
            return
        heli = vehicle and getattr(self, "heli_mode", False)

        if heli:
            base, lo, hi, pivot_h, ahead, k_dist, k_pivot, shoulder = 10.5, 7.5, 14.5, 2.0, 1.4, 5.0, 10.0, 0.0
            fov_add = 0.0
        elif vehicle:
            sp_frac = min(1.0, abs(speed) / 55.0)
            nitro = bool(getattr(self.app, "_nitro_on", False))
            base = 5.05 + 0.48 * sp_frac + (0.28 if nitro else 0.0)
            lo, hi, pivot_h, ahead, k_dist, k_pivot, shoulder = 4.4, 6.9, 1.30, 0.72, 6.5, 18.0, 0.0
            fov_add = 7.5 * sp_frac + (4.5 if nitro else 0.0)
        else:
            sprint_f = 1.0 if getattr(self.app, "keys", {}).get("run") and (abs(getattr(self.app, "_move_vx", 0.0)) + abs(getattr(self.app, "_move_vy", 0.0))) > 4.0 else 0.0
            base = 2.95 + 0.30 * sprint_f
            lo, hi, pivot_h, ahead, k_dist, k_pivot, shoulder = 2.45, 3.8, 1.40, 0.22, 7.5, 15.0, 0.34
            fov_add = 3.2 * sprint_f

        moved, self._moved = self._moved, False
        self.idle = 0.0 if moved else self.idle + max(dt, 0.0)
        self.pitch = min(max(self.pitch, -16.0), 42.0)

        lat_off = 0.0
        pitch_lag_tgt = 0.0
        if vehicle:
            if fwd is not None:
                car_yaw = math.degrees(math.atan2(-fwd[0], fwd[1]))
                chase_yaw = car_yaw
                drv = getattr(self.app, "driving", None)
                dyn = drv.get("dyn") if drv else None
                if dyn is not None:
                    lat_off = max(-0.34, min(0.34, dyn.al * 0.020))
                    pitch_lag_tgt = max(-2.2, min(2.4, -dyn.ax * 0.14))
                    if speed > 3.5 and math.hypot(dyn.vx, dyn.vy) > 3.5:
                        vel_yaw = math.degrees(math.atan2(-dyn.vx, dyn.vy))
                        slip_ang = (vel_yaw - car_yaw + 180.0) % 360.0 - 180.0
                        chase_yaw = car_yaw + 0.42 * slip_ang
                target_yaw = chase_yaw + (180.0 if self.look_back else 0.0)
                k_yaw = 14.0 if self.look_back else ((6.2 + 4.8 * min(1.0, abs(speed) / 38.0)) if self.idle > 0.28 else 0.0)
                if k_yaw:
                    dyaw = (target_yaw - self.yaw + 180.0) % 360.0 - 180.0
                    self.yaw += dyaw * (1.0 - math.exp(-k_yaw * max(dt, 0.0)))
                if self.idle > 0.30 or self.look_back:
                    self.pitch += (7.2 - self.pitch) * (1.0 - math.exp(-3.8 * max(dt, 0.0)))
            self._fov_update(dt, fov_add)
        else:
            self._fov_update(dt, fov_add)
            if self.look_back:
                if self._lb_yaw is None:
                    self._lb_yaw = self.yaw + 180.0
                dyaw = (self._lb_yaw - self.yaw + 180.0) % 360.0 - 180.0
                self.yaw += dyaw * (1.0 - math.exp(-10.0 * max(dt, 0.0)))
            else:
                self._lb_yaw = None

        self._cam_pitch_lag += (pitch_lag_tgt - self._cam_pitch_lag) * (1.0 - math.exp(-7.0 * max(dt, 0.0)))

        desired = min(max(base + self.zoom_off, lo), hi)
        self.target_dist = desired
        self.dist += (desired - self.dist) * (1.0 - math.exp(-k_dist * max(dt, 0.0)))
        rad = math.radians(self.yaw)
        fx, fy = -math.sin(rad), math.cos(rad)
        rx, ry = math.cos(rad), math.sin(rad)
        ax, ay = fwd if fwd is not None else (fx, fy)
        crx, cry = (-ay, ax)
        tx = px + ax * ahead + rx * shoulder - crx * lat_off
        ty = py + ay * ahead + ry * shoulder - cry * lat_off
        tz = pz + pivot_h
        if self._pivot is None or math.hypot(tx - self._pivot[0], ty - self._pivot[1]) > 8.0:
            self._pivot = (tx, ty, tz)
        b_xy = 1.0 - math.exp(-k_pivot * max(dt, 0.0))
        b_z = 1.0 - math.exp(-(10.0 if not vehicle else 14.0) * max(dt, 0.0))
        ox, oy, oz = self._pivot
        self._pivot = (ox + (tx - ox) * b_xy, oy + (ty - oy) * b_xy, oz + (tz - oz) * b_z)
        pvx, pvy, pvz = self._pivot
        prad = math.radians(min(max(self.pitch + self._cam_pitch_lag, -18.0), 45.0))
        cxp = cyp = czp = None
        for step in range(11):
            frac = 1.0 - step * 0.075
            d = self.dist * frac
            cxp = pvx - fx * d * math.cos(prad)
            cyp = pvy - fy * d * math.cos(prad)
            czp = pvz + d * math.sin(prad)
            if not self._blocked(cxp, cyp, czp):
                break
        floor_z = self.app.ground_z(cyp, cxp) + 0.35
        if cyp > 28.0:
            floor_z = max(floor_z, SEA_Z + 0.45)
        if czp < floor_z:
            czp = floor_z
        amp = self.shake
        if amp > 0.002:
            cxp += random.uniform(-1.0, 1.0) * amp * 0.11
            cyp += random.uniform(-1.0, 1.0) * amp * 0.11
            czp += random.uniform(-1.0, 1.0) * amp * 0.09
        self.shake = max(0.0, self.shake - 2.6 * max(dt, 0.0))
        cam.setPos(cxp, cyp, czp)
        cam.lookAt(pvx, pvy, pvz)


class Game(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)
        self.disableMouse()
        try:
            from panda3d.core import ModifierButtons as _MB
            for _bt in getattr(self, "buttonThrowers", ()) or ():
                _bt.node().setModifierButtons(_MB())
        except Exception:
            pass
        self.setBackgroundColor(0.39, 0.43, 0.47)
        self.accept("escape", self._clean_exit)
        self.accept("u", self._cycle_weather)

        sun = DirectionalLight("sun")
        sun.setColor((1.0, 0.95, 0.85, 1))
        sun_np = self.render.attachNewNode(sun)
        sun_np.setHpr(40, -42, 0)
        self.render.setLight(sun_np)
        self.sun_light, self.sun_np = sun, sun_np
        amb = AmbientLight("amb")
        amb.setColor((0.62, 0.62, 0.66, 1))
        self.render.setLight(self.render.attachNewNode(amb))
        self.amb_light = amb
        self.sky_fill = None
        if HEMI_FILL:
            fill = DirectionalLight("sky_fill")
            fill.setColor((0.18, 0.22, 0.30, 1))
            fill_np = self.render.attachNewNode(fill)
            fill_np.setHpr(0, -82, 0)
            self.render.setLight(fill_np)
            self.sky_fill = fill
        self.hour = 17.4
        self._sky_last_h = -99.0
        self.sky_tex = {}
        self.sky = self._make_sky()
        self.sky.setFogOff()
        self.fog = Fog("sa_fog")
        if hasattr(Fog, "MExponentialSquared"):
            self.fog.setMode(Fog.MExponentialSquared)
            self.fog.setExpDensity(0.0022)
        else:
            self.fog.setLinearRange(FOG_NEAR, FOG_FAR)
        self.fog.setColor(0.64, 0.70, 0.76)
        self.render.setFog(self.fog)
        self.sky_key = None
        self._apply_sky(force=True)

        if self.camLens:
            self.camLens.setNearFar(0.4, CAMERA_FAR)
            self.camLens.setFov(CAMERA_FOV)

        self.statics = self.render.attachNewNode("statics")
        self._night_lights = self.render.attachNewNode("night_lights")
        self._night_lights.setLightOff()
        self._weather_states = (
            ("CLEAR",  0.0, 0.0),
            ("CLOUDY", 0.15, 0.20),
            ("FOG",    0.0, 1.0),
            ("RAIN",   0.65, 0.45),
            ("STORM",  1.0, 0.65),
        )
        self._weather_idx = 0
        self._weather_timer = 90.0
        self._fog_lvl = 0.0
        self.favela_vis = None
        self._fav_solids = []
        self._ext_solids = []
        self._solid_bins = {}

        self.build_cross_section()
        if FEATURES["breakwater"]:
            self.build_breakwater()
        if FEATURES["beach_props"]:
            self.build_beach_props()
        if FEATURES["promenade_props"]:
            self.build_promenade_props()
        if FEATURES["background_buildings"]:
            self.build_background_buildings()
        if FEATURES["road_detail"]:
            self.road_markings_and_curbs()
        if FEATURES["plaza"]:
            self.plaza_and_planters()
        if FEATURES["furniture"]:
            self.street_furniture()
        if FEATURES["inland_facades"]:
            self.inland_facades()
            self.build_police_station()
        if FEATURES["landmarks"]:
            self.build_i_love_sousse_sign()
            self.build_boujaafar_hotels()
        if FEATURES["stretch350"]:
            self.build_stretch_0_350()
        self._fill_facade_gaps()
        self.build_street_lamps()

        self.log_layout()
        for _ch in self.statics.getChildren():
            if _ch.getY() < -15.5 and not _ch.hasTag("noshift"):
                _ch.setY(_ch.getY() - 3.0)
        self.build_world_ends()
        self.build_port()
        self.build_bridge()
        self.build_island2()
        self.build_liberty_statue()
        self.build_favela()
        self._remove_overlapping_buildings()
        self._clear_stair_zones()
        self.collect_solids()
        self.build_stairs()
        self._chunk_statics()
        self.build_seabed()
        self.sea = self.make_sea(4000.0, cx=-500.0)
        self.sea.reparentTo(self.always_visible)
        self.sea.setPos(0, SEA_Y, SEA_Z)
        self.sea.setTransparency(True)
        sea_tex_path = find_file("sea_waves.png")
        if sea_tex_path:
            try:
                stex = self.loader.loadTexture(Filename.fromOsSpecific(sea_tex_path))
                stex.setWrapU(Texture.WMRepeat)
                stex.setWrapV(Texture.WMRepeat)
                stex.setMinfilter(Texture.FTLinear)
                stex.setMagfilter(Texture.FTLinear)
                self.sea.setTexture(stex)
                self.sea.setTexScale(TextureStage.getDefault(), 1.0 / 14.0, 1.0 / 14.0)
            except Exception:
                self.sea.setTexture(self._proc_tex("sea_fb", (0.72, 0.88, 0.95), 0.14))
                self.sea.setTexScale(TextureStage.getDefault(), 1.0 / 10.0, 1.0 / 10.0)
        else:
            self.sea.setTexture(self._proc_tex("sea_fb", (0.72, 0.88, 0.95), 0.14))
            self.sea.setTexScale(TextureStage.getDefault(), 1.0 / 10.0, 1.0 / 10.0)
        self._west_sea()
        self.time = 0.0

        self.x, self.y, self.heading = HX - 10.0, 0.0, 90.0
        self.anims = {}
        self.cur_anim = "idle"
        self.char, self.char_rig = self.build_human_character("hero_char", PLAYER_HEIGHT_M)
        self.char.reparentTo(self.render)
        self.char.setPos(self.x, self.y, 1.0)
        self.char.setH(self.heading + 180.0)
        self.outfit_idx = 0
        self.set_outfit(0)
        self._gait_phase = 0.0

        self.build_vehicles()
        self.build_traffic()
        self.build_physics()
        self.player_hp = 100.0
        self.accept("r", self.player_grab)
        self.accept("y", self.recruit_gang)
        self._init_npcs()
        self._init_drift_marks()
        self._init_ripples()

        self.keys = {"up": 0, "down": 0, "left": 0, "right": 0, "run": 0,
                     "jump": 0, "handbrake": 0, "descend": 0, "back": 0}
        self.driving = None
        self.car_speed = 0.0
        self.is_swimming = False
        self.water_state = "LAND"
        self.vz = self.swim_z = self.vx = self.vy = self._move_vx = self._move_vy = 0.0
        self.sitting = False
        self.jump_v = 0.0
        self.airborne = False
        self.kb_x = self.kb_y = 0.0
        self._mouse2 = False
        self._blocking = False
        self._punch_t = self._punch_cd = 0.0
        self._punch_alt = False
        self._kick_t = self._kick_cd = 0.0
        self._kick_alt = False
        self._combo_step = 0
        self._combo_window = 0.0
        self._queued_atk = None
        self._combat_t = 0.0
        self._atk_dur = 0.34
        self._atk_hit_ids = set()
        self._prev_strike_pos = None
        self._melee_freeze_t = 0.0
        self._block_start_t = 0.0
        self._was_dead = False
        self._dmg_flash_t = 0.0
        _cm_df = CardMaker("dmg_vignette")
        _cm_df.setFrame(-1.0, 1.0, -1.0, 1.0)
        self._dmg_vignette = self.render2d.attachNewNode(_cm_df.generate())
        self._dmg_vignette.setTransparency(TransparencyAttrib.MAlpha)
        self._dmg_vignette.setColor(0.75, 0.04, 0.04, 0.0)
        self._dmg_vignette.hide()
        self._wave_t = self._roll_t = self._roll_dx = self._roll_dy = 0.0
        self._flinch_t = self._dead_t = self._hitstop = self._land_t = 0.0
        self._space_prev = 0
        self._feet_z = 1.0
        self.hud = None
        self.cam_ctl = GtaCamera(self, self.heading)
        self.accept("tab", self.cam_ctl.toggle_lock)
        self.accept("f1", self.cam_ctl.toggle_lock)
        self.accept("f9", self._perf_report)
        self.accept("f8", self._cycle_layer)
        self.accept("f7", self._perf_layers)
        self.accept("mouse1", self._on_mouse1)
        self.accept("mouse2", self._set_mouse2, [True])
        self.accept("mouse2-up", self._set_mouse2, [False])
        self.accept("mouse3", self._set_block, [True])
        self.accept("mouse3-up", self._set_block, [False])
        self.accept("wheel_up", self.cam_ctl.zoom, [-1.0])
        self.accept("wheel_down", self.cam_ctl.zoom, [1.0])

        self.sfx = {}
        for _nm in ("sea_waves.mp3", "footsteps_walking.mp3", "footsteps_running.mp3",
                    "seagulls.mp3", "night_crickets.mp3", "punch_hit.mp3"):
            _p = find_file(_nm)
            if _p:
                try:
                    self.sfx[_nm] = self.loader.loadSfx(Filename.fromOsSpecific(_p))
                except Exception as e:
                    print("sfx failed:", _nm, e)
        self._sea_vol = 0.0
        self._step_mode = None
        self._eng_vol = 0.0
        self._eng_rate = 0.85
        _sea = self.sfx.get("sea_waves.mp3")
        if _sea is not None:
            _sea.setLoop(True)
            _sea.setVolume(0.0)
            _sea.play()
        for _amb in ("seagulls.mp3", "night_crickets.mp3"):
            _s = self.sfx.get(_amb)
            if _s is not None:
                _s.setLoop(True)
                _s.setVolume(0.0)
                _s.play()
        self._siren_on = False
        self._player_siren = False
        self._horn_cd = 0.0

        for key, name in (("arrow_up", "up"), ("arrow_down", "down"),
                          ("arrow_left", "left"), ("arrow_right", "right"),
                          ("w", "up"), ("s", "down"), ("a", "left"), ("d", "right"),
                          ("shift", "run"), ("lcontrol", "jump"),
                          ("rcontrol", "jump"), ("control", "jump"), ("space", "handbrake"),
                          ("c", "descend"), ("b", "back")):
            self.accept(key, self.set_key, [name, 1])
            self.accept(key + "-up", self.set_key, [name, 0])
        self._hud_bg = self.aspect2d.attachNewNode("hud_bg")
        self._load_hud_font()
        self._load_hud_icons()
        self._make_rounded_panel(self._hud_bg, -0.145, 0.145, 0.875, 0.970, r=0.022, col=(0.0, 0.0, 0.0, 0.35))
        self._make_rounded_panel(self._hud_bg,  0.415, 0.965, 0.708, 0.962, r=0.024, col=(0.0, 0.0, 0.0, 0.35))
        self._player_hp_bar = self._make_hud_bar(self._hud_bg, "player_hp", 0.52, 0.858, 0.36, 0.018, (0.22, 0.88, 0.34, 1.0))
        self._hud_hp_last = -1.0
        self._wanted_stars = []
        self._wanted_last = -1
        if self._load_hud_icons() is not None:
            self._make_hud_icon(self._hud_bg, *self.HUD_ICON_CELLS["money"], 0.452, 0.916, 0.046)
            self._make_rounded_panel(self._hud_bg, 0.52, 0.88, 0.646, 0.698, r=0.018, col=(0.0, 0.0, 0.0, 0.35))
            sc_c, sc_r = self.HUD_ICON_CELLS["star"]
            self._wanted_stars = [
                self._make_hud_icon(self._hud_bg, sc_c, sc_r, 0.584 + i * 0.058, 0.672, 0.042, (0.35, 0.35, 0.38, 0.32))
                for i in range(5)
            ]

        _fkw = self._hud_font_kw()
        try:
            from direct.gui.OnscreenText import OnscreenText
            self.hud = OnscreenText(text="", pos=(-1.28, 0.90), scale=0.055, align=TextNode.ALeft, fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.7), **_fkw)
        except Exception:
            self.hud = None
        self.outfit_text = None
        try:
            from direct.gui.OnscreenText import OnscreenText as _OST2
            self.outfit_text = _OST2(text="Leo Outfit", pos=(-1.28, 0.82), scale=0.048, align=TextNode.ALeft, fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.7), **_fkw)
        except Exception:
            self.outfit_text = None

        self.money = 50
        self._money_file = os.path.join(_base_dir(), "money_save.json")
        try:
            with open(self._money_file, "r", encoding="utf-8") as _mf:
                self.money = max(0, int(json.load(_mf).get("money", 50)))
        except Exception:
            pass
        self.owned_cars = ["proc_roadster.proc"]
        self.car_upgrades = {}
        self.best_times = {}
        try:
            with open(self._money_file, "r", encoding="utf-8") as _mf2:
                _d2 = json.load(_mf2)
                self.owned_cars = _d2.get("owned", ["proc_roadster.proc"])
                self.car_upgrades = _d2.get("upgrades", {})
                self.best_times = _d2.get("best_times", {})
                _lp = _d2.get("last_pos")
                if isinstance(_lp, (list, tuple)) and len(_lp) >= 2:
                    self.x = min(max(float(_lp[0]), WORLD_MIN_X + 5.0), WORLD_MAX_X - 5.0)
                    self.y = min(max(float(_lp[1]), -160.0), 26.0)
                    self._feet_z = self.ground_z(self.y, self.x)
                    if self.char:
                        self.char.setPos(self.x, self.y, self._feet_z)
                _cs = _d2.get("car_states", {})
                for _v in getattr(self, "vehicles", []):
                    _st = _cs.get(_v["fname"])
                    if _st and _v.get("dyn") is not None:
                        _vx = min(max(float(_st.get("x", _v["x"])), WORLD_MIN_X + 4.0), WORLD_MAX_X - 4.0)
                        _vy = min(max(float(_st.get("y", _v["y"])), -27.0), 27.0)
                        _vh = float(_st.get("h", _v["h"]))
                        _v["x"], _v["y"], _v["h"] = _vx, _vy, _vh
                        _v["dyn"].x, _v["dyn"].y = _vx, _vy
                        _v["dyn"].yaw = _vh - _v["theta"]
                        _v["hp"] = min(_v["max_hp"], max(15.0, float(_st.get("hp", _v["max_hp"]))))
                        _v["root"].setPos(_vx, _vy, self.ground_z(_vy, _vx))
                        _v["root"].setH(_v["dyn"].yaw)
        except Exception:
            pass
        self.money_text = self.money_flash = self.job_text = self.prompt_text = None
        try:
            from direct.gui.OnscreenText import OnscreenText as _OST3
            self.money_text = _OST3(text="", pos=(0.70, 0.90), scale=0.062, fg=(0.45, 1.0, 0.45, 1), shadow=(0, 0, 0, 0.7), **_fkw)
            self.money_flash = _OST3(text="", pos=(0.70, 0.815), scale=0.05, fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.7), **_fkw)
            self.job_text = _OST3(text="", pos=(-0.55, 0.90), scale=0.055, fg=(1.0, 0.85, 0.25, 1), shadow=(0, 0, 0, 0.7), **_fkw)
            self.prompt_text = _OST3(text="", pos=(0.0, -0.86), scale=0.058, fg=(1.0, 0.95, 0.55, 1), shadow=(0, 0, 0, 0.8), **_fkw)
        except Exception:
            pass
        self._prompt_cur = None
        self._flash_t = self._beg_t = self._beg_cd = 0.0
        self.job = self._job_marker = None
        self._money_hud()

        self.accept("b", self._on_b)
        self.accept("m", self.toggle_job)
        self.accept("g", self.buy_coffee)
        self.accept("f", self.player_punch)
        self.accept("q", self.player_kick)
        self.accept("h", self.player_wave)
        self.accept("v", self.player_roll)
        self.accept("o", self.cycle_outfit)
        self.accept("x", self.toggle_sit)
        self.accept("t", self._skip_hour)
        self.accept("e", self._on_e)
        self.accept("enter", self._on_e)
        for _k, _ax, _dl in (("j", 0, -0.05), ("l", 0, 0.05), ("i", 1, 0.05),
                             ("k", 1, -0.05), ("page_up", 2, 0.05), ("page_down", 2, -0.05)):
            self.accept(_k, self._nudge_seat, [_ax, _dl])
            self.accept(_k + "-repeat", self._nudge_seat, [_ax, _dl])
        self.accept("p", self._print_seat)

        self.car_text = None
        try:
            from direct.gui.OnscreenText import OnscreenText as _OST4
            self.car_text = _OST4(text="", pos=(-1.28, 0.74), scale=0.050, align=TextNode.ALeft, fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.7), **_fkw)
        except Exception:
            self.car_text = None

        gz0 = self.ground_z(self.y, self.x)
        if self.camera is not None:
            self.cam_ctl.update(0.016, self.x, self.y, gz0)
        self._nitro_on = False
        self.physics_hz = self._load_physics_hz()
        self._phys_acc = 0.0
        self._menu_mode = None
        for _k in ("1", "2", "3", "4", "5"):
            self.accept(_k, self._on_menu_key, [int(_k)])
        for _v in self.vehicles:
            self._apply_car_upgrades(_v)
        self._ensure_nfs_sfx()
        self._init_nfs_hud()
        self._init_minimap()
        self._update_hud_status()
        self._init_speed_fx()
        self._init_car_vfx()
        self._init_weather()
        self._init_sky_life()
        self.taskMgr.add(self.update, "update")
        self.taskMgr.doMethodLater(2.0, self._perf_log, "perf_log")

    def _clean_exit(self):
        if getattr(self, "char", None) is not None:
            try:
                self.char.removeNode()
            except Exception:
                pass
        self.userExit()

    # ---------- مصنع الشخصية الموحّد (مفاصل متصلة + فصل الرقبة والوجه + تفعيل الأنف للقتال) ----------
    def _build_hand_with_fingers(self, side_sign, uv_fn=None):
        hand_np = NodePath("hand_" + ("L" if side_sign > 0 else "R"))
        skin_nodes = []
        fingers = []

        wrist = make_ellipsoid(0.027, 0.020, 0.024, (1, 1, 1, 1), segs=12, rings=8)
        wrist.reparentTo(hand_np)
        skin_nodes.append(wrist)

        palm = make_contoured_capsule(
            [(0.00, 0.027, 0.016), (0.32, 0.036, 0.016), (0.75, 0.041, 0.015), (1.00, 0.038, 0.013)],
            length=0.078, color=(1, 1, 1, 1), segs=16, cap_top=True, cap_bot=True, z_start=-0.008, uv_fn=uv_fn
        )
        palm.reparentTo(hand_np)
        skin_nodes.append(palm)

        finger_specs = [
            ("index",   0.0285 * side_sign, -0.088, -4.0 * side_sign, 0.038, 0.032, 0.0086, 0.0074, 0.0058),
            ("middle",  0.0095 * side_sign, -0.091, -1.0 * side_sign, 0.042, 0.035, 0.0090, 0.0077, 0.0060),
            ("ring",   -0.0100 * side_sign, -0.089,  2.0 * side_sign, 0.039, 0.032, 0.0084, 0.0072, 0.0056),
            ("pinky",  -0.0280 * side_sign, -0.084,  6.0 * side_sign, 0.030, 0.025, 0.0072, 0.0062, 0.0048),
        ]
        for fname, fx, fz, splay, lp, ld, rb, rm, rt in finger_specs:
            prox_piv = hand_np.attachNewNode(fname + "_prox")
            prox_piv.setPos(fx, 0.0, fz)
            prox_piv.setR(splay)
            p_seg = make_contoured_capsule(
                [(0.0, rb, rb), (0.5, (rb + rm) * 0.5, (rb + rm) * 0.5), (1.0, rm, rm)],
                length=lp, color=(1, 1, 1, 1), segs=10, cap_top=True, cap_bot=True, uv_fn=uv_fn
            )
            p_seg.reparentTo(prox_piv)
            skin_nodes.append(p_seg)

            dist_piv = prox_piv.attachNewNode(fname + "_dist")
            dist_piv.setPos(0.0, 0.0, -lp)
            d_seg = make_contoured_capsule(
                [(0.0, rm, rm), (0.6, (rm + rt) * 0.5, (rm + rt) * 0.5), (1.0, rt, rt)],
                length=ld, color=(1, 1, 1, 1), segs=10, cap_top=True, cap_bot=True, uv_fn=uv_fn
            )
            d_seg.reparentTo(dist_piv)
            skin_nodes.append(d_seg)
            fingers.append((prox_piv, dist_piv, splay, False))

        thumb_piv = hand_np.attachNewNode("thumb_prox")
        thumb_piv.setPos(0.036 * side_sign, -0.010, -0.034)
        thumb_piv.setHpr(28.0 * side_sign, -14.0, -36.0 * side_sign)
        t_p = make_contoured_capsule([(0.0, 0.0110, 0.0105), (1.0, 0.0092, 0.0090)],
                                     length=0.032, color=(1, 1, 1, 1), segs=10, cap_top=True, cap_bot=True, uv_fn=uv_fn)
        t_p.reparentTo(thumb_piv)
        skin_nodes.append(t_p)

        thumb_dist = thumb_piv.attachNewNode("thumb_dist")
        thumb_dist.setPos(0.0, 0.0, -0.032)
        t_d = make_contoured_capsule([(0.0, 0.0092, 0.0090), (1.0, 0.0072, 0.0068)],
                                     length=0.025, color=(1, 1, 1, 1), segs=10, cap_top=True, cap_bot=True, uv_fn=uv_fn)
        t_d.reparentTo(thumb_dist)
        skin_nodes.append(t_d)
        fingers.append((thumb_piv, thumb_dist, -36.0 * side_sign, True))
        return hand_np, fingers, skin_nodes

    def _ensure_default_char_parts(self):
        packs = {
            "leo":           ((0.88, 0.70, 0.56), (0.14, 0.10, 0.08), (0.13, 0.28, 0.50), (0.86, 0.68, 0.54), (0.14, 0.19, 0.28), (0.18, 0.18, 0.20)),
            "leo_gang":      ((0.84, 0.65, 0.52), (0.12, 0.10, 0.08), (0.12, 0.34, 0.64), (0.84, 0.65, 0.52), (0.14, 0.16, 0.22), (0.86, 0.86, 0.88)),
            "favela_gang":   ((0.80, 0.60, 0.46), (0.10, 0.09, 0.08), (0.64, 0.15, 0.13), (0.80, 0.60, 0.46), (0.20, 0.20, 0.22), (0.16, 0.16, 0.18)),
            "port_gang":     ((0.82, 0.64, 0.50), (0.18, 0.14, 0.10), (0.76, 0.40, 0.10), (0.82, 0.64, 0.50), (0.16, 0.20, 0.26), (0.24, 0.18, 0.13)),
            "corniche_gang": ((0.88, 0.72, 0.58), (0.24, 0.18, 0.12), (0.82, 0.68, 0.16), (0.88, 0.72, 0.58), (0.82, 0.82, 0.84), (0.20, 0.22, 0.26)),
            "ny_mafia":      ((0.86, 0.69, 0.56), (0.12, 0.10, 0.09), (0.13, 0.13, 0.16), (0.86, 0.69, 0.56), (0.12, 0.12, 0.15), (0.09, 0.09, 0.10)),
            "civ_f":         ((0.90, 0.74, 0.60), (0.36, 0.22, 0.12), (0.58, 0.20, 0.40), (0.90, 0.74, 0.60), (0.18, 0.24, 0.36), (0.22, 0.18, 0.20)),
        }
        VER = "v3"
        for folder, (c_hd, c_hr, c_tr, c_ar, c_lg, c_sh) in packs.items():
            cdir = os.path.join(_base_dir(), "character", folder)
            try:
                os.makedirs(cdir, exist_ok=True)
            except Exception:
                continue
            ver_file = os.path.join(cdir, ".proc_ver")
            cur_ver = ""
            if os.path.exists(ver_file):
                try:
                    with open(ver_file, "r") as vf:
                        cur_ver = vf.read().strip()
                except Exception:
                    pass
            regen = (cur_ver != VER)
            specs = (("head.png", c_hd), ("hair.png", c_hr), ("torso.png", c_tr),
                     ("arms.png", c_ar), ("legs.png", c_lg), ("shoes.png", c_sh))
            for fname, rgb in specs:
                fp = os.path.join(cdir, fname)
                if os.path.exists(fp) and not (regen and cur_ver in ("", "v2")):
                    continue
                N = 256
                img = PNMImage(N, N)
                for yy in range(N):
                    v = yy / float(N - 1)
                    sh = 1.0 - 0.12 * v
                    for xx in range(N):
                        u = xx / float(N - 1)
                        weave = ((xx * 3 + yy * 5) % 9 == 0) * -0.022
                        r, g, b = rgb[0] * sh + weave, rgb[1] * sh + weave, rgb[2] * sh + weave
                        if fname == "head.png":
                            df = abs(u - 0.5)
                            if df < 0.26:
                                for ex in (0.425, 0.575):
                                    ed = math.hypot((u - ex) * 3.0, (v - 0.35) * 4.8)
                                    if ed < 0.22:
                                        k = 1.0 - 0.18 * (1.0 - ed / 0.22)
                                        r, g, b = r * k, g * k * 0.94, b * k * 0.92
                                    # بياض وبؤبؤ داخل محجر العين
                                    ew = math.hypot((u - ex) * 2.2, (v - 0.35) * 4.5)
                                    if ew < 0.055:
                                        r, g, b = 0.88, 0.87, 0.88
                                    if math.hypot((u - ex) * 3.2, (v - 0.35) * 4.5) < 0.032:
                                        r, g, b = 0.16, 0.14, 0.12
                                if abs(u - 0.5) < 0.04 and 0.36 < v < 0.52:
                                    r = min(1.0, r * 1.04)
                                if 0.52 < v < 0.72 and df < 0.16:
                                    r, g, b = r * 0.88, g * 0.85, b * 0.84
                                if abs(v - 0.56) < 0.015 and abs(u - 0.5) < 0.045:
                                    r, g, b = r * 0.78, g * 0.62, b * 0.60
                            if v < 0.22:
                                hf = (0.22 - v) / 0.22
                                r = r * (1.0 - hf * 0.75) + c_hr[0] * (hf * 0.75)
                                g = g * (1.0 - hf * 0.75) + c_hr[1] * (hf * 0.75)
                                b = b * (1.0 - hf * 0.75) + c_hr[2] * (hf * 0.75)
                        elif fname == "hair.png":
                            strand = math.sin(u * 140.0 + math.sin(v * 20.0)) * 0.04
                            r, g, b = r + strand, g + strand, b + strand
                        elif fname == "torso.png":
                            # طيات قماش طبيعية عند الوسط والإبط + ياقة خفيفة بدون شريط سحاب مصمت
                            fold = 0.04 * math.sin(v * 18.0 + abs(u - 0.5) * 14.0)
                            r, g, b = r + fold, g + fold, b + fold
                            if v < 0.08 and abs(u - 0.5) < 0.12:
                                r, g, b = r * 0.72, g * 0.72, b * 0.72
                            elif 0.36 <= v <= 0.54 and (0.30 <= u <= 0.42 or 0.58 <= u <= 0.70):
                                r, g, b = r * 0.90, g * 0.90, b * 0.90
                        elif fname == "legs.png":
                            # قماش جينز/بنطلون واقعي بتظليل الركبة والجيوب بدون خط في الوسط
                            denim = ((xx + yy * 2) % 6 == 0) * -0.025
                            knee = 0.05 * math.exp(-((v - 0.52) * 5.0) ** 2) * (1.0 - min(1.0, abs(u - 0.5) * 3.0))
                            r, g, b = r + denim + knee, g + denim + knee, b + denim + knee
                        elif fname == "shoes.png" and v >= 0.74:
                            r, g, b = 0.88, 0.88, 0.90
                        img.setXel(xx, yy, max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))
                img.write(Filename.fromOsSpecific(fp))
            try:
                with open(ver_file, "w") as vf:
                    vf.write(VER)
            except Exception:
                pass

    def _split_character_atlas(self, atlas_path, out_dir):
        """دعم مباشر لأطلس الشخصية الموحد (مثل الصورتين 28 و 29) أو ورقة الوجه (الصورة 30)."""
        src = PNMImage()
        if not src.read(Filename.fromOsSpecific(atlas_path)):
            return
        W, H = src.getXSize(), src.getYSize()
        def _crop_save(fname, u0, v0, u1, v1):
            x0, y0 = max(0, int(W * u0)), max(0, int(H * v0))
            cw, ch = max(8, int(W * (u1 - u0))), max(8, int(H * (v1 - v0)))
            sub = PNMImage(cw, ch)
            sub.copySubImage(src, 0, 0, x0, y0, cw, ch)
            sub.write(Filename.fromOsSpecific(os.path.join(out_dir, fname)))
        if os.path.basename(atlas_path).lower().startswith("face"):
            _crop_save("head.png", 0.0, 0.0, 1.0, 0.78)
        else:
            # تخطيط أطلس GTA القياسي (مثل صورة 28 و 29)
            _crop_save("torso.png", 0.00, 0.15, 1.00, 0.49)
            _crop_save("head.png",  0.00, 0.50, 0.49, 0.74)
            _crop_save("hair.png",  0.50, 0.50, 0.99, 0.74)
            _crop_save("legs.png",  0.00, 0.75, 0.49, 0.99)
            _crop_save("shoes.png", 0.50, 0.75, 0.75, 0.99)
            _crop_save("arms.png",  0.76, 0.75, 0.99, 0.99)

    def _resolve_char_tex(self, char_folder, key, custom_val=None):
        val = custom_val or f"{key}.png"
        candidates = []
        if char_folder:
            cdir = os.path.join(_base_dir(), "character", char_folder)
            for auto_sheet in ("atlas.png", "face_sheet.png"):
                sp = os.path.join(cdir, auto_sheet)
                done_flag = os.path.join(cdir, "." + auto_sheet + ".ok")
                if os.path.exists(sp) and (not os.path.exists(done_flag) or os.path.getmtime(sp) > os.path.getmtime(done_flag)):
                    self._split_character_atlas(sp, cdir)
                    try:
                        open(done_flag, "w").close()
                    except Exception:
                        pass
            candidates.append(os.path.join(cdir, val))
        p_direct = find_file(val)
        if p_direct:
            candidates.append(p_direct)
        for path in candidates:
            if path and os.path.exists(path):
                cache = self.__dict__.setdefault("_char_tex_cache", {})
                if path not in cache:
                    tx = self.loader.loadTexture(Filename.fromOsSpecific(path))
                    tx.setWrapU(Texture.WMClamp); tx.setWrapV(Texture.WMClamp)
                    tx.setMinfilter(Texture.FTLinear); tx.setMagfilter(Texture.FTLinear)
                    cache[path] = tx
                return cache[path]
        return None

    def apply_character_parts(self, rig, tex_set="leo"):
        self._ensure_default_char_parts()
        if isinstance(tex_set, str):
            folder, overrides = tex_set, {}
        elif isinstance(tex_set, dict):
            folder, overrides = tex_set.get("_folder", "leo"), tex_set
        else:
            folder, overrides = "leo", {}

        parts_map = rig.get("tex_parts", rig)
        for part_key in ("head", "hair", "torso", "arms", "legs", "shoes"):
            nodes = parts_map.get(part_key, ())
            tx = self._resolve_char_tex(folder, part_key, overrides.get(part_key))
            for nd in nodes:
                if tx is not None:
                    nd.clearTexture()
                    nd.setTexture(tx, 1)
                    nd.setColorScale(1.0, 1.0, 1.0, 1.0)
                else:
                    nd.setTextureOff(1)

    def _make_sculpted_head(self, fem=False):
        segs = 26
        rings_pts = []
        # الترتيب من التاج (الأعلى v=1) إلى الرقبة (الأسفل v=0) لمطابقة تكستورات الوجه والأطلس بدقة 100%
        prof = [
            ( 0.229, 0.008, 0.010,  0.008, 0.000, 0.000, 0.000, 0.000),
            ( 0.222, 0.036, 0.046,  0.008, 0.000, 0.000, 0.000, 0.000),
            ( 0.210, 0.058, 0.072,  0.008, 0.000, 0.000, 0.000, 0.000),
            ( 0.194, 0.071, 0.086,  0.006, 0.000, 0.000, 0.000, 0.000),
            ( 0.178, 0.076, 0.092,  0.003, 0.000, 0.000, 0.000, 0.000),
            ( 0.164, 0.077, 0.094,  0.000, 0.003, 0.006, 0.000, 0.000),
            ( 0.152, 0.077, 0.095, -0.002, 0.009, 0.005,-0.004, 0.000),
            ( 0.141, 0.077, 0.095, -0.004, 0.012, 0.000,-0.009, 0.000),
            ( 0.130, 0.076, 0.094, -0.005, 0.016, 0.000,-0.006, 0.000),
            ( 0.118, 0.074, 0.091, -0.006, 0.018, 0.000, 0.000, 0.000),
            ( 0.104, 0.070, 0.087, -0.008, 0.007, 0.000, 0.000, 0.002),
            ( 0.086, 0.063, 0.080, -0.011, 0.002, 0.000, 0.000, 0.008),
            ( 0.066, 0.055, 0.074, -0.013, 0.000, 0.000, 0.000, 0.014),
            ( 0.048, 0.048, 0.064, -0.010, 0.000, 0.000, 0.000, 0.011),
            ( 0.032, 0.046, 0.050, -0.001, 0.000, 0.000, 0.000, 0.000),
            ( 0.005, 0.048, 0.050,  0.002, 0.000, 0.000, 0.000, 0.000),
            (-0.040, 0.053, 0.054,  0.002, 0.000, 0.000, 0.000, 0.000),
        ]
        if fem:
            prof = [(z, rx * 0.94, ry * 0.95, yo, na * 0.85, ba * 0.65, sa, ca * 0.85) for (z, rx, ry, yo, na, ba, sa, ca) in prof]
        a0 = math.pi * 0.5
        for z, rx, ry, yo, na, ba, sa, ca in prof:
            rpts = []
            for j in range(segs):
                ang = a0 + 2.0 * math.pi * j / segs
                cs, sn = math.cos(ang), math.sin(ang)
                front = max(0.0, -sn)
                n_w = max(0.0, 1.0 - (abs(cs) / 0.22) ** 2) if front > 0.7 else 0.0
                s_w = max(0.0, 1.0 - (abs(abs(cs) - 0.36) / 0.20) ** 2) if front > 0.6 else 0.0
                b_w = max(0.0, 1.0 - (abs(abs(cs) - 0.28) / 0.32) ** 2) if front > 0.65 else 0.0
                c_w = max(0.0, 1.0 - (abs(cs) / 0.35) ** 2) if front > 0.7 else 0.0
                dy_sculpt = -(na * n_w + ba * b_w + sa * s_w + ca * c_w)
                rpts.append((rx * cs, yo + ry * sn + dy_sculpt, z))
            rings_pts.append(rpts)

        def _col(ri, nr, p):
            u = ri / max(1, nr - 1)
            sh = 0.92 + 0.08 * math.sin(u * math.pi)
            return (sh, sh, sh, 1.0)

        z_top, z_bot = 0.229, -0.025

        def _head_uv(ri, nr, j, sg):
            v = max(0.0, min(1.0, (prof[ri][0] - z_bot) / (z_top - z_bot)))
            t = (j / float(sg)) - 0.5
            if abs(t) <= 0.25:
                u = 0.5 + (t / 0.25) * 0.34
            else:
                u = 0.5 + math.copysign(0.34 + ((abs(t) - 0.25) / 0.25) * 0.16, t)
            return (u, v)

        return _build_smooth_grid_mesh(rings_pts, segs, _col, uv_fn=_head_uv)

    def _make_hair_cap(self, fem=False):
        segs = 24
        rings_pts = []
        # الشعر يغلف الجمجمة بالكامل من الخارج (+6 ملم فوق الرأس) وينحدر من الخلف بوضوح
        levels = [
            (0.236, 0.014, 0.018, 0.008, 1.00),
            (0.225, 0.050, 0.060, 0.008, 1.00),
            (0.208, 0.072, 0.085, 0.007, 1.00),
            (0.188, 0.082, 0.097, 0.004, 0.85),
            (0.168, 0.083, 0.098, 0.002, 0.35),
            (0.135, 0.081, 0.094, 0.006, 0.00),
            (0.075 if fem else 0.092, 0.074, 0.084, 0.012, 0.00),
        ]
        a0 = math.pi * 0.5
        for z, rx, ry, yo, front_cover in levels:
            rpts = []
            for j in range(segs):
                ang = a0 + 2.0 * math.pi * j / segs
                cs, sn = math.cos(ang), math.sin(ang)
                front = max(0.0, -sn)
                # في الجبهة والوجه فقط يرتفع خط الشعر للأعلى ولا يغطي العينين
                z_lift = (0.184 - z) * front * (1.0 - front_cover) if (front > 0.22 and z < 0.184) else 0.0
                r_pull = 0.92 if (front > 0.35 and front_cover < 0.6) else 1.0
                rpts.append((rx * r_pull * cs, yo + ry * r_pull * sn, z + z_lift))
            rings_pts.append(rpts)
        def _hair_uv(ri, nr, j, sg):
            v = 1.0 - (ri / max(1, nr - 1))
            u = 0.12 + 0.76 * (1.0 - abs(2.0 * (j / float(sg)) - 1.0))
            return (u, v)

        return _build_smooth_grid_mesh(rings_pts, segs, lambda *a: (1.0, 1.0, 1.0, 1.0), uv_fn=_hair_uv)

    def build_human_character(self, name="human_char", height=PLAYER_HEIGHT_M, weight=1.0, gender="male", tex_set="leo"):
        root = NodePath(name)
        head_nodes, hair_nodes, torso_nodes, arm_nodes, leg_nodes, shoe_nodes = [], [], [], [], [], []

        fem = (str(gender).lower() == "female")
        w_body = max(0.72, min(1.50, float(weight)))
        w_limb = 0.78 + 0.22 * w_body
        sh_mul = 0.84 if fem else 1.0
        wst_mul = 0.80 if fem else 1.0
        hip_mul = 1.10 if fem else 1.0

        body_piv = root.attachNewNode("body_piv")
        body_piv.setPos(0.0, 0.0, 0.915)

        def _limb_uv(ri, nr, j, sg):
            v = 0.95 - 0.90 * (ri / max(1, nr - 1))
            u = 0.15 + 0.70 * (1.0 - abs(2.0 * (j / float(sg)) - 1.0))
            return (u, v)

        def _pants_uv(ri, nr, j, sg):
            v = 0.96 - 0.92 * (ri / max(1, nr - 1))
            u = 0.06 + 0.88 * (j / float(sg))
            return (u, v)

        pelvis = make_contoured_capsule(
            [(0.00, 0.142 * hip_mul * w_body, 0.096 * w_body), (0.45, 0.148 * hip_mul * w_body, 0.104 * w_body),
             (0.85, 0.140 * hip_mul * w_body, 0.096 * w_body), (1.00, 0.128 * hip_mul * w_body, 0.086 * w_body)],
            length=0.115, color=(1, 1, 1, 1), segs=20, cap_top=True, cap_bot=True, z_start=0.065, seam_back=True, uv_fn=_pants_uv
        )
        pelvis.reparentTo(body_piv); leg_nodes.append(pelvis)

        waistband = make_contoured_capsule(
            [(0.0, 0.149 * wst_mul * w_body, 0.106 * w_body), (1.0, 0.150 * hip_mul * w_body, 0.107 * w_body)],
            length=0.044, color=(0.12, 0.11, 0.10, 1.0), segs=20, cap_top=False, cap_bot=False, z_start=0.072, seam_back=True
        )
        waistband.reparentTo(body_piv)

        torso_piv = body_piv.attachNewNode("torso_piv")
        torso_piv.setPos(0.0, 0.0, 0.048)

        torso = make_contoured_capsule(
            [(0.00, 0.142 * sh_mul * w_body, 0.090 * w_body), (0.09, 0.180 * sh_mul * w_body, 0.112 * w_body),
             (0.32, 0.172 * sh_mul * w_body, 0.118 * w_body), (0.62, 0.145 * wst_mul * w_body, 0.104 * w_body),
             (0.88, 0.141 * wst_mul * w_body, 0.100 * w_body), (1.00, 0.148 * hip_mul * w_body, 0.106 * w_body)],
            length=0.395, color=(1, 1, 1, 1), segs=22, cap_top=True, cap_bot=True, z_start=0.412, seam_back=True
        )
        torso.reparentTo(torso_piv); torso_nodes.append(torso)

        head_piv = torso_piv.attachNewNode("head_piv")
        head_piv.setPos(0.0, 0.0, 0.505)
        head_piv.setScale(0.87, 0.88, 0.90)

        head_mesh = self._make_sculpted_head(fem=fem)
        head_mesh.reparentTo(head_piv); head_nodes.append(head_mesh)

        hair_mesh = self._make_hair_cap(fem=fem)
        hair_mesh.reparentTo(head_piv); hair_nodes.append(hair_mesh)

        lids = []
        for sx in (1.0, -1.0):
            ear_uv = lambda ri, nr, j, sg: (0.20 + 0.06 * (j / float(sg)), 0.45 + 0.10 * (1.0 - ri / max(1, nr - 1)))
            ear = make_ellipsoid(0.011, 0.019, 0.028, (1, 1, 1, 1), segs=12, rings=8, z_center=0.136, uv_fn=ear_uv)
            ear.setPos(sx * 0.076, 0.004, 0.0); ear.setH(10.0 * sx); ear.reparentTo(head_piv); head_nodes.append(ear)

            lid = make_ellipsoid(0.012, 0.007, 0.008, (0.64, 0.48, 0.36, 1.0), segs=10, rings=6)
            lid.setPos(sx * 0.030, -0.082, 0.143)
            lid.setSz(0.25)
            lid.hide()
            lid.reparentTo(head_piv)
            lids.append(lid)

        # طبقة أنف مخصصة للنزيف والكسر عند تلقي الضربات على الوجه
        nose_fx = make_ellipsoid(0.011, 0.013, 0.016, (1, 1, 1, 1), segs=8, rings=6)
        nose_fx.setPos(0.0, -0.095, 0.126); nose_fx.reparentTo(head_piv); head_nodes.append(nose_fx)
        nose_fx.hide()

        arms = {}
        arm_x = 0.162 * sh_mul * (0.90 + 0.10 * w_body)
        for side_name, sx in (("L", 1.0), ("R", -1.0)):
            arm_piv = torso_piv.attachNewNode("arm_" + side_name)
            arm_piv.setPos(sx * arm_x, 0.0, 0.398)

            shoulder_cap = make_ellipsoid(0.052 * w_limb, 0.054 * w_limb, 0.052 * w_limb, (1, 1, 1, 1), segs=14, rings=10, seam_back=True)
            shoulder_cap.setPos(-sx * 0.010, 0.0, -0.004)
            shoulder_cap.reparentTo(arm_piv); torso_nodes.append(shoulder_cap)

            sleeve = make_contoured_capsule([(0.0, 0.052 * w_limb, 0.052 * w_limb), (0.5, 0.048 * w_limb, 0.048 * w_limb), (1.0, 0.045 * w_limb, 0.045 * w_limb)],
                                            length=0.185, color=(1, 1, 1, 1), segs=14, cap_top=True, cap_bot=True, z_start=0.0, seam_back=True, uv_fn=_limb_uv)
            sleeve.reparentTo(arm_piv); torso_nodes.append(sleeve)

            upper_bare = make_contoured_capsule([(0.0, 0.043 * w_limb, 0.043 * w_limb), (1.0, 0.040 * w_limb, 0.040 * w_limb)],
                                                length=0.122, color=(1, 1, 1, 1), segs=14, cap_top=True, cap_bot=True, z_start=-0.178, seam_back=True, uv_fn=_limb_uv)
            upper_bare.reparentTo(arm_piv); arm_nodes.append(upper_bare)

            forearm_piv = arm_piv.attachNewNode("forearm_" + side_name)
            forearm_piv.setPos(0.0, 0.0, -0.290)
            forearm = make_contoured_capsule([(0.0, 0.040 * w_limb, 0.040 * w_limb), (0.28, 0.043 * w_limb, 0.042 * w_limb), (0.70, 0.035 * w_limb, 0.033 * w_limb), (1.0, 0.027 * w_limb, 0.025 * w_limb)],
                                             length=0.258, color=(1, 1, 1, 1), segs=14, cap_top=True, cap_bot=True, z_start=0.008, seam_back=True, uv_fn=_limb_uv)
            forearm.reparentTo(forearm_piv); arm_nodes.append(forearm)

            hand_piv = forearm_piv.attachNewNode("hand_piv_" + side_name)
            hand_piv.setPos(0.0, 0.0, -0.250); hand_piv.setH(-90.0 * sx)
            hand_mesh, fingers, h_skin = self._build_hand_with_fingers(sx, uv_fn=_limb_uv)
            hand_mesh.reparentTo(hand_piv); arm_nodes.extend(h_skin)
            arms[side_name] = {"arm": arm_piv, "forearm": forearm_piv, "hand": hand_piv, "fingers": fingers}

        legs = {}
        hip_x = 0.082 * hip_mul * (0.92 + 0.08 * w_body)
        for side_name, sx in (("L", 1.0), ("R", -1.0)):
            leg_piv = body_piv.attachNewNode("leg_" + side_name)
            leg_piv.setPos(sx * hip_x, 0.0, 0.0)

            thigh = make_contoured_capsule([(0.0, 0.082 * w_limb, 0.084 * w_limb), (0.30, 0.076 * w_limb, 0.078 * w_limb), (0.72, 0.063 * w_limb, 0.064 * w_limb), (1.0, 0.052 * w_limb, 0.053 * w_limb)],
                                           length=0.420, color=(1, 1, 1, 1), segs=16, cap_top=True, cap_bot=True, z_start=0.0, seam_back=True, uv_fn=_pants_uv)
            thigh.reparentTo(leg_piv); leg_nodes.append(thigh)

            shin_piv = leg_piv.attachNewNode("shin_" + side_name)
            shin_piv.setPos(0.0, 0.0, -0.420)
            shin = make_contoured_capsule([(0.0, 0.053 * w_limb, 0.053 * w_limb), (0.28, 0.056 * w_limb, 0.058 * w_limb), (0.68, 0.044 * w_limb, 0.045 * w_limb), (1.0, 0.036 * w_limb, 0.037 * w_limb)],
                                          length=0.420, color=(1, 1, 1, 1), segs=16, cap_top=True, cap_bot=True, z_start=0.0, seam_back=True, uv_fn=_pants_uv)
            shin.reparentTo(shin_piv); leg_nodes.append(shin)

            foot_piv = shin_piv.attachNewNode("foot_" + side_name)
            foot_piv.setPos(0.0, 0.0, -0.420)
            foot_mesh = make_rounded_foot(segs=16)
            foot_mesh.reparentTo(foot_piv); shoe_nodes.append(foot_mesh)
            legs[side_name] = {"leg": leg_piv, "shin": shin_piv, "foot": foot_piv}

        base_h = 1.68
        if abs(height - base_h) > 1e-4:
            root.setScale(height / base_h)

        rig = {
            "root": root, "body": body_piv, "torso_piv": torso_piv, "head_piv": head_piv,
            "arms_rig": arms, "legs_rig": legs, "nose": nose_fx, "cranium": head_mesh, "lids": lids,
            "head": head_piv, "hair": hair_nodes, "torso": torso_piv,
            "arms": arms, "legs": legs, "body_arms": arm_nodes, "body_legs": leg_nodes,
            "shoes": shoe_nodes, "skin": arm_nodes + head_nodes, "shirt": torso_nodes, "pants": leg_nodes,
        }
        rig["tex_parts"] = {"head": head_nodes, "hair": hair_nodes, "torso": torso_nodes,
                            "arms": arm_nodes, "legs": leg_nodes, "shoes": shoe_nodes}
        self.apply_character_parts(rig["tex_parts"], tex_set)
        return root, rig

    def _set_finger_curl(self, fingers, finger_curl, thumb_curl=None, spread=0.0):
        if thumb_curl is None:
            thumb_curl = finger_curl * 0.65
        for prox_piv, dist_piv, base_splay, is_thumb in fingers:
            if is_thumb:
                prox_piv.setR(base_splay + thumb_curl * (0.45 if base_splay < 0 else -0.45))
                dist_piv.setP(-thumb_curl * 0.85)
            else:
                prox_piv.setR(base_splay * (1.0 + spread))
                prox_piv.setP(-finger_curl)
                dist_piv.setP(-finger_curl * 1.1)

    def _animate_character(self, dt, moving, is_air, swimming, speed_mps):
        rig = getattr(self, "char_rig", None)
        if rig is None:
            return
        if getattr(self, "_counter_t", 0.0) > 0.0:
            self._counter_t = max(0.0, self._counter_t - dt)
        # رمش طبيعي للعينين
        bt = rig.get("_blink_t", 3.2) - dt
        if bt <= -0.14:
            bt = random.uniform(2.6, 5.2)
        rig["_blink_t"] = bt
        for ld in rig.get("lids", ()):
            if bt <= 0.0:
                ld.setSz(1.05)
                ld.show()
            else:
                ld.hide()

        body, torso, head = rig["body"], rig["torso"], rig["head"]
        armL, armR = rig["arms"]["L"], rig["arms"]["R"]
        legL, legR = rig["legs"]["L"], rig["legs"]["R"]

        by = 0.0
        bz = 0.915
        bp = br = bh = 0.0
        tp = tr = th = 0.0
        hp = hr = hh = 0.0
        aL_p, aL_r, aL_h, fL_p = 0.0, -3.0, 0.0, -10.0
        aR_p, aR_r, aR_h, fR_p = 0.0,  3.0, 0.0, -10.0
        hL_h, hR_h = -90.0, 90.0
        hL_r = hR_r = 0.0
        curl_L = curl_R = 18.0
        spread_L = spread_R = 0.0
        lL_p = sL_p = f_L_p = 0.0
        lR_p = sR_p = f_R_p = 0.0
        lL_r = lR_r = 0.0
        blend_rate = 15.0

        t = self.time
        if self._dead_t > 0.0:
            u = min(1.0, (1.5 - self._dead_t) / 0.45)
            bz = 0.915 - 0.78 * u
            bp = 86.0 * u
            aL_r, aR_r = -28.0 * u, 28.0 * u
            sL_p, sR_p = 20.0 * u, 10.0 * u
            blend_rate = 20.0
        elif self._roll_t > 0.0:
            u = 1.0 - (self._roll_t / 0.45)
            bz = 0.62
            bp = 360.0 * u
            lL_p = lR_p = -65.0
            sL_p = sR_p = 105.0
            aL_p = aR_p = -75.0
            fL_p = fR_p = -85.0
            curl_L = curl_R = 72.0
            blend_rate = 30.0
        elif self._flinch_t > 0.0:
            u = math.sin(math.pi * (self._flinch_t / 0.32))
            tp = -22.0 * u
            hp = -16.0 * u
            aL_r, aR_r = -22.0 * u, 22.0 * u
            fL_p = fR_p = -48.0 * u
            blend_rate = 26.0
        elif self.driving is not None:
            steer = self.keys["left"] - self.keys["right"]
            bz = 0.52
            tp = 8.0
            lL_p = lR_p = -82.0
            sL_p = sR_p = 74.0
            f_L_p = f_R_p = 14.0
            aL_p = -54.0 + steer * 10.0
            aR_p = -54.0 - steer * 10.0
            aL_r, aR_r = 6.0, -6.0
            fL_p = -44.0 - steer * 8.0
            fR_p = -44.0 + steer * 8.0
            hL_h, hR_h = -35.0, 35.0
            curl_L = curl_R = 54.0
            blend_rate = 22.0
        elif self.sitting:
            bz = 0.56
            tp = 5.0
            lL_p = lR_p = -84.0
            sL_p = sR_p = 88.0
            aL_p = aR_p = -32.0
            fL_p = fR_p = -46.0
            curl_L = curl_R = 26.0
        elif swimming:
            if moving:
                ph = t * 5.0
                bz = 0.90
                bp = 76.0
                th = 14.0 * math.sin(ph)
                hp = -54.0
                aL_p = -95.0 - 75.0 * math.sin(ph)
                aR_p = -95.0 + 75.0 * math.sin(ph)
                aL_r = -14.0 - 10.0 * max(0.0, math.cos(ph))
                aR_r =  14.0 + 10.0 * max(0.0, -math.cos(ph))
                fL_p = -22.0 - 28.0 * max(0.0, -math.cos(ph))
                fR_p = -22.0 - 28.0 * max(0.0, math.cos(ph))
                hL_h, hR_h = 0.0, 0.0
                curl_L = curl_R = 6.0
                spread_L = spread_R = 0.25
                lL_p = 14.0 * math.sin(ph * 1.8)
                lR_p = -14.0 * math.sin(ph * 1.8)
                sL_p = 18.0 + 14.0 * max(0.0, math.cos(ph * 1.8))
                sR_p = 18.0 + 14.0 * max(0.0, -math.cos(ph * 1.8))
                f_L_p = f_R_p = 28.0
            else:
                ph = t * 2.4
                bz = 0.92
                bp = 12.0
                hp = -10.0
                aL_p = -36.0 + 16.0 * math.sin(ph)
                aR_p = -36.0 - 16.0 * math.sin(ph)
                aL_r = -26.0 - 10.0 * math.cos(ph)
                aR_r =  26.0 + 10.0 * math.cos(ph)
                fL_p = fR_p = -42.0
                lL_p = -18.0 + 18.0 * math.sin(ph)
                lR_p = -18.0 - 18.0 * math.sin(ph)
                sL_p = 28.0 + 16.0 * math.cos(ph)
                sR_p = 28.0 - 16.0 * math.cos(ph)
                curl_L = curl_R = 12.0
            blend_rate = 10.0
        elif self._punch_t > 0.0:
            dur = max(getattr(self, "_atk_dur", 0.30), 0.1)
            p_prog = max(0.0, min(1.0, 1.0 - (self._punch_t / dur)))
            kind = getattr(self, "_punch_kind", "cross")
            if p_prog < 0.16:
                w = p_prog / 0.16
                ext = -0.25 * math.sin(w * math.pi * 0.5)
            elif p_prog < 0.42:
                w = (p_prog - 0.16) / 0.26
                ext = -0.25 + 1.25 * (1.0 - (1.0 - w) ** 3)
            else:
                w = (p_prog - 0.42) / 0.58
                ext = 1.0 - (w * w * (3.0 - 2.0 * w))
            snap = max(0.0, ext)

            if kind == "jab":
                bz = 0.875 - 0.032 * snap
                by = -0.11 * snap
                bh, th, hh = -14.0 * ext, -28.0 * ext, 34.0 * ext
                tp, hp = 10.0 * snap, -6.0 * snap
                aL_p, aL_h, aL_r = -62.0 - 28.0 * ext, -10.0 * snap, -8.0
                fL_p, hL_h, hL_r = -92.0 + 84.0 * snap, -90.0 + 78.0 * snap, 75.0 * snap
                aR_p, aR_h, aR_r, fR_p = -72.0, 18.0, 4.0, -124.0
                lL_p, sL_p = -26.0 - 8.0 * snap, 34.0 + 10.0 * snap
                lR_p, sR_p = 20.0 + 6.0 * snap, 16.0
            elif kind == "cross":
                bz = 0.855 - 0.035 * snap
                by = -0.14 * snap
                bh, th, hh = 24.0 * ext, 44.0 * ext, -54.0 * ext
                tp, hp = 14.0 * snap, -8.0 * snap
                aR_p, aR_h, aR_r = -58.0 - 34.0 * ext, 14.0 * snap, 8.0
                fR_p, hR_h, hR_r = -98.0 + 90.0 * snap, 90.0 - 78.0 * snap, -75.0 * snap
                aL_p, aL_h, aL_r, fL_p = -72.0, -18.0, -4.0, -124.0
                lL_p, sL_p = -30.0 - 8.0 * snap, 38.0 + 10.0 * snap
                lR_p, sR_p, f_R_p = 24.0 + 10.0 * snap, 16.0, 22.0 * snap
            elif kind == "hook":
                # هوك أفقي حقيقي بمحاذاة الذقن: الكوع يرتفع جانبياً ثم يلتف عبر الهدف
                bz = 0.850 - 0.025 * snap
                by = -0.10 * snap
                bh, th, hh = 28.0 * ext, 52.0 * ext, -60.0 * ext
                tp, hp = 12.0 * snap, -6.0 * snap
                aR_p = -4.0
                aR_r = 82.0 * min(1.0, 0.35 + 0.65 * abs(ext))
                aR_h = -18.0 + 82.0 * ext
                fR_p = -92.0
                hR_h, hR_r = 90.0, -80.0 * snap
                aL_p, aL_h, aL_r, fL_p = -74.0, -18.0, -6.0, -126.0
                lL_p, sL_p = -28.0, 36.0
                lR_p, sR_p = 22.0, 18.0
            else:
                # أبركات صاعد حقيقي من مستوى الخصر إلى الذقن
                u_lift = max(0.0, ext)
                dip = max(0.0, -ext) * 4.0
                bz = 0.835 - 0.035 * dip + 0.055 * u_lift
                by = -0.12 * u_lift
                bh, th, hh = 22.0 * ext, 38.0 * ext, -46.0 * ext
                tp = 14.0 * dip - 8.0 * u_lift
                hp = -8.0 * dip + 4.0 * u_lift
                aR_p = 12.0 - 78.0 * u_lift
                aR_h, aR_r = 12.0 * u_lift, 10.0
                fR_p = -102.0 + 18.0 * u_lift
                hR_h, hR_r = 0.0, 0.0
                aL_p, aL_h, aL_r, fL_p = -74.0, -18.0, -6.0, -126.0
                lL_p, sL_p = -32.0 + 10.0 * u_lift, 42.0 - 14.0 * u_lift
                lR_p, sR_p = 20.0, 24.0 - 10.0 * u_lift

            curl_L = curl_R = 86.0
            blend_rate = 68.0 if (0.14 <= p_prog <= 0.46) else 24.0
        elif self._kick_t > 0.0:
            dur = max(getattr(self, "_atk_dur", 0.40), 0.1)
            k_prog = max(0.0, min(1.0, 1.0 - (self._kick_t / dur)))
            if k_prog < 0.24:
                u = k_prog / 0.24
                s_u = u * u * (3.0 - 2.0 * u)
                lift, snap = s_u, 0.0
            elif k_prog < 0.48:
                u = (k_prog - 0.24) / 0.24
                lift, snap = 1.0, 1.0 - (1.0 - u) ** 2
            elif k_prog < 0.72:
                u = (k_prog - 0.48) / 0.24
                lift, snap = 1.0 - 0.15 * u, 1.0 - u * 0.82
            else:
                u = (k_prog - 0.72) / 0.28
                lift, snap = 0.85 * (1.0 - u), 0.18 * (1.0 - u)

            k_kind = getattr(self, "_kick_kind", "roundhouse")
            curl_L = curl_R = 80.0
            blend_rate = 62.0 if (0.20 <= k_prog <= 0.52) else 24.0

            if k_kind == "stomp":
                bz, by = 0.89, -0.06 * snap
                tp, hp = 24.0 * snap, -14.0 * snap
                lR_p = -62.0 * lift + 44.0 * snap
                sR_p = 76.0 * lift * (1.0 - 0.75 * snap)
                f_R_p = 10.0 * snap
                aL_p, aR_p, fL_p, fR_p = -34.0, -34.0, -64.0, -64.0
            elif k_kind == "low":
                bz, by = 0.88, -0.08 * snap
                bh, th, hh = -30.0 * snap, 18.0 * snap, 12.0 * snap
                tp, tr = -8.0 * snap, -10.0 * lift
                lR_p = -32.0 * lift
                lR_r = 44.0 * lift
                sR_p = 64.0 * lift * (1.0 - 0.82 * snap)
                lL_p, sL_p = -14.0 * lift, 20.0 * lift
                aL_p, aR_p, fL_p, fR_p = -64.0, -48.0, -110.0, -96.0
            elif k_kind == "push":
                bz, by = 0.89, -0.10 * snap
                bh, tp, hp = 12.0 * snap, -18.0 * snap, 14.0 * snap
                lR_p = -86.0 * lift - 12.0 * snap
                sR_p = 96.0 * lift * (1.0 - 0.90 * snap)
                f_R_p = -24.0 * snap
                aL_p, aR_p, fL_p, fR_p = -56.0, -34.0, -106.0, -84.0
            else:
                # ركلة دائرية أفقية (Roundhouse) بدوران الحوض وموازنة الجذع
                bz, by = 0.885, -0.09 * snap
                bh = -28.0 * lift + 86.0 * snap
                th, hh = -26.0 * snap, -34.0 * snap
                tp, tr = -10.0 * lift, -22.0 * lift
                lR_p = -12.0 * lift
                lR_r = 76.0 * lift
                sR_p = 98.0 * lift * (1.0 - 0.88 * snap)
                f_R_p = 24.0 * snap
                lL_p, sL_p = -8.0 * lift, 14.0 * lift
                aL_p, aL_r, fL_p = -54.0, -18.0, -106.0
                aR_p, aR_r, fR_p = -18.0, 26.0, -84.0
        elif getattr(self, "_blocking", False) and not moving:
            bob = math.sin(t * 4.5)
            bz = 0.86 + 0.008 * bob
            bh, th, hh = -18.0, -8.0, 26.0
            tp, hp = 12.0, -10.0
            aL_p, aL_h, aL_r, fL_p = -76.0, -24.0, -8.0, -118.0
            aR_p, aR_h, aR_r, fR_p = -78.0,  24.0,  8.0, -122.0
            lL_p, sL_p, f_L_p = -22.0, 30.0, -8.0
            lR_p, sR_p, f_R_p =  18.0, 22.0, -4.0
            curl_L = curl_R = 86.0
            blend_rate = 24.0
        elif self._wave_t > 0.0:
            ph = t * 8.5
            aR_p = -132.0
            aR_r = 26.0 + 18.0 * math.sin(ph)
            fR_p = -32.0 + 18.0 * math.cos(ph)
            hR_h = 0.0
            curl_R = 4.0
            spread_R = 0.45
            hp = -4.0
            hr = 5.0
        elif is_air:
            bz = 0.90
            tp = 8.0
            aL_p, aL_r, fL_p = -42.0, -20.0, -52.0
            aR_p, aR_r, fR_p = -22.0,  20.0, -45.0
            lL_p, sL_p = -42.0, 56.0
            lR_p, sR_p = -16.0, 32.0
            curl_L = curl_R = 34.0
            blend_rate = 14.0
        elif self._land_t > 0.0 and not moving:
            u = math.sin(math.pi * min(1.0, self._land_t / 0.18))
            bz = 0.915 - 0.22 * u
            tp = 18.0 * u
            hp = -12.0 * u
            lL_p = lR_p = -36.0 * u
            sL_p = sR_p = 66.0 * u
            f_L_p = f_R_p = -28.0 * u
            aL_p = aR_p = -24.0 * u
            fL_p = fR_p = -50.0 * u
            blend_rate = 28.0
        elif self.keys.get("descend") and not swimming:
            c_bob = math.sin(self._gait_phase) if moving else 0.0
            bz = 0.63 + 0.015 * abs(c_bob)
            tp = 22.0
            hp = -18.0
            if moving:
                self._gait_phase = (self._gait_phase + dt * max(speed_mps, 1.4) * 3.6) % (2.0 * math.pi)
                sn, cs = math.sin(self._gait_phase), math.cos(self._gait_phase)
                lL_p = -54.0 - 20.0 * sn
                lR_p = -54.0 + 20.0 * sn
                sL_p = 82.0 + 20.0 * max(0.0, cs)
                sR_p = 82.0 + 20.0 * max(0.0, -cs)
                aL_p = -18.0 + 18.0 * sn
                aR_p = -18.0 - 18.0 * sn
            else:
                lL_p, lR_p = -58.0, -42.0
                sL_p, sR_p = 94.0, 82.0
                aL_p = aR_p = -24.0
            fL_p = fR_p = -62.0
            f_L_p = f_R_p = -24.0
            curl_L = curl_R = 45.0
            blend_rate = 14.0
        elif moving:
            running = bool(self.keys.get("run"))
            turn_bank = max(-8.0, min(8.0, (self.keys["right"] - self.keys["left"]) * 7.5))
            if running:
                eff_spd = max(min(speed_mps, 9.5), 4.5)
                omega = 1.41 * eff_spd
                self._gait_phase = (self._gait_phase + dt * omega) % (2.0 * math.pi)
                ph = self._gait_phase
                sn, cs = math.sin(ph), math.cos(ph)

                bz = 0.885 + 0.042 * abs(sn)
                tp = 15.0 + 2.5 * abs(cs)
                hp = -11.0
                th = 11.0 * sn
                hh = -9.0 * sn
                br = 2.8 * cs + turn_bank

                lL_p = -48.0 * sn - 4.0
                lR_p =  48.0 * sn - 4.0
                sL_p = 14.0 + 76.0 * max(0.0, cs) ** 1.15 + 10.0 * max(0.0, -sn)
                sR_p = 14.0 + 76.0 * max(0.0, -cs) ** 1.15 + 10.0 * max(0.0, sn)
                f_L_p = 18.0 * max(0.0, sn) - 10.0 * max(0.0, -sn)
                f_R_p = 18.0 * max(0.0, -sn) - 10.0 * max(0.0, sn)

                aL_p =  44.0 * sn + 4.0
                aR_p = -44.0 * sn + 4.0
                aL_h = -14.0 * max(0.0, sn)
                aR_h =  14.0 * max(0.0, -sn)
                aL_r, aR_r = -4.0, 4.0
                fL_p = -88.0 - 16.0 * max(0.0, -sn)
                fR_p = -88.0 - 16.0 * max(0.0, sn)
                curl_L = curl_R = 68.0
            else:
                eff_spd = max(min(speed_mps, 3.2), 1.5)
                self._gait_phase = (self._gait_phase + dt * eff_spd * 3.96) % (2.0 * math.pi)
                ph = self._gait_phase
                sn, cs = math.sin(ph), math.cos(ph)

                bz = 0.902 + 0.014 * abs(sn)
                tp = 4.0
                hp = -3.0
                th = 5.0 * sn
                hh = -4.0 * sn
                br = 1.8 * cs + turn_bank * 0.4

                lL_p = -26.0 * sn
                lR_p =  26.0 * sn
                sL_p = 4.0 + 36.0 * max(0.0, cs)
                sR_p = 4.0 + 36.0 * max(0.0, -cs)
                f_L_p = -10.0 * max(0.0, sn) + 12.0 * max(0.0, -sn)
                f_R_p = -10.0 * max(0.0, -sn) + 12.0 * max(0.0, sn)

                aL_p =  20.0 * sn
                aR_p = -20.0 * sn
                aL_r, aR_r = -3.5, 3.5
                fL_p = -14.0 - 14.0 * max(0.0, -sn)
                fR_p = -14.0 - 14.0 * max(0.0, sn)
                curl_L = curl_R = 22.0
        else:
            if getattr(self, "_combat_t", 0.0) > 0.0:
                bob = math.sin(t * 5.5)
                bz = 0.875 + 0.008 * bob
                bh, th, hh = -16.0, -10.0, 26.0
                tp, hp = 10.0, -8.0
                aL_p, aL_h, aL_r, fL_p = -56.0 + 3.0 * bob, -16.0, -6.0, -106.0
                aR_p, aR_h, aR_r, fR_p = -58.0 - 3.0 * bob,  16.0,  6.0, -112.0
                lL_p, sL_p, f_L_p = -18.0, 24.0, -6.0
                lR_p, sR_p, f_R_p =  16.0, 18.0, -2.0
                curl_L = curl_R = 80.0
            else:
                injured = (getattr(self, "player_hp", 100.0) < 40.0)
                br_t = math.sin(t * (2.8 if injured else 1.9))
                bz = 0.915 + 0.004 * br_t - (0.03 if injured else 0.0)
                tp = (8.0 if injured else 1.2) + 1.5 * br_t
                hp = -tp
                aL_r = -6.0 - 0.8 * br_t
                aR_r =  6.0 + 0.8 * br_t
                fL_p = fR_p = -22.0 if injured else -15.0
                curl_L = curl_R = 24.0

        tgt = {
            "by": by, "bz": bz, "bp": bp, "br": br, "bh": bh,
            "tp": tp, "tr": tr, "th": th, "hp": hp, "hr": hr, "hh": hh,
            "aL_p": aL_p, "aL_r": aL_r, "aL_h": aL_h, "fL_p": fL_p,
            "aR_p": aR_p, "aR_r": aR_r, "aR_h": aR_h, "fR_p": fR_p,
            "hL_h": hL_h, "hR_h": hR_h, "hL_r": hL_r, "hR_r": hR_r,
            "curl_L": curl_L, "curl_R": curl_R, "spread_L": spread_L, "spread_R": spread_R,
            "lL_p": lL_p, "sL_p": sL_p, "f_L_p": f_L_p, "lL_r": lL_r,
            "lR_p": lR_p, "sR_p": sR_p, "f_R_p": f_R_p, "lR_r": lR_r,
        }
        cur = rig.get("_cur_pose")
        if cur is None:
            cur = dict(tgt)
            rig["_cur_pose"] = cur
        elif self._roll_t > 0.0:
            cur.update(tgt)
        else:
            alpha = 1.0 - math.exp(-blend_rate * max(dt, 0.001))
            for k, v in tgt.items():
                cur[k] += (v - cur[k]) * alpha

        body.setPos(0.0, cur["by"], cur["bz"])
        body.setHpr(cur["bh"], cur["bp"], cur["br"])
        torso.setHpr(cur["th"], cur["tp"], cur["tr"])
        head.setHpr(cur["hh"], cur["hp"], cur["hr"])

        armL["arm"].setHpr(cur["aL_h"], cur["aL_p"], cur["aL_r"])
        armL["forearm"].setP(cur["fL_p"])
        armL["hand"].setHpr(cur["hL_h"], 0.0, cur["hL_r"])
        self._set_finger_curl(armL["fingers"], cur["curl_L"], spread=cur["spread_L"])

        armR["arm"].setHpr(cur["aR_h"], cur["aR_p"], cur["aR_r"])
        armR["forearm"].setP(cur["fR_p"])
        armR["hand"].setHpr(cur["hR_h"], 0.0, cur["hR_r"])
        self._set_finger_curl(armR["fingers"], cur["curl_R"], spread=cur["spread_R"])

        legL["leg"].setHpr(0.0, cur["lL_p"], cur["lL_r"])
        legL["shin"].setP(cur["sL_p"])
        legL["foot"].setP(cur["f_L_p"])

        legR["leg"].setHpr(0.0, cur["lR_p"], cur["lR_r"])
        legR["shin"].setP(cur["sR_p"])
        legR["foot"].setP(cur["f_R_p"])
    def _ground(self, node):
        node.setTag("ground", "1")
        return node

    def slab(self, w, d, h, color, x, y, z=0.0, hpr=None):
        b = make_box(w, d, h, color)
        b.reparentTo(self.statics)
        b.setPos(x, y, z)
        if hpr:
            b.setHpr(*hpr)
        return b

    def _proc_tex(self, key, rgb, var=0.06, grid=False):
        cache = getattr(self, "_proc_cache", None)
        if cache is None:
            cache = self._proc_cache = {}
        if key in cache:
            return cache[key]
        rng = random.Random(hash(key) & 0xFFFF)
        img = PNMImage(64, 64)
        for yy in range(64):
            for xx in range(64):
                d = rng.uniform(-var, var) - (0.08 if grid and (xx % 16 == 0 or yy % 16 == 0) else 0.0)
                img.setXel(xx, yy, min(max(rgb[0] + d, 0.0), 1.0),
                           min(max(rgb[1] + d, 0.0), 1.0), min(max(rgb[2] + d, 0.0), 1.0))
        tex = Texture("proc_" + key)
        tex.load(img)
        tex.setWrapU(Texture.WMRepeat)
        tex.setWrapV(Texture.WMRepeat)
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        cache[key] = tex
        return tex

    def place_along_corniche(self, node, y_pos, side="inland", x_offset=0.0, z_offset=0.0):
        base = HX_PROMENADE if side == "sea" else HX_SIDEWALK
        wx, wy = corniche_to_world(y_pos, base + x_offset)
        node.setPos(wx, wy, z_offset)
        return (wx, wy, z_offset)

    def log_layout(self):
        SPAWN_Y = 10.0
        for (name, y, hx, z) in (
            ("START y=0 (promenade)", 0.0, HX_PROMENADE, 1.0),
            ("Breakwater (sea side)", 35.0, 55.0, 0.55),
            ("La Sirene + arched building", 65.0, HX_FACADE, 1.0),
            ("Curved white building (hero)", 514.0, -16.0, 1.0),
            ("I LOVE SOUSSE sign", 962.0, HX_PROMENADE, 1.0),
        ):
            wx, wy = corniche_to_world(y, hx)
            d = y - SPAWN_Y
            rel = ("%+d m ahead" % d) if d >= 0 else ("%d m behind" % d)
            print("[LAYOUT] %-32s world(x=%7.1f, y=%6.1f, z=%.2f)  %s" % (name, wx, wy, z, rel))

    def tex_image(self, node, w, h, fname, flip_u=False):
        cache = getattr(self, "_img_cache", None)
        if cache is None:
            cache = self._img_cache = {}
        if fname not in cache:
            tex = None
            p = find_file(fname)
            if p:
                tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
                tex.setWrapU(Texture.WMClamp)
                tex.setWrapV(Texture.WMClamp)
                tex.setMinfilter(Texture.FTLinear)
                tex.setMagfilter(Texture.FTLinear)
            cache[fname] = tex
        tex = cache[fname]
        if tex is None:
            return False
        node.setTexture(tex)
        if flip_u:
            node.setTexScale(TextureStage.getDefault(), -4.0 / w, 4.0 / h)
            node.setTexOffset(TextureStage.getDefault(), 1.0, 0.0)
        else:
            node.setTexScale(TextureStage.getDefault(), 4.0 / w, 4.0 / h)
        return True

    def props_tex(self):
        if hasattr(self, "_props_done"):
            return self._props_tex
        self._props_done = True
        self._props_tex = None
        p = find_file("corniche_props_2x3.png")
        if p:
            tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
            tex.setWrapU(Texture.WMClamp)
            tex.setWrapV(Texture.WMClamp)
            tex.setMinfilter(Texture.FTLinear)
            tex.setMagfilter(Texture.FTLinear)
            self._props_tex = tex
        return self._props_tex

    def tex_cell(self, node, col, row, w=4.0, h=4.0, uv01=False):
        tex = self.props_tex()
        if tex is None:
            return False
        ins, uc, vc = 0.03, 1.0 / 3.0, 1.0 / 2.0
        ou, ov = col * uc + uc * ins, 1.0 - (row + 1) * vc + vc * ins
        su, sv = (uc * (1 - 2 * ins), vc * (1 - 2 * ins)) if uv01 else ((4.0 / w) * uc * (1 - 2 * ins), (4.0 / h) * vc * (1 - 2 * ins))
        node.setTexture(tex)
        node.setTexScale(TextureStage.getDefault(), su, sv)
        node.setTexOffset(TextureStage.getDefault(), ou, ov)
        return True

    def make_billboard(self, fname, w, h, x, y, z):
        cm = CardMaker("bb")
        cm.setFrame(-w * 0.5, w * 0.5, 0.0, h)
        root = self.statics.attachNewNode("bb_root")
        root.setPos(x, y, z)
        root.setTag("trunk_r", "0.35" if "palm" in fname else "0.55")
        for ang in (0.0, 90.0):
            c = root.attachNewNode(cm.generate())
            c.setH(ang)
            c.setTwoSided(True)
            self.tex_image(c, 4.0, 4.0, fname)
            c.setTexScale(TextureStage.getDefault(), 1.0, 1.0)
            c.setTransparency(TransparencyAttrib.MBinary)
        return root

    def _make_proc_road_tex(self, wet=False):
        key = "proc_road_wet" if wet else "proc_road_dry"
        cache = self.__dict__.setdefault("_proc_cache", {})
        if key in cache:
            return cache[key]
        N = 256
        rng = random.Random(404 if wet else 303)
        img = PNMImage(N, N)
        # نقاط برك ماء متصلة (Seamless) للطريق الرطب
        blobs = [(rng.uniform(0.0, 1.0), rng.uniform(0.0, 1.0), rng.uniform(0.08, 0.22)) for _ in range(14)] if wet else []
        for yy in range(N):
            v = yy / float(N)
            for xx in range(N):
                u = xx / float(N)
                grain = rng.uniform(-0.045, 0.045)
                # خطوط تآكل الإطارات الخفيفة في منتصف الممرات + تشققات دقيقة
                rut = -0.025 * (math.sin(u * math.tau * 2.0) ** 2)
                crack = -0.05 if (abs(math.sin((u * 3.0 + v * 2.0) * math.pi) + 0.25 * math.sin(v * 18.0)) < 0.03 and ((xx + yy) % 7 < 3)) else 0.0
                base = (0.11 if wet else 0.17) + grain + rut + crack
                if wet:
                    puddle = 0.0
                    for bx, by, br in blobs:
                        dx = abs(u - bx)
                        dy = abs(v - by)
                        dx = min(dx, 1.0 - dx)
                        dy = min(dy, 1.0 - dy)
                        d = math.hypot(dx, dy) / br
                        if d < 1.0:
                            puddle = max(puddle, (1.0 - d * d) ** 1.8)
                    if puddle > 0.35:
                        k = (puddle - 0.35) / 0.65
                        # برك تعكس ضوء السماء برقة مع حواف داكنة رطبة
                        r = base * (1.0 - 0.35 * k) + 0.22 * k
                        g = base * (1.0 - 0.35 * k) + 0.25 * k
                        b = base * (1.0 - 0.30 * k) + 0.30 * k
                        img.setXel(xx, yy, max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))
                        continue
                    elif puddle > 0.15:
                        base *= 0.80  # حافة رطبة داكنة حول البركة
                c = max(0.0, min(1.0, base))
                img.setXel(xx, yy, c, c, c * 1.02)
        tex = Texture(key)
        tex.load(img)
        tex.setWrapU(Texture.WMRepeat)
        tex.setWrapV(Texture.WMRepeat)
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        cache[key] = tex
        return tex

    def build_cross_section(self):
        sand, pave, asphalt, curb, white = (0.95, 0.88, 0.72, 1), (0.92, 0.90, 0.85, 1), (0.20, 0.20, 0.21, 1), (0.72, 0.72, 0.72, 1), (0.95, 0.95, 0.95, 1)

        def _load_rep(fname, fb_key, fb_rgb, var=0.05, grid=False):
            p = find_file(fname)
            if p:
                tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
                tex.setWrapU(Texture.WMRepeat)
                tex.setWrapV(Texture.WMRepeat)
                tex.setMinfilter(Texture.FTLinear)
                tex.setMagfilter(Texture.FTLinear)
                return tex
            return self._proc_tex(fb_key, fb_rgb, var, grid)

        sandtex = _load_rep("sand.png", "sand", (0.88, 0.77, 0.54), 0.08)
        sidetex = _load_rep("sidewalk.png", "side", (0.82, 0.79, 0.72), 0.04, True)
        p_rd = find_file("road.png")
        roadtex = _load_rep("road.png", "road", (0.18, 0.18, 0.20), 0.05) if p_rd else self._make_proc_road_tex(wet=False)
        walltex = _load_rep("wall.png", "wall", (0.65, 0.63, 0.60), 0.05, True)
        prom_p = find_file("surf_promenade.png")
        promtex = _load_rep("surf_promenade.png", "prom", (0.82, 0.79, 0.72), 0.04, True) if prom_p else sidetex
        self.ptex = promtex if prom_p else None

        seg_w = 25.0
        for i in range(int(LEN // seg_w)):
            sx = -HX + seg_w * 0.5 + i * seg_w
            sn = self._ground(self.slab(seg_w, 21.0, 0.20, sand, sx, 15.5, -0.20))
            sn.setTexture(sandtex)
            sn.setTexScale(TextureStage.getDefault(), 2.2, 2.2)
            slope = self._ground(self.slab(seg_w, 5.2, 0.20, sand, sx, 28.5, -0.46, hpr=(0, -6.5, 0)))
            slope.setTexture(sandtex)
            slope.setTexScale(TextureStage.getDefault(), 2.2, 2.2)
            pr = self._ground(self.slab(seg_w, 6.0, 1.0, pave, sx, 2.0))
            pr.setTexture(promtex)
            pr.setTexScale(TextureStage.getDefault(), PAVE_TEX_SCALE, PAVE_TEX_SCALE)
            rd = self._ground(self.slab(seg_w, 19.0, 0.85, asphalt, sx, -10.5, 0.0))
            rd.setTexture(roadtex)
            rd.setTag("road", "1")
            wk = self._ground(self.slab(seg_w, 6.2, 1.0, pave, sx, -22.9))
            wk.setTag("noshift", "1")
            wk.setTexture(sidetex)
            wk.setTexScale(TextureStage.getDefault(), PAVE_TEX_SCALE, PAVE_TEX_SCALE)
            wl = self.slab(seg_w, 0.3, 1.0, (0.72, 0.70, 0.68, 1), sx, 5.05)
            wl.setTexture(walltex)
            wl.setTexScale(TextureStage.getDefault(), 1.0, 4.0)
            c1 = self.slab(seg_w, 0.3, 0.16, curb, sx, -1.15, 0.85)
            c2 = self.slab(seg_w, 0.3, 0.16, curb, sx, -19.85, 0.85)
            c2.setTag("noshift", "1")
            self._ground(c1)
            self._ground(c2)
            c1.setTexture(walltex)
            c2.setTexture(walltex)

        cuts = sorted([(gx - 2.8, gx + 2.8) for gx in STONE_GAP_X] + [(sx - STAIR_HALF - 0.5, sx + STAIR_HALF + 0.5) for sx in STAIR_X])
        cur = -HX
        for g0, g1 in cuts:
            if g0 > cur + 0.5:
                self._stone_wall_run(cur, g0, walltex)
            cur = max(cur, g1)
        if HX - cur > 0.5:
            self._stone_wall_run(cur, HX, walltex)
        for i in range(int(LEN // 10) if ROAD_MARKINGS else 0):
            lx = -HX + 5 + i * 10
            self._ground(self.slab(10.0, 0.12, 0.014, (0.76, 0.64, 0.24, 1), lx, -10.35, 0.852))
            self._ground(self.slab(10.0, 0.12, 0.014, (0.76, 0.64, 0.24, 1), lx, -10.65, 0.852))
            self._ground(self.slab(2.8, 0.12, 0.014, (0.78, 0.78, 0.76, 1), lx, -5.75, 0.852))
            self._ground(self.slab(2.8, 0.12, 0.014, (0.78, 0.78, 0.76, 1), lx, -15.25, 0.852))

    def _stone_wall_run(self, x0, x1, walltex):
        w = x1 - x0
        n = max(1, int(round(w / 7.2)))
        pw = w / n
        for k in range(n):
            st = self.slab(pw - 0.10, 0.7, 0.38, (0.68, 0.68, 0.70, 1), x0 + (k + 0.5) * pw, 4.65, 1.0)
            st.setTexture(walltex)
        for k in range(n + 1):
            px = x0 + k * pw
            self.slab(0.50, 0.90, 0.58, (0.76, 0.76, 0.78, 1), px, 4.65, 1.0).setTexture(walltex)
            self.slab(0.62, 1.02, 0.07, (0.82, 0.82, 0.84, 1), px, 4.65, 1.58)
        sh = make_box_open(w, 0.34, 0.02, (0.04, 0.05, 0.07, 0.08), _SKIP_ALL_BUT_TOP)
        sh.reparentTo(self.statics)
        sh.setPos(x0 + w * 0.5, 4.65 - 0.35 - 0.17, 1.01)
        sh.setTransparency(TransparencyAttrib.MAlpha)
        sh.setDepthWrite(False)
        sh.setLightOff()

    def build_breakwater(self):
        ess_path = find_file("ess_rock.png")
        esstex = None
        if ess_path:
            esstex = self.loader.loadTexture(Filename.fromOsSpecific(ess_path))
            esstex.setWrapU(Texture.WMRepeat)
            esstex.setWrapV(Texture.WMRepeat)
            esstex.setMinfilter(Texture.FTLinear)
            esstex.setMagfilter(Texture.FTLinear)
        rock, rock2, conc = (0.88, 0.85, 0.82, 1), (0.97, 0.95, 0.92, 1), (0.78, 0.76, 0.72, 1)
        OX = 465.0
        self.slab(66, 5.0, 1.1, conc, OX, 44.0, -0.55)
        self.slab(66, 0.5, 0.8, conc, OX, 46.2, 0.55)
        self.pixel_text("1925", OX + 8.0, 45.88, 1.02, (0.10, 0.20, 0.55, 1))
        for k in range(30):
            x = OX - 31.0 + k * 2.15 + RNG.uniform(-0.5, 0.5)
            for (yy, zz) in ((41.6, -0.45), (46.6, -0.45), (42.2, 0.35), (46.0, 0.35)):
                if RNG.random() < 0.30:
                    continue
                s = RNG.uniform(1.1, 2.5)
                rk = self.slab(s, s * RNG.uniform(0.7, 1.1), RNG.uniform(0.8, 1.5),
                               rock if RNG.random() < 0.5 else rock2, x, yy + RNG.uniform(-0.3, 0.3), zz, hpr=(RNG.uniform(0, 45), 0, 0))
                if esstex:
                    rk.setTexture(esstex)
        for k in range(46):
            for yy in (38.6, 49.6):
                if RNG.random() < 0.22:
                    continue
                x, y = OX - 32.0 + k * 1.45 + RNG.uniform(-0.5, 0.5), yy + RNG.uniform(-0.7, 0.7)
                s = RNG.uniform(1.2, 2.6)
                rk = self.slab(s, s * RNG.uniform(0.7, 1.1), RNG.uniform(1.4, 2.4),
                               rock if RNG.random() < 0.5 else rock2, x, y, self.seabed_z(y) - 0.3, hpr=(RNG.uniform(0, 45), 0, 0))
                if esstex:
                    rk.setTexture(esstex)
        if find_file("ship.png"):
            cm = CardMaker("ship_card")
            cm.setFrame(-15.0, 15.0, 0.0, 13.0)
            sh = self.statics.attachNewNode(cm.generate())
            sh.setPos(450.0, 67.0, -0.5)
            sh.setTwoSided(True)
            self.tex_image(sh, 4.0, 4.0, "ship.png")
            sh.setTexScale(TextureStage.getDefault(), 1.0, 1.0)
            sh.setTransparency(TransparencyAttrib.MBinary)
        else:
            hull = (0.13, 0.16, 0.22, 1)
            self.slab(15.0, 2.2, 1.6, hull, 450.0, 67.0, -0.3)
            self.slab(4.0, 1.6, 1.8, hull, 447.0, 67.0, 1.3)
            self.slab(0.25, 0.25, 4.5, hull, 453.0, 67.0, 1.3)

    def pixel_text(self, text, cx, y, cz, color):
        digits = {"1": ("010", "110", "010", "010", "111"), "9": ("111", "101", "111", "001", "111"),
                  "2": ("111", "001", "111", "100", "111"), "5": ("111", "100", "111", "001", "111")}
        cell = 0.17
        x = cx - (len(text) * 4 - 1) * cell / 2.0
        for ch in text:
            for r, row in enumerate(digits[ch]):
                for c, bit in enumerate(row):
                    if bit == "1":
                        self.slab(cell * 0.9, 0.05, cell * 0.9, color, x + c * cell, y, cz + (4 - r) * cell)
            x += 4 * cell

    def build_beach_props(self):
        for i in range(int(LEN // 28)):
            x, y = -HX + 14 + i * 28, -23.5
            if abs(x - 120.0) < 18.0 or abs(x + 160.0) < 18.0:
                continue
            if i % 2 == 0:
                self.make_palm(x, y, 1.0)

    def make_palm(self, x, y, z, h=8.0):
        if find_file("palm.png"):
            self.make_billboard("palm.png", h * 0.66, h, x, y, z)
            return
        trunk, green = (0.45, 0.33, 0.20, 1), (0.16, 0.45, 0.20, 1)
        self.slab(0.30, 0.30, 1.1, (0.95, 0.95, 0.95, 1), x, y, z)
        for k in range(4):
            self.slab(0.27, 0.27, 1.1, trunk, x + (k + 1) * 0.16, y, z + 1.05 + k * 1.05)
        top_x, top_z = x + 0.8, z + 5.25
        for a in range(6):
            ang = a * 60.0
            frond = self.slab(3.4, 0.5, 0.08, green, top_x, y, top_z)
            frond.setHpr(ang, -28, 0)
            frond.setPos(top_x + 1.2 * math.cos(math.radians(ang)), y + 1.2 * math.sin(math.radians(ang)), top_z + 0.2)

    def build_promenade_props(self):
        pass

    BLDG_TEXTURES = {
        "wall":    ("bldg_wall.png",    1.0),
        "trim":    ("bldg_trim.png",    1.5),
        "door":    ("bldg_door.png",    2.0),
        "glass":   ("bldg_glass.png",   1.5),
        "shutter": ("bldg_shutter.png", 4.0),
        "rail":    ("bldg_rail.png",    2.0),
    }

    def _get_bldg_tex(self, kind):
        cache = getattr(self, "_bldg_tex_cache", None)
        if cache is None:
            cache = self._bldg_tex_cache = {}
        if kind in cache:
            return cache[kind]
        fname, _ = self.BLDG_TEXTURES.get(kind, ("bldg_%s.png" % kind, 1.5))
        tex = None
        p = find_file(fname)
        if p:
            tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
            tex.setWrapU(Texture.WMRepeat)
            tex.setWrapV(Texture.WMRepeat)
            tex.setMinfilter(Texture.FTLinear)
            tex.setMagfilter(Texture.FTLinear)
        else:
            rng = random.Random(hash("bldg_" + kind) & 0xFFFF)
            N = 128
            img = PNMImage(N, N)
            for yy in range(N):
                for xx in range(N):
                    if kind == "brick":
                        row = yy // 16
                        off = (row % 2) * 16
                        mortar = (yy % 16 in (0, 1)) or ((xx + off) % 32 in (0, 1))
                        tone = 0.82 + 0.16 * (((row * 7 + (xx + off) // 32) % 5) / 4.0)
                        v = 0.56 if mortar else (tone + rng.uniform(-0.04, 0.04))
                    elif kind == "wall":
                        d = rng.uniform(-0.045, 0.035)
                        v = 0.94 + d - 0.05 * math.sin(yy * math.tau / N)
                    elif kind == "trim":
                        seam = -0.09 if (yy % 32 == 0 or xx % 32 == 0) else 0.0
                        v = 0.96 + rng.uniform(-0.025, 0.025) + seam
                    elif kind == "door":
                        grain = 0.04 * math.sin(xx * 0.65) + rng.uniform(-0.025, 0.025)
                        panel = -0.10 if (xx in (8, 119) or yy in (8, 60, 66, 119)) else 0.0
                        v = 0.92 + grain + panel
                    elif kind == "shutter":
                        slat = -0.18 if (yy % 6 == 0) else 0.03
                        v = 0.94 + slat
                    elif kind == "glass":
                        pane = -0.06 if (xx in (0, 127) or yy in (0, 127)) else 0.0
                        blinds = -0.10 if (yy < 48 and yy % 6 == 0) else 0.0
                        v = 0.94 - 0.12 * (yy / 127.0) + pane + blinds
                    else:
                        v = 0.94 + rng.uniform(-0.02, 0.02)
                    v = min(max(v, 0.0), 1.0)
                    img.setXel(xx, yy, v, v, v)
            tex = Texture("proc_bldg_" + kind)
            tex.load(img)
            tex.setWrapU(Texture.WMRepeat)
            tex.setWrapV(Texture.WMRepeat)
            tex.setMinfilter(Texture.FTLinear)
            tex.setMagfilter(Texture.FTLinear)
            tex.setAnisotropicDegree(1)
        cache[kind] = tex
        return tex

    def _lib_tex(self, name):
        cache = self.__dict__.setdefault("_lib_tex_cache", {})
        if name in cache:
            return cache[name]
        tex = None
        p = find_file(name)
        if p:
            try:
                tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
                tex.setWrapU(Texture.WMRepeat)
                tex.setWrapV(Texture.WMRepeat)
                tex.setMinfilter(Texture.FTLinearMipmapLinear if BLDG_TEX_MIPMAPS else Texture.FTLinear)
                tex.setMagfilter(Texture.FTLinear)
                tex.setAnisotropicDegree(1)
            except Exception as e:
                print("texture failed:", name, e)
                tex = None
        cache[name] = tex
        return tex

    def _pick_lib(self, cat, rng):
        names = list(BLDG_TEX_LIBRARY[cat])
        rng.shuffle(names)
        for nm in names:
            t = self._lib_tex(nm)
            if t is not None:
                return t
        return None

    def _apply_bldg_mats(self, groups):
        root = groups["wall"].getParent()
        seed = int(abs(root.getX()) * 131.0 + abs(root.getY()) * 17.0 + abs(root.getZ()) * 7.0 + 3.0)
        rng = random.Random(seed)
        arch = root.getTag("arch") or ""
        style = root.getTag("mat_style")
        if style not in ("brick", "plaster"):
            style = "brick" if ((arch == "med_villa" and rng.random() < 0.45) or rng.random() < 0.25) else "plaster"
        plan = {"wall": style, "trim": "plaster", "door": "wood", "shutter": "wood", "rail": "metal", "glass": "glass"}
        for kind, grp in groups.items():
            if grp is None or kind not in plan:
                continue
            cat = plan[kind]
            tex = self._pick_lib(cat, rng)
            if tex is not None:
                grp.setTexture(tex)
                sc_lo, sc_hi = BLDG_TEX_SCALE[cat]
                sc = rng.uniform(sc_lo, sc_hi)
                grp.setTexScale(TextureStage.getDefault(), sc, sc)
                if kind in ("wall", "trim"):
                    grp.setColorScale(BLDG_TEX_GAIN, BLDG_TEX_GAIN, BLDG_TEX_GAIN, 1.0)
            else:
                legacy_key = "brick" if (kind == "wall" and style == "brick") else kind
                legacy = self._get_bldg_tex(legacy_key)
                if legacy is not None:
                    grp.setTexture(legacy)
                    _, lsc = self.BLDG_TEXTURES.get(kind, ("", 1.0))
                    if lsc != 1.0:
                        grp.setTexScale(TextureStage.getDefault(), lsc, lsc)
                if kind == "wall":
                    tint = rng.choice(BLDG_FALLBACK_TINTS[style])
                    grp.setColorScale(tint[0], tint[1], tint[2], 1.0)

    def _make_bldg_groups(self, root):
        return {k: root.attachNewNode("bg_" + k) for k in ("wall", "trim", "door", "glass", "shutter", "rail", "lit")}

    def _glass_group(self, groups, kind):
        return groups["glass"]

    def _add_base_detail(self, root, groups, w, d, trim_c, wall_c=None, gf_h=None,
                         plinth=True, exts=((1.8, CONTACT_SHADOW_ALPHA[0]), (0.65, CONTACT_SHADOW_ALPHA[1]))):
        def _part(pw, pd, ph, col, lx, ly, lz):
            b = make_box(pw, pd, ph, col)
            b.reparentTo(groups["trim"])
            b.setPos(lx, ly, lz)

        def _dk(c, k):
            return (c[0] * k, c[1] * k, c[2] * k, 1.0)
        fy = d * 0.5
        if plinth:
            _part(w + 0.08, d + 0.08, 0.45, _dk(trim_c, 0.62), 0.0, 0.0, 0.0)
            _part(w + 0.10, d + 0.10, 0.10, _dk(trim_c, 0.85), 0.0, 0.0, 0.45)
        if wall_c is not None and gf_h:
            gf_c = (wall_c[0] * 0.80 + 0.02, wall_c[1] * 0.78, wall_c[2] * 0.76, 1.0)
            _part(w, 0.03, gf_h - 0.55, gf_c, 0.0, fy + 0.015, 0.55)
        if exts and max(al for _e, al in exts) > 0.0:
            sh = root.attachNewNode("bldg_contact_shadow")
            for ext, al in exts:
                sb = make_box_open(w + ext, d + ext, 0.02, (0.03, 0.03, 0.04, al), _SKIP_ALL_BUT_TOP)
                sb.reparentTo(sh)
                sb.setPos(0.0, 0.0, 0.03)
            sh.setTransparency(TransparencyAttrib.MAlpha)
            sh.setDepthOffset(2)
            sh.setDepthWrite(False)
            sh.setLightOff()

    def _make_window_3d(self, parent, ww, wh, style, lx, ly, lz, trim_c, glass_c, accent_c, lit=False, facing_y=1.0, groups=None, detail=True):
        g_glass = groups["glass"] if groups else parent
        g_trim = groups["trim"] if groups else parent
        g_shut = groups["shutter"] if (groups and style == "shutter") else g_trim
        g_rail = groups["rail"] if groups else parent

        def _p(grp, pw, pd, ph, col, px, py, pz, quad=False):
            if quad:
                _front = (0, 1, 0) if s > 0 else (0, -1, 0)
                _sk = [n for n in ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0), (-1, 0, 0), (1, 0, 0)) if n != _front]
            else:
                _sk = [(0, -1, 0) if s > 0 else (0, 1, 0)]
                if grp is g_rail or pd <= 0.13:
                    _sk.append((0, 0, -1))
            b = make_box_open(pw, pd, ph, col, _sk)
            b.reparentTo(grp)
            b.setPos(px, py, pz)
            return b

        s = 1.0 if facing_y >= 0.0 else -1.0
        use_alpha = bool(groups) and GLASS_WINDOWS_TRANSPARENT
        if use_alpha:
            g_ga = self._glass_group(groups, "window")
            back_c = (0.18, 0.17, 0.14, 1.0) if lit else (0.045, 0.055, 0.065, 1.0)
            _p(g_trim, ww - 0.03, 0.02, wh - 0.03, back_c, lx, ly + s * 0.005, lz + 0.015, quad=True)
            gl_col = (GLASS_TINT[0], GLASS_TINT[1], GLASS_TINT[2], GLASS_ALPHA["window"])
            _p(g_ga, ww - 0.03, 0.02, wh - 0.03, gl_col, lx, ly + s * 0.04, lz + 0.015, quad=True)
        else:
            gl_col = (GLASS_TINT[0] * 0.9, GLASS_TINT[1] * 0.9, GLASS_TINT[2] * 0.9, 1.0)
            _p(g_glass, ww - 0.03, 0.06, wh - 0.03, gl_col, lx, ly + s * 0.02, lz + 0.015)
            if lit and groups and "lit" in groups:
                warm_t = ((0.96, 0.80, 0.46, 1.0), (0.88, 0.86, 0.72, 1.0), (0.64, 0.78, 0.95, 1.0))[int(abs(lx * 7 + lz * 3)) % 3]
                _p(groups["lit"], ww - 0.12, 0.02, wh - 0.12, warm_t, lx, ly + s * 0.048, lz + 0.06, quad=True)
        _p(g_trim, ww + 0.46, 0.34, 0.16, trim_c, lx, ly + s * 0.15, lz - 0.14)
        _p(g_trim, ww + 0.34, 0.26, 0.16, trim_c, lx, ly + s * 0.09, lz + wh)
        if detail:
            _fr = (trim_c[0] * 0.55, trim_c[1] * 0.55, trim_c[2] * 0.58, 1.0)
            _p(g_trim, 0.07, 0.12, wh, _fr, lx - ww * 0.5 + 0.035, ly + s * 0.06, lz)
            _p(g_trim, 0.07, 0.12, wh, _fr, lx + ww * 0.5 - 0.035, ly + s * 0.06, lz)
            _p(g_trim, ww, 0.12, 0.07, _fr, lx, ly + s * 0.06, lz)
            _p(g_trim, ww, 0.12, 0.07, _fr, lx, ly + s * 0.06, lz + wh - 0.07)
            _sh = (0.05, 0.07, 0.10, 1.0)
            _p(g_rail, ww - 0.14, 0.07, min(0.18, wh * 0.14), _sh, lx, ly + s * 0.035, lz + wh - 0.07 - min(0.18, wh * 0.14))
            _p(g_rail, 0.09, 0.07, wh - 0.14, _sh, lx - ww * 0.5 + 0.115, ly + s * 0.035, lz + 0.07)
            if use_alpha:
                _p(g_ga, ww - 0.14, 0.02, wh * 0.38, (0.55, 0.62, 0.68, 0.06), lx + 0.02, ly + s * 0.05, lz + 0.07, quad=True)
            elif not lit:
                _lo = (gl_col[0] * 0.6 + 0.30 * 0.4, gl_col[1] * 0.6 + 0.48 * 0.4, gl_col[2] * 0.6 + 0.62 * 0.4, 1.0)
                _p(g_glass, ww - 0.14, 0.065, wh * 0.38, _lo, lx + 0.02, ly + s * 0.0275, lz + 0.07)
                _rf = (min(1.0, gl_col[0] * 1.9), min(1.0, gl_col[1] * 1.9), min(1.0, gl_col[2] * 1.9), 1.0)
                _p(g_glass, ww * 0.55, 0.07, wh * 0.10, _rf, lx + ww * 0.12, ly + s * 0.045, lz + wh * 0.58)
        jamb_w = 0.24 if style == "shutter" else 0.13
        jamb_c = accent_c if style == "shutter" else trim_c
        jamb_grp = g_shut if style == "shutter" else g_trim
        _p(jamb_grp, jamb_w, 0.16, wh + 0.06, jamb_c, lx - ww * 0.5 - jamb_w * 0.45, ly + s * 0.05, lz)
        _p(jamb_grp, jamb_w, 0.16, wh + 0.06, jamb_c, lx + ww * 0.5 + jamb_w * 0.45, ly + s * 0.05, lz)
        mull_c = (0.20, 0.22, 0.25, 1.0)
        if ww < 1.15 and wh >= 1.0 and style != "shutter":
            _p(g_rail, ww, 0.09, 0.05, mull_c, lx, ly + s * 0.04, lz + wh * 0.62)
        if ww >= 1.75:
            for mx in (-ww * 0.22, ww * 0.22):
                _p(g_rail, 0.06, 0.10, wh, mull_c, lx + mx, ly + s * 0.04, lz)
            _p(g_rail, ww, 0.09, 0.06, mull_c, lx, ly + s * 0.04, lz + wh * 0.55)
        elif ww >= 1.15:
            _p(g_rail, 0.06, 0.10, wh, mull_c, lx, ly + s * 0.04, lz)
            if wh >= 1.55:
                _p(g_rail, ww, 0.09, 0.06, mull_c, lx, ly + s * 0.04, lz + wh * 0.52)

    def _make_door_3d(self, parent, dw, dh, lx, ly, lz, frame_c, door_c, canopy_c=None, facing_y=1.0, double=True, groups=None):
        g_door = groups["door"] if groups else parent
        g_trim = groups["trim"] if groups else parent
        g_rail = groups["rail"] if groups else parent

        def _p(grp, pw, pd, ph, col, px, py, pz):
            b = make_box(pw, pd, ph, col)
            b.reparentTo(grp)
            b.setPos(px, py, pz)
            return b

        s = 1.0 if facing_y >= 0.0 else -1.0
        _p(g_trim, dw + 0.50, 0.65, 0.14, frame_c, lx, ly + s * 0.24, lz)
        _p(g_door, dw, 0.08, dh, door_c, lx, ly + s * 0.02, lz + 0.14)
        _p(g_trim, 0.14, 0.18, dh + 0.10, frame_c, lx - dw * 0.5 - 0.06, ly + s * 0.06, lz + 0.14)
        _p(g_trim, 0.14, 0.18, dh + 0.10, frame_c, lx + dw * 0.5 + 0.06, ly + s * 0.06, lz + 0.14)
        _p(g_trim, dw + 0.30, 0.22, 0.16, frame_c, lx, ly + s * 0.07, lz + 0.14 + dh)
        if double:
            _p(g_rail, 0.07, 0.11, dh, frame_c, lx, ly + s * 0.05, lz + 0.14)
            for hx_off in (-0.12, 0.12):
                _p(g_rail, 0.05, 0.08, 0.28, (0.85, 0.82, 0.72, 1.0), lx + hx_off, ly + s * 0.08, lz + 1.05)
        else:
            _p(g_rail, 0.06, 0.08, 0.18, (0.85, 0.82, 0.72, 1.0), lx + dw * 0.34, ly + s * 0.08, lz + 1.05)
        if canopy_c is not None:
            _p(g_trim, dw + 0.85, 1.25, 0.18, canopy_c, lx, ly + s * 0.60, lz + dh + 0.28)

    def _make_balcony_3d(self, parent, bw, bd, style, lx, ly, lz, slab_c, rail_c, glass_c, facing_y=1.0, groups=None):
        g_trim = groups["trim"] if groups else parent
        g_rail = groups["rail"] if groups else parent
        g_glass = groups["glass"] if groups else parent

        def _p(grp, pw, pd, ph, col, px, py, pz, alpha=False, lite=False):
            b = make_box_open(pw, pd, ph, col, ((0, 0, 1), (0, 0, -1))) if lite else make_box(pw, pd, ph, col)
            if alpha:
                b.setTransparency(TransparencyAttrib.MAlpha)
            b.reparentTo(grp)
            b.setPos(px, py, pz)
            return b

        s = 1.0 if facing_y >= 0.0 else -1.0
        cy, fy_out = ly + s * (bd * 0.5 - 0.06), ly + s * (bd - 0.10)
        _p(g_trim, bw, bd, 0.24, slab_c, lx, cy, lz - 0.12)
        _p(g_trim, bw + 0.08, 0.10, 0.26, slab_c, lx, ly + s * (bd - 0.05), lz - 0.18)
        _ds = (slab_c[0] * 0.68, slab_c[1] * 0.68, slab_c[2] * 0.68, 1.0)
        _p(g_rail, bw + 0.10, 0.03, 0.45, _ds, lx, ly + s * 0.015, lz - 0.58)
        z_top, rh = lz + 0.12, 0.96
        if style == "stone":
            for _cx in (-bw * 0.32, bw * 0.32):
                _p(g_trim, 0.18, bd * 0.7, 0.26, slab_c, lx + _cx, ly + s * (bd * 0.35 - 0.04), lz - 0.36)
            kh = 0.28
            _p(g_trim, bw, 0.14, kh, slab_c, lx, fy_out, z_top)
            _p(g_trim, 0.14, bd - 0.08, kh, slab_c, lx - bw * 0.5 + 0.07, cy, z_top)
            _p(g_trim, 0.14, bd - 0.08, kh, slab_c, lx + bw * 0.5 - 0.07, cy, z_top)
            n_bal = 3
            for bi in range(n_bal + 1):
                _p(g_trim, 0.09, 0.09, rh - kh, slab_c, lx - bw * 0.5 + 0.10 + (bw - 0.20) * bi / n_bal, fy_out, z_top + kh, lite=True)
            n_sd = max(1, int(bd / 0.30))
            for si in range(1, n_sd + 1):
                sy_b = ly + s * ((bd - 0.10) * si / (n_sd + 1))
                _p(g_trim, 0.09, 0.09, rh - kh, slab_c, lx - bw * 0.5 + 0.07, sy_b, z_top + kh, lite=True)
                _p(g_trim, 0.09, 0.09, rh - kh, slab_c, lx + bw * 0.5 - 0.07, sy_b, z_top + kh, lite=True)
            _p(g_rail, bw + 0.08, 0.20, 0.08, rail_c, lx, fy_out, z_top + rh)
            _p(g_rail, 0.16, bd, 0.08, rail_c, lx - bw * 0.5 + 0.04, cy, z_top + rh)
            _p(g_rail, 0.16, bd, 0.08, rail_c, lx + bw * 0.5 - 0.04, cy, z_top + rh)
        elif style == "glass":
            gc = (GLASS_TINT[0], GLASS_TINT[1], GLASS_TINT[2], GLASS_ALPHA["balcony"])
            g_ga = self._glass_group(groups, "balcony") if groups else g_glass
            _p(g_ga, bw - 0.08, 0.06, rh - 0.02, gc, lx, fy_out, z_top - 0.02, alpha=True)
            _p(g_ga, 0.05, bd - 0.10, rh - 0.02, gc, lx - bw * 0.5 + 0.04, cy, z_top - 0.02, alpha=True)
            _p(g_ga, 0.05, bd - 0.10, rh - 0.02, gc, lx + bw * 0.5 - 0.04, cy, z_top - 0.02, alpha=True)
            _p(g_rail, bw, 0.09, 0.06, rail_c, lx, fy_out, z_top + rh - 0.06)
            _p(g_rail, 0.08, bd, 0.06, rail_c, lx - bw * 0.5 + 0.04, cy, z_top + rh - 0.06)
            _p(g_rail, 0.08, bd, 0.06, rail_c, lx + bw * 0.5 - 0.04, cy, z_top + rh - 0.06)
            n_post = max(2, int(bw / 1.6))
            for px in [-bw * 0.48 + bw * 0.96 * k / n_post for k in range(n_post + 1)]:
                _p(g_rail, 0.07, 0.07, rh, rail_c, lx + px, fy_out, z_top)
        else:
            _p(g_rail, bw, 0.10, 0.08, rail_c, lx, fy_out, z_top + rh - 0.08)
            _p(g_rail, bw, 0.08, 0.07, rail_c, lx, fy_out, z_top + 0.06)
            _p(g_rail, 0.07, bd, 0.06, rail_c, lx - bw * 0.5 + 0.04, cy, z_top + rh - 0.06)
            _p(g_rail, 0.07, bd, 0.06, rail_c, lx + bw * 0.5 - 0.04, cy, z_top + rh - 0.06)
            n_bars = 2
            for bi in range(n_bars + 1):
                _p(g_rail, 0.055, 0.055, rh - 0.04, rail_c, lx - bw * 0.48 + (bw * 0.96) * bi / n_bars, fy_out, z_top, lite=True)
            for si in range(1, max(2, int(bd / 0.30))):
                sy_p = ly + s * (bd * si / max(2, int(bd / 0.30)) - 0.08)
                _p(g_rail, 0.055, 0.055, rh - 0.04, rail_c, lx - bw * 0.48, sy_p, z_top, lite=True)
                _p(g_rail, 0.055, 0.055, rh - 0.04, rail_c, lx + bw * 0.48, sy_p, z_top, lite=True)

    def _build_real_building(self, rng, w, d, floors, arch_type, pal, cx, cy, z0=1.0, rot_h=0.0):
        wall_c, trim_c, glass_c, accent_c = pal
        gf_h = rng.uniform(3.7, 4.3) if arch_type in ("modern_glass", "med_villa", "hotel") else rng.uniform(3.4, 3.9)
        fl_h = rng.uniform(3.05, 3.45)
        h = gf_h + max(1, floors - 1) * fl_h
        b_root = self.statics.attachNewNode("bldg_3d")
        b_root.setPos(cx, cy, z0)
        if rot_h:
            b_root.setH(rot_h)
        b_root.setTag("bldg_size", "%.2f,%.2f,%.2f" % (w, d, h))
        b_root.setTag("arch", arch_type)
        b_root.setTag("wall_rgb", "%.2f,%.2f,%.2f" % tuple(wall_c[:3]))

        groups = self._make_bldg_groups(b_root)

        def _part(grp, pw, pd, ph, col, lx, ly, lz):
            box = make_box(pw, pd, ph, col)
            box.reparentTo(grp)
            box.setPos(lx, ly, lz)
            return box

        parapet_c = (max(0.0, wall_c[0] - 0.10), max(0.0, wall_c[1] - 0.10), max(0.0, wall_c[2] - 0.10), 1.0)
        rail_c, door_c = (0.20, 0.22, 0.26, 1.0), (0.32, 0.22, 0.15, 1.0) if arch_type == "med_villa" else (0.16, 0.19, 0.24, 1.0)
        fy = d * 0.5

        if arch_type in ("modern_glass", "hotel") and floors >= 5 and w >= 12.0:
            _part(groups["wall"], w, d, gf_h, wall_c, 0.0, 0.0, 0.0)
            uw, ud = w * 0.88, d * 0.88
            _part(groups["wall"], uw, ud, h - gf_h, wall_c, 0.0, -d * 0.04, gf_h)
            upper_fy = ud * 0.5 - d * 0.04
            _part(groups["trim"], w + 0.30, d + 0.30, 0.26, trim_c, 0.0, 0.0, gf_h)
        else:
            _part(groups["wall"], w, d, h, wall_c, 0.0, 0.0, 0.0)
            uw, ud, upper_fy = w, d, fy
            _part(groups["trim"], w + 0.22, d + 0.22, 0.26, trim_c, 0.0, 0.0, gf_h)

        def _dk(c, k):
            return (c[0] * k, c[1] * k, c[2] * k, 1.0)
        gf_c = (wall_c[0] * 0.80 + 0.02, wall_c[1] * 0.78, wall_c[2] * 0.76, 1.0)
        _part(groups["trim"], w + 0.08, d + 0.08, 0.45, _dk(trim_c, 0.62), 0.0, 0.0, 0.0)
        _part(groups["trim"], w + 0.10, d + 0.10, 0.10, _dk(trim_c, 0.85), 0.0, 0.0, 0.45)
        _part(groups["trim"], w, 0.03, gf_h - 0.55, gf_c, 0.0, fy + 0.015, 0.55)

        if arch_type == "med_villa":
            n_bays = max(3, int(w // 3.4))
            bw_bay = (w - 0.8) / n_bays
            for bi in range(n_bays + 1):
                _part(groups["trim"], 0.42, 0.55, gf_h, trim_c, -w * 0.5 + 0.4 + bi * bw_bay, fy + 0.22, 0.0)
            _part(groups["trim"], w + 0.20, 0.72, 0.32, trim_c, 0.0, fy + 0.28, gf_h - 0.28)
            self._make_door_3d(b_root, min(2.2, w * 0.20), 2.55, 0.0, fy, 0.0, trim_c, door_c, accent_c, groups=groups)
            for bi in range(n_bays):
                wx = -w * 0.5 + 0.4 + (bi + 0.5) * bw_bay
                if abs(wx) > 1.6:
                    self._make_window_3d(b_root, min(2.0, bw_bay * 0.64), 2.10, "plain", wx, fy, 0.65, trim_c, glass_c, accent_c, lit=True, groups=groups)
        else:
            dw = min(2.50, max(1.50, w * 0.18))
            door_x = 0.0 if arch_type == "hotel" else rng.choice((-w * 0.26, 0.0, w * 0.26))
            if abs(door_x) > w * 0.36:
                door_x = 0.0
            self._make_door_3d(b_root, dw, 2.55, door_x, fy, 0.0, trim_c, door_c, accent_c, double=True, groups=groups)
            n_shop = max(2, int((w - 1.2) // 3.4))
            sp_w = (w - 1.2) / n_shop
            for si in range(n_shop):
                sx = -w * 0.5 + 0.6 + (si + 0.5) * sp_w
                if abs(sx - door_x) > dw * 0.82:
                    self._make_window_3d(b_root, min(2.35, sp_w * 0.68), 2.25, "wide", sx, fy, 0.50, trim_c, glass_c, accent_c, lit=(rng.random() < 0.35), groups=groups)
            for pi in range(n_shop + 1):
                _part(groups["trim"], 0.30, 0.24, gf_h, trim_c, -w * 0.5 + 0.45 + pi * ((w - 0.9) / n_shop), fy + 0.08, 0.0)

        balc_style = {"modern_glass": "glass", "hotel": "glass", "med_villa": "stone"}.get(arch_type, rng.choice(("iron", "stone", "glass")))
        cols = max(2, int((uw - 1.2) // 3.0))
        col_sp = (uw - 1.2) / cols
        stair_col = cols - 1 if (arch_type == "stepped_corner" and cols >= 3) else -1

        for f in range(1, floors):
            fz = gf_h + (f - 1) * fl_h
            if f >= 1:
                _part(groups["trim"], uw + 0.24, ud + 0.24, 0.16, trim_c, 0.0, -d * 0.04 if uw < w else 0.0, fz - 0.04)
            if arch_type == "hotel" and f % 2 == 1:
                self._make_balcony_3d(b_root, uw - 0.6, 1.35, "glass", 0.0, upper_fy, fz, trim_c, rail_c, glass_c, groups=groups)
            for c in range(cols):
                wx = -uw * 0.5 + 0.6 + (c + 0.5) * col_sp
                if c == stair_col:
                    self._make_window_3d(b_root, 0.78, min(2.20, fl_h * 0.72), "narrow", wx, upper_fy, fz + 0.45, trim_c, glass_c, accent_c, lit=True, groups=groups, detail=(f <= 1))
                    continue
                has_balc = (f % 2 == 1) if arch_type == "hotel" else (((c + f) % 2 == 0) if arch_type == "modern_glass" else ((c == cols // 2) if arch_type == "med_villa" else (((c + f) % 2 == 1) and cols >= 3)))
                if has_balc:
                    b_door_w = min(1.35, col_sp * 0.50)
                    self._make_window_3d(b_root, b_door_w, min(2.25, fl_h * 0.74), "french", wx, upper_fy, fz + 0.12, trim_c, glass_c, accent_c, lit=(rng.random() < 0.22), groups=groups, detail=(f <= 1))
                    if arch_type != "hotel":
                        self._make_balcony_3d(b_root, min(col_sp * 0.92, b_door_w + rng.uniform(0.75, 1.35)), rng.uniform(1.05, 1.45), balc_style, wx, upper_fy, fz, trim_c, rail_c, glass_c, groups=groups)
                else:
                    is_wide = (col_sp > 3.1 and c % 2 == 0)
                    ww, wh = min(col_sp * 0.68, 2.05 if is_wide else 1.35), (1.48 if is_wide else 1.58)
                    self._make_window_3d(b_root, ww, wh, "shutter" if arch_type == "med_villa" else "plain", wx, upper_fy, fz + 0.75, trim_c, glass_c, accent_c, lit=(rng.random() < 0.25), groups=groups, detail=(f <= 1))
                    if rng.random() < 0.46:
                        ax_p = wx + ww * 0.36
                        _part(groups["trim"], 0.62, 0.34, 0.42, (0.88, 0.89, 0.90, 1.0), ax_p, upper_fy + 0.17, fz + 0.22)
                        _part(groups["rail"], 0.34, 0.04, 0.30, (0.16, 0.18, 0.20, 1.0), ax_p - 0.08, upper_fy + 0.35, fz + 0.28)
            if ud >= 6.5:
                for side_s in (-1.0, 1.0):
                    sx_wall = side_s * (uw * 0.5)
                    for wy_s in (-ud * 0.18, ud * 0.18):
                        _part(groups["glass"], 0.08, 1.25, 1.45, glass_c, sx_wall + side_s * 0.03, wy_s, fz + 0.72)
                        _part(groups["trim"], 0.22, 1.45, 0.12, trim_c, sx_wall + side_s * 0.08, wy_s, fz + 0.62)
                        _part(groups["trim"], 0.20, 1.42, 0.12, trim_c, sx_wall + side_s * 0.06, wy_s, fz + 2.17)

        _pil_h = h - gf_h
        for _sx in (-1.0, 1.0):
            _part(groups["trim"], 0.40, 0.16, _pil_h, trim_c, _sx * (uw * 0.5 - 0.20), upper_fy + 0.03, gf_h)
        if col_sp >= 2.6:
            for _c in range(cols - 1):
                _px = -uw * 0.5 + 0.6 + (_c + 1) * col_sp
                _part(groups["trim"], 0.16, 0.10, _pil_h, trim_c, _px, upper_fy + 0.0, gf_h)

        if arch_type == "stepped_corner" and w >= 11.0 and ud >= 7.5:
            wing_w, wing_d, wing_h = uw * 0.36, 1.65, h - rng.uniform(0.0, fl_h)
            wing_x, wing_y = rng.choice((-1.0, 1.0)) * (uw * 0.5 - wing_w * 0.5), upper_fy + wing_d * 0.45
            _part(groups["wall"], wing_w, wing_d, wing_h, wall_c, wing_x, wing_y - wing_d * 0.5, 0.0)
            _part(groups["trim"], wing_w + 0.24, wing_d + 0.24, 0.20, trim_c, wing_x, wing_y - wing_d * 0.5, wing_h)
            for f in range(1, max(2, int(wing_h // fl_h))):
                fz_w = gf_h + (f - 1) * fl_h
                if fz_w + 2.2 < wing_h:
                    self._make_window_3d(b_root, min(1.8, wing_w * 0.58), 1.55, "wide", wing_x, wing_y, fz_w + 0.72, trim_c, glass_c, accent_c, lit=(rng.random() < 0.3), groups=groups, detail=(f <= 1))
        elif arch_type == "apt_balcony" and floors >= 4 and w >= 12.0:
            bw_bay, bd_bay = min(3.2, uw * 0.28), 0.75
            _part(groups["wall"], bw_bay, bd_bay, h - gf_h, wall_c, 0.0, upper_fy + bd_bay * 0.45, gf_h)
            _part(groups["trim"], bw_bay + 0.20, bd_bay + 0.20, 0.18, trim_c, 0.0, upper_fy + bd_bay * 0.45, h)
            for f in range(1, floors):
                self._make_window_3d(b_root, bw_bay * 0.72, 1.52, "wide", 0.0, upper_fy + bd_bay * 0.90, gf_h + (f - 1) * fl_h + 0.74, trim_c, glass_c, accent_c, lit=(rng.random() < 0.28), groups=groups, detail=(f <= 1))

        cy_top = -d * 0.04 if uw < w else 0.0
        _part(groups["trim"], uw + 0.42, ud + 0.42, 0.26, trim_c, 0.0, cy_top, h)
        _part(groups["wall"], uw + 0.16, 0.24, 0.68, parapet_c, 0.0, cy_top + ud * 0.5 - 0.06, h + 0.26)
        _part(groups["wall"], uw + 0.16, 0.24, 0.68, parapet_c, 0.0, cy_top - ud * 0.5 + 0.06, h + 0.26)
        _part(groups["wall"], 0.24, ud - 0.16, 0.68, parapet_c, -uw * 0.5 + 0.06, cy_top, h + 0.26)
        _part(groups["wall"], 0.24, ud - 0.16, 0.68, parapet_c,  uw * 0.5 - 0.06, cy_top, h + 0.26)
        if floors >= 4 or arch_type in ("modern_glass", "hotel"):
            pw2, pd2, ph2 = uw * rng.uniform(0.34, 0.52), ud * rng.uniform(0.36, 0.52), rng.uniform(2.3, 3.4)
            _part(groups["wall"], pw2, pd2, ph2, wall_c, rng.uniform(-uw * 0.12, uw * 0.12), cy_top, h + 0.26)
            _part(groups["trim"], pw2 + 0.28, pd2 + 0.28, 0.20, trim_c, 0.0, cy_top, h + 0.26 + ph2)
        if arch_type == "med_villa":
            for px_p in range(-int(uw * 0.35), int(uw * 0.35) + 1, 2):
                _part(groups["rail"], 0.16, ud * 0.70, 0.14, accent_c, float(px_p), cy_top, h + 1.1)
        if rng.random() < 0.75:
            _part(groups["rail"], 1.15, 0.95, 0.88, (0.68, 0.70, 0.72, 1.0), rng.uniform(-uw * 0.25, uw * 0.25), cy_top - ud * 0.12, h + 0.26)

        self._apply_bldg_mats(groups)
        return b_root

    def _build_hillside_house(self, rng, w, d, fl_cnt, wall_c, trim_c, cx, cy, z0, parent):
        det = FAVELA_DETAIL
        fl_cnt = max(2, min(4, fl_cnt))
        fl_h = rng.uniform(2.9, 3.3)
        h = fl_cnt * fl_h
        hr = parent.attachNewNode("fav_house")
        hr.setPos(cx, cy, z0)
        hr.setTag("arch", "fav")
        hr.setTag("mat_style", "brick" if rng.random() < 0.38 else "plaster")
        hr.setTag("wall_rgb", "%.2f,%.2f,%.2f" % tuple(wall_c[:3]))
        groups = self._make_bldg_groups(hr)
        iron = rng.random() < 0.6
        glass_c = (0.12, 0.17, 0.24, 1.0)
        door_c = (0.22, 0.25, 0.28, 1.0) if iron else (0.30, 0.20, 0.13, 1.0)
        rail_c = (0.20, 0.22, 0.25, 1.0)
        fy = d * 0.5
        gW, gT, gD, gR, gS = groups["wall"], groups["trim"], groups["door"], groups["rail"], groups["shutter"]

        def _p(grp, pw, pd, ph, col, px, py, pz):
            b = make_box(pw, pd, ph, col)
            b.reparentTo(grp)
            b.setPos(px, py, pz)
            return b

        wall2 = (min(1.0, wall_c[0] * rng.uniform(0.88, 1.06)), min(1.0, wall_c[1] * rng.uniform(0.88, 1.06)), min(1.0, wall_c[2] * rng.uniform(0.88, 1.06)), 1.0)
        step_back = fl_cnt >= 3 and rng.random() < 0.5
        if step_back:
            tw, td, dx = w * rng.uniform(0.62, 0.8), d * rng.uniform(0.7, 0.9), rng.choice((-1, 1)) * w * 0.12
            _p(gW, w, d, h - fl_h, wall_c, 0.0, 0.0, 0.0)
            _p(gW, tw, td, fl_h, wall2, dx, -(d - td) * 0.2, h - fl_h)
            top_z, roof_w, roof_d, roof_x, roof_y = h, tw, td, dx, -(d - td) * 0.2
        else:
            _p(gW, w, d, h, wall_c, 0.0, 0.0, 0.0)
            top_z, roof_w, roof_d, roof_x, roof_y = h, w, d, 0.0, 0.0
        self._add_base_detail(hr, groups, w, d, trim_c, wall_c=wall_c, gf_h=fl_h, exts=())

        dxp = -w * rng.uniform(0.18, 0.30)
        self._make_door_3d(hr, 1.1, 2.2, dxp, fy, 0.0, trim_c, door_c, None, double=False, groups=groups)
        for f in range(fl_cnt):
            fz = f * fl_h
            nwin = 1 if (step_back and f == fl_cnt - 1) else 2
            for k in range(nwin):
                wx = (w * (0.22 if k == 0 else -0.12)) if f == 0 else (w * (-0.26 + 0.52 * k) + rng.uniform(-0.2, 0.2))
                if f == 0 and abs(wx - dxp) < 1.1:
                    continue
                style = "shutter" if rng.random() < 0.55 else "plain"
                ww, wh = rng.choice(((0.8, 1.05), (0.9, 1.15), (1.0, 1.2)))
                wz = fz + (0.95 if f else 0.85)
                b_gl = make_box_open(ww, 0.04, wh, (0.10, 0.14, 0.20, 1.0), ((0, -1, 0),))
                b_gl.reparentTo(groups["glass"]); b_gl.setPos(wx, fy + 0.02, wz)
                b_sl = make_box_open(ww + 0.22, 0.16, 0.10, trim_c, ((0, -1, 0),))
                b_sl.reparentTo(groups["trim"]); b_sl.setPos(wx, fy + 0.07, wz - 0.08)
                if det > 0 and style == "plain" and rng.random() < 0.45:
                    for gx in range(4):
                        _p(gR, 0.03, 0.04, wh + 0.1, rail_c, wx - ww / 2 + 0.1 + gx * (ww - 0.2) / 3.0, fy + 0.13, wz - 0.05)
                    for gz in range(3):
                        _p(gR, ww, 0.04, 0.03, rail_c, wx, fy + 0.14, wz + gz * wh / 2.0)
                if det > 0 and f >= 1 and rng.random() < 0.40:
                    _p(gT, 0.75, 0.32, 0.5, (0.90, 0.91, 0.92, 1.0), wx + rng.uniform(-0.2, 0.2), fy + 0.16, wz - 0.62)
                    _p(gR, 0.40, 0.05, 0.34, (0.22, 0.23, 0.25, 1.0), wx, fy + 0.34, wz - 0.54)
            if f >= 1:
                _p(gT, w + 0.10, d + 0.10, 0.14, trim_c, 0.0, 0.0, fz - 0.04)
        if fl_cnt >= 2 and rng.random() < 0.5 * max(det, 0.3):
            bwid, bz, bx = rng.uniform(1.3, 2.4), fl_h, rng.choice((-1, 1)) * w * 0.2
            _p(gT, bwid, 0.95, 0.16, trim_c, bx, fy + 0.45, bz - 0.04)
            if rng.random() < 0.5:
                for k in range(int(bwid / 0.14)):
                    _p(gR, 0.03, 0.03, 1.0, rail_c, bx - bwid / 2 + 0.07 + k * 0.14, fy + 0.90, bz + 0.12)
                _p(gR, bwid, 0.05, 0.05, rail_c, bx, fy + 0.90, bz + 1.12)
            else:
                for i2 in range(int(bwid / 0.2)):
                    for j2 in range(4):
                        if (i2 + j2) % 2 == 0:
                            _p(gT, 0.18, 0.12, 0.18, trim_c, bx - bwid / 2 + 0.1 + i2 * 0.2, fy + 0.90, bz + 0.18 + j2 * 0.22)
        if det > 0 and rng.random() < 0.32 * det:
            sx = w / 2 + 0.55
            nsteps = max(8, int(fl_h / 0.2))
            run = d * 0.8 / nsteps
            for i2 in range(nsteps):
                _p(gT, 0.9, run + 0.02, 0.2 * (i2 + 1), (0.70, 0.70, 0.68, 1.0), sx, -d * 0.4 + i2 * run, 0.0)
            _p(gT, 0.9, 1.0, 0.14, (0.70, 0.70, 0.68, 1.0), sx, d * 0.4 + 0.3, fl_h - 0.14)
            for i2 in range(0, nsteps, 2):
                _p(gR, 0.04, 0.04, 0.9, rail_c, sx + 0.43, -d * 0.4 + i2 * run, 0.2 * (i2 + 1))
        if det > 0 and rng.random() < 0.45:
            _p(gT, roof_w + 0.2, roof_d + 0.2, 0.2, trim_c, roof_x, roof_y, top_z)
            for sx2 in (-1, 1):
                for sy2 in (-1, 1):
                    if rng.random() < 0.85:
                        ph = rng.uniform(1.2, 2.3)
                        _p(gT, 0.26, 0.26, ph, (0.62, 0.62, 0.60, 1.0), roof_x + sx2 * (roof_w / 2 - 0.15), roof_y + sy2 * (roof_d / 2 - 0.15), top_z + 0.2)
                        for rr in range(3):
                            _p(gR, 0.025, 0.025, rng.uniform(0.5, 0.9), (0.45, 0.30, 0.22, 1.0),
                               roof_x + sx2 * (roof_w / 2 - 0.15) + (rr - 1) * 0.07, roof_y + sy2 * (roof_d / 2 - 0.15), top_z + 0.2 + ph)
        else:
            _p(gT, roof_w + 0.24, roof_d + 0.24, 0.20, trim_c, roof_x, roof_y, top_z)
            _p(gW, roof_w + 0.10, 0.18, 0.48, wall_c, roof_x, roof_y + roof_d / 2 - 0.05, top_z + 0.20)
        if det > 0:
            if rng.random() < 0.6:
                tc = rng.choice(((0.15, 0.36, 0.78, 1.0), (0.92, 0.92, 0.90, 1.0)))
                _p(gT, 0.9, 0.9, 0.35, (0.62, 0.62, 0.60, 1.0), roof_x + rng.uniform(-1.0, 1.0), roof_y, top_z + 0.2)
                tk = make_cylinder(0.5, 1.15, tc, 10)
                tk.reparentTo(gR)
                tk.setPos(roof_x + rng.uniform(-1.0, 1.0), roof_y + rng.uniform(-0.5, 0.5), top_z + 0.55)
            if rng.random() < 0.40:
                bx2, by2 = roof_x + rng.uniform(-0.3, 0.3) * roof_w, roof_y + rng.uniform(-0.2, 0.2) * roof_d
                _p(gD, rng.uniform(2.0, 2.8), rng.uniform(1.6, 2.2), 2.2, (0.55, 0.40, 0.28, 1.0), bx2, by2, top_z + 0.2)
                _p(gS, 2.9, 2.4, 0.08, (0.62, 0.40, 0.30, 1.0), bx2, by2, top_z + 2.4)
            if rng.random() < 0.35:
                dish = make_cone(0.42, 0.18, (0.88, 0.88, 0.86, 1.0), 8)
                dish.reparentTo(gT)
                dish.setPos(roof_x + rng.uniform(-1.2, 1.2), roof_y + rng.uniform(-0.6, 0.6), top_z + 1.0)
                dish.setP(rng.uniform(-60.0, -30.0))
        self._apply_bldg_mats(groups)
        return hr

    def _curtain_tex(self, variant):
        cache = self.__dict__.setdefault("_curtain_cache", {})
        if variant in cache:
            return cache[variant]
        rng = random.Random(900 + variant)
        base = [(0.24, 0.36, 0.50), (0.20, 0.31, 0.32), (0.30, 0.34, 0.40), (0.16, 0.22, 0.30)][variant % 4]
        N = 128
        img = PNMImage(N, N)
        cell = [0.85 + rng.uniform(-0.10, 0.12) for _ in range(8)]
        for yy in range(N):
            for xx in range(N):
                col, row = xx // 32, yy // 64
                ly = yy % 64
                if xx % 32 in (0, 1) or ly in (0, 1):
                    c = (0.74, 0.76, 0.78)
                elif ly >= 52:
                    c = (base[0] * 0.55, base[1] * 0.55, base[2] * 0.6)
                else:
                    k = cell[row * 4 + col] * (1.0 - 0.28 * (ly / 52.0))
                    c = (base[0] * k, base[1] * k, base[2] * k)
                img.setXel(xx, yy, c[0], c[1], c[2])
        tex = Texture("curtain%d" % variant)
        tex.load(img)
        tex.setWrapU(Texture.WMRepeat)
        tex.setWrapV(Texture.WMRepeat)
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        tex.setAnisotropicDegree(1)
        cache[variant] = tex
        return tex

    def _build_tower(self, rng, w, d, floors, kind, pal, cx, cy, z0=1.0):
        wall_c, trim_c, glass_c, accent_c = pal
        fl = rng.uniform(3.5, 3.85)
        gf = 5.5 if kind == "classical" else rng.uniform(4.4, 5.3)
        h = gf + (floors - 1) * fl
        root = self.statics.attachNewNode("bldg_3d")
        root.setPos(cx, cy, z0)
        root.setTag("bldg_size", "%.2f,%.2f,%.2f" % (w, d, h))
        root.setTag("arch", "tower_" + kind)
        root.setTag("mat_style", "brick" if (kind == "classical" and rng.random() < 0.35) else "plaster")
        root.setTag("wall_rgb", "%.2f,%.2f,%.2f" % tuple(wall_c[:3]))
        groups = self._make_bldg_groups(root)
        curtain = root.attachNewNode("bg_curtain")
        gW, gT, gR = groups["wall"], groups["trim"], groups["rail"]
        fy = d * 0.5
        ALL = ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0), (-1, 0, 0), (1, 0, 0))
        tint = rng.choice(((0.92, 0.96, 1.0), (0.88, 0.97, 0.94), (1.0, 0.96, 0.90), (0.85, 0.90, 1.0)))

        def box(grp, pw, pd, ph, col, x, y, z):
            b = make_box(pw, pd, ph, col)
            b.reparentTo(grp)
            b.setPos(x, y, z)
            return b

        def skin(tw, td, z_a, z_b, dy=0.0):
            ht = z_b - z_a
            if ht <= 0.2:
                return
            for (nx, ny, qw, qd, px, py) in ((0, 1, tw, 0.02, 0.0, dy + td / 2 + 0.03), (0, -1, tw, 0.02, 0.0, dy - td / 2 - 0.03),
                                              (1, 0, 0.02, td, tw / 2 + 0.03, dy), (-1, 0, 0.02, td, -tw / 2 - 0.03, dy)):
                b = make_box_open(qw, qd, ht, (tint[0], tint[1], tint[2], 1.0), [n for n in ALL if n != (nx, ny, 0)])
                b.reparentTo(curtain)
                b.setPos(px, py, z_a)

        def tier(tw, td, z_a, z_b, dy=0.0, pil=True):
            box(gW, tw, td, z_b - z_a, wall_c, 0.0, dy, z_a)
            skin(tw, td, z_a, z_b, dy)
            if pil:
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        box(gT, 0.55, 0.55, z_b - z_a, trim_c, sx * (tw / 2 - 0.1), dy + sy * (td / 2 - 0.1), z_a)
            box(gT, tw + 0.5, td + 0.5, 0.45, trim_c, 0.0, dy, z_b - 0.45)

        def spire(z, r, hh):
            cyl = make_cylinder(r, hh, (0.7, 0.72, 0.75, 1.0), 8)
            cyl.reparentTo(gR)
            cyl.setPos(0.0, 0.0, z)
            box(gR, 0.5, 0.5, 0.5, (1.0, 0.25, 0.2, 1.0), 0.0, 0.0, z + hh)

        def entrance(ww, hh, x, canopy):
            self._make_door_3d(root, ww, hh, x, fy, 0.0, trim_c, (0.26, 0.17, 0.11, 1.0), canopy, double=True, groups=groups)

        def lower_windows(n_floors, ww, wh, pitch, style="plain"):
            n = max(2, int((w - 3.0) / pitch))
            for f in range(1, n_floors + 1):
                fz = gf + (f - 1) * fl
                for k in range(n):
                    x = -w / 2 + 1.5 + (k + 0.5) * ((w - 3.0) / n)
                    self._make_window_3d(root, ww, wh, style, x, fy, fz + 0.7, trim_c, glass_c, accent_c, groups=groups, detail=(f <= 1))

        glow = root.attachNewNode("tower_glow")
        glow.setLightOff()
        if kind == "setback":
            n1, n2 = 6, 10
            z1 = gf + (n1 - 1) * fl
            z2 = gf + (n1 + n2 - 1) * fl
            s1, s2 = rng.uniform(1.5, 2.0), rng.uniform(1.5, 2.0)
            tier(w, d, 0.0, z1)
            lower_windows(2, 1.5, 2.1, 3.2)
            entrance(2.4, 3.2, 0.0, (0.40, 0.42, 0.45, 1.0))
            tw2, td2 = w - 2 * s1, d - 2 * s1
            tier(tw2, td2, z1, min(z2, h))
            if z2 < h - 3.0:
                tw3, td3 = tw2 - 2 * s2, td2 - 2 * s2
                tier(tw3, td3, z2, h)
                top_w, top_d = tw3, td3
            else:
                top_w, top_d = tw2, td2
            box(gT, top_w * 0.55, top_d * 0.55, 6.0, trim_c, 0.0, 0.0, h)
            box(glow, top_w * 0.60, top_d * 0.60, 0.25, (1.0, 0.93, 0.70, 1.0), 0.0, 0.0, h + 5.0)
            spire(h + 6.0, 0.28, rng.uniform(9.0, 16.0))
        elif kind == "curtain":
            zp = gf + 2 * fl
            tier(w, d, 0.0, zp, pil=False)
            lower_windows(2, 2.6, 1.8, 3.4)
            entrance(2.4, 3.2, 0.0, (0.30, 0.32, 0.35, 1.0))
            sw, sd = w * 0.90, d * 0.90
            box(gW, sw, sd, h - zp, wall_c, 0.0, 0.0, zp)
            skin(sw, sd, zp, h)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    box(gR, 0.12, 0.12, h - zp, (0.72, 0.74, 0.76, 1.0), sx * sw / 2, sy * sd / 2, zp)
            box(gT, sw + 0.6, sd + 0.6, 0.5, trim_c, 0.0, 0.0, h)
            box(gW, sw * 0.45, sd * 0.45, 5.0, wall_c, 0.0, 0.0, h + 0.5)
            spire(h + 5.5, 0.18, rng.uniform(5.0, 10.0))
        elif kind == "wrap":
            zp = gf
            tier(w, d, 0.0, zp, pil=False)
            entrance(2.4, 3.2, 0.0, (0.36, 0.30, 0.22, 1.0))
            sw, sd = w * 0.86, d * 0.86
            box(gW, sw, sd, h - zp, wall_c, 0.0, 0.0, zp)
            skin(sw, sd, zp, h)
            g_ga = self._glass_group(groups, "balcony")
            rail_col = (0.16, 0.17, 0.19, 0.42)
            for f in range(1, floors):
                z = gf + (f - 1) * fl
                bw, bd = sw + 1.4, sd + 1.4
                box(gT, bw, bd, 0.22, trim_c, 0.0, 0.0, z)
                for (qw, qd, px, py) in ((bw, 0.05, 0.0, bd / 2 - 0.05), (bw, 0.05, 0.0, -bd / 2 + 0.05),
                                         (0.05, bd, bw / 2 - 0.05, 0.0), (0.05, bd, -bw / 2 + 0.05, 0.0)):
                    box(g_ga, qw, qd, 1.05, rail_col, px, py, z + 0.22)
                    box(gR, qw if qd < 0.1 else 0.06, qd if qd >= 0.1 else 0.06, 0.06, (0.55, 0.57, 0.60, 1.0), px, py, z + 1.27)
                if f <= 4:
                    for dx in (-sw * 0.28, sw * 0.28):
                        self._make_door_3d(root, 2.0, 2.4, dx, sd / 2, z + 0.22, trim_c, (0.30, 0.22, 0.16, 1.0), None, double=True, groups=groups)
            box(gT, sw + 1.8, sd + 1.8, 0.5, trim_c, 0.0, 0.0, h)
            box(gW, sw * 0.5, sd * 0.5, 4.0, wall_c, 0.0, 0.0, h + 0.5)
        else:
            nc = max(3, int(w / 3.4))
            for k in range(nc + 1):
                x = -w / 2 + 0.6 + k * ((w - 1.2) / nc)
                box(gT, 0.9, 0.9, gf, trim_c, x, fy + 0.7, 0.0)
            box(gT, w + 0.6, 1.8, 0.8, trim_c, 0.0, fy + 0.5, gf)
            tier(w, d, 0.0, gf + (floors - 1) * fl, pil=True)
            lower_windows(5, 1.3, 2.0, 3.0)
            entrance(2.4, 3.2, 0.0, (0.58, 0.38, 0.22, 1.0))
            box(gT, w + 1.6, d + 1.6, 0.9, trim_c, 0.0, 0.0, h - 0.9)
            box(glow, w + 1.3, d + 1.3, 0.16, (1.0, 0.90, 0.62, 1.0), 0.0, 0.0, h - 1.05)
            box(gT, w * 0.62, d * 0.62, 5.0, trim_c, 0.0, 0.0, h)
            box(gT, w * 0.70, d * 0.70, 0.5, trim_c, 0.0, 0.0, h + 5.0)

        self._add_base_detail(root, groups, w, d, trim_c, exts=())
        self._apply_bldg_mats(groups)
        curtain.setTexture(self._curtain_tex(rng.randrange(4)))
        curtain.setTexScale(TextureStage.getDefault(), 4.0 / rng.uniform(5.0, 7.0), 4.0 / (2.0 * fl))
        return root

    def build_background_buildings(self):
        pal = ((0.95, 0.94, 0.91, 1), (0.80, 0.78, 0.74, 1), (0.14, 0.20, 0.28, 1), (0.18, 0.44, 0.68, 1))
        rng = random.Random(21)
        cx, cy, r = -14.0, -38.0, 13.0
        for k in range(5):
            ang = math.radians(-38 + k * 19)
            x, y = cx + r * math.sin(ang), cy + r * math.cos(ang)
            self._build_real_building(rng, 7.6, 7.2, 6, "hotel", pal, x, y, 1.0, rot_h=-math.degrees(ang))

    def crosswalk_quad(self, cx):
        if not ROAD_MARKINGS:
            return
        tex = getattr(self, "_cw_tex", None)
        if tex is None:
            p = find_file("crosswalk.png")
            if p:
                tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
                tex.setWrapU(Texture.WMClamp)
                tex.setWrapV(Texture.WMClamp)
                tex.setMinfilter(Texture.FTLinear)
                tex.setMagfilter(Texture.FTLinear)
            self._cw_tex = tex
        if tex:
            node = self._ground(self.slab(5.6, 18.6, 0.02, (1, 1, 1, 1), cx, -10.5, 0.853))
            node.setTexture(tex)
            node.setTexScale(TextureStage.getDefault(), 4.0 / 5.6, 4.0 / 18.6)
        else:
            for s in range(7):
                self._ground(self.slab(0.6, 18.6, 0.018, (0.90, 0.90, 0.90, 1), cx - 3.6 + s * 1.2, -10.5, 0.853))

    def road_markings_and_curbs(self):
        for cx in (-30.0, 18.0, 300.0, 470.0):
            self.crosswalk_quad(cx)

    def plaza_and_planters(self):
        stone, soil = (0.70, 0.68, 0.64, 1), (0.35, 0.26, 0.18, 1)
        for px in [float(v) for v in range(int(-HX) + 50, int(HX) - 40, 60)]:
            py = -20.2
            rim = make_cylinder(1.55, 0.45, stone, 10)
            rim.reparentTo(self.statics); rim.setPos(px, py, 1.0)
            disc = make_cylinder(1.38, 0.48, soil, 10)
            disc.reparentTo(self.statics); disc.setPos(px, py, 1.0)
            if int(px) % 120 == 45 or int(px) % 120 == -15:
                self.make_palm(px, py, 1.4, 4.5)
            elif find_file("shrub.png"):
                self.make_billboard("shrub.png", 2.0, 1.5, px, py, 1.45)

    def street_furniture(self):
        stone = (0.72, 0.70, 0.66, 1)
        iron = (0.16, 0.17, 0.19, 1)
        hyd_y = (0.86, 0.66, 0.12, 1)
        hyd_cap = (0.68, 0.14, 0.12, 1)
        for bx in range(int(-HX) + 5, int(HX) - 4, 14):
            if any(abs(bx - cx) < 6.0 for cx in (-30.0, 18.0, 300.0, 470.0)):
                continue
            bb = make_cylinder(0.12, 0.55, stone)
            bb.reparentTo(self.statics); bb.setPos(float(bx), 0.2, 1.0)
        bin_cols = [(0.95, 0.78, 0.10, 1), (0.20, 0.60, 0.25, 1), (0.15, 0.40, 0.85, 1)]
        for i in range(int(LEN // 60)):
            x, y = -HX + 30 + i * 60, (3.2 if i % 2 == 0 else -19.5)
            bn = make_cylinder(0.22, 0.72, (1, 1, 1, 1) if self.props_tex() else bin_cols[i % 3])
            bn.reparentTo(self.statics); bn.setPos(x, y, 1.0)
            self.tex_cell(bn, 2, 0, uv01=True)

        # مصارف مياه الأمطار على جانبي الأسفلت (Gutters)
        for gx in range(int(-HX) + 18, int(HX) - 10, 36):
            for gy in (-1.45, -19.55):
                gr = self._ground(self.slab(0.95, 0.52, 0.02, iron, float(gx), gy, 0.848))
                gr.setTag("nosolid", "1"); gr.setTag("noshift", "1")
                for sl in range(-2, 3):
                    sb = self._ground(self.slab(0.06, 0.40, 0.024, (0.06, 0.06, 0.07, 1), float(gx) + sl * 0.16, gy, 0.850))
                    sb.setTag("nosolid", "1"); sb.setTag("noshift", "1")

        # صنابير إطفاء صفراء (مثل Silent Hill 2) + لوحات عبور المشاة
        for hx in range(int(-HX) + 25, int(HX) - 15, 70):
            hy = -20.5  # يصبح -23.5 بعد الإزاحة على الرصيف
            hp = self.statics.attachNewNode("hydrant")
            hp.setPos(float(hx), hy, 1.0)
            hp.setTag("trunk_r", "0.22")
            make_cylinder(0.14, 0.62, hyd_y, 10).reparentTo(hp)
            cap = make_cone(0.16, 0.15, hyd_cap, 10)
            cap.setPos(0, 0, 0.62); cap.reparentTo(hp)
            noz = make_cylinder(0.06, 0.38, hyd_cap, 8)
            noz.setR(90); noz.setPos(0.19, 0, 0.44); noz.reparentTo(hp)

        for cx in (-30.0, 18.0, 300.0, 470.0):
            for sy in (-0.7, -20.3):
                pole = self.statics.attachNewNode("cross_sign")
                pole.setPos(cx + 3.4, sy, 1.0)
                pole.setTag("trunk_r", "0.10")
                make_cylinder(0.045, 2.5, (0.55, 0.57, 0.60, 1), 8).reparentTo(pole)
                board = make_box(0.55, 0.05, 0.55, (0.14, 0.42, 0.82, 1))
                board.setPos(0, 0, 2.25); board.reparentTo(pole)

    def build_police_station(self):
        stone = (0.86, 0.84, 0.79, 1)
        trim = (0.70, 0.72, 0.76, 1)
        blue = (0.12, 0.30, 0.68, 1)
        glass = (0.12, 0.18, 0.28, 1)
        ps = self.statics.attachNewNode("police_3d")
        ps.setPos(-60.0, -29.0, 1.0)
        ps.setTag("bldg_size", "18.0,8.0,10.5")
        groups = self._make_bldg_groups(ps)

        def _p(pw, pd, ph, col, lx, ly, lz):
            b = make_box(pw, pd, ph, col)
            b.reparentTo(ps)
            b.setPos(lx, ly, lz)
            return b

        _p(18.0, 8.0, 10.5, stone, 0.0, 0.0, 0.0)
        _p(18.4, 8.4, 0.30, blue, 0.0, 0.0, 4.0)
        _p(18.4, 8.4, 0.32, trim, 0.0, 0.0, 10.5)
        _p(18.2, 0.25, 0.75, stone, 0.0, 4.0, 10.82)
        self._add_base_detail(ps, groups, 18.0, 8.0, trim, wall_c=stone, gf_h=4.0)
        for _sx in (-1.0, 1.0):
            _pb = make_box(0.40, 0.16, 10.5, trim)
            _pb.reparentTo(groups["trim"])
            _pb.setPos(_sx * 8.8, 4.03, 0.0)
        _sc = make_box(18.3, 8.3, 0.16, trim)
        _sc.reparentTo(groups["trim"])
        _sc.setPos(0.0, 0.0, 7.2)
        for (sw, sy, sh) in ((7.6, 4.65, 0.22), (7.0, 4.45, 0.44), (6.4, 4.25, 0.66)):
            _p(sw, 0.65, sh, trim, 0.0, sy, 0.0)
        for cx_p in (-2.8, 2.8):
            _p(0.48, 0.48, 3.6, trim, cx_p, 4.75, 0.66)
        _p(6.8, 1.8, 0.35, blue, 0.0, 4.75, 4.15)
        self._make_door_3d(ps, 2.5, 2.75, 0.0, 4.0, 0.52, trim, (0.16, 0.20, 0.26, 1), groups=groups)
        for wx in (-6.4, -3.9, 3.9, 6.4):
            self._make_window_3d(ps, 1.55, 1.75, "plain", wx, 4.0, 1.35, trim, glass, blue, lit=True, groups=groups)
        for fz in (4.85, 7.75):
            for wx in (-6.6, -3.3, 0.0, 3.3, 6.6):
                self._make_window_3d(ps, 1.65, 1.65, "plain", wx, 4.0, fz, trim, glass, blue, lit=(fz > 6.0), groups=groups)
        self.board_text("POLICE", -60.0, -24.10, 11.4, 0.24, (0.15, 0.42, 0.90, 1.0))
        self._apply_bldg_mats(groups)

    def inland_facades(self):
        rng = random.Random(99)
        palettes = (
            ((0.93, 0.91, 0.86, 1), (0.82, 0.79, 0.72, 1), (0.14, 0.20, 0.28, 1), (0.18, 0.44, 0.68, 1)),
            ((0.90, 0.83, 0.73, 1), (0.76, 0.67, 0.56, 1), (0.12, 0.16, 0.22, 1), (0.66, 0.30, 0.22, 1)),
            ((0.82, 0.85, 0.89, 1), (0.64, 0.68, 0.74, 1), (0.10, 0.22, 0.32, 1), (0.24, 0.30, 0.38, 1)),
            ((0.96, 0.95, 0.92, 1), (0.80, 0.78, 0.74, 1), (0.15, 0.19, 0.25, 1), (0.22, 0.52, 0.44, 1)),
            ((0.86, 0.76, 0.64, 1), (0.72, 0.62, 0.50, 1), (0.13, 0.17, 0.23, 1), (0.52, 0.34, 0.22, 1)),
            ((0.76, 0.75, 0.72, 1), (0.58, 0.57, 0.55, 1), (0.11, 0.18, 0.26, 1), (0.78, 0.42, 0.18, 1)),
        )
        arch_types = ("apt_balcony", "modern_glass", "med_villa", "stepped_corner")
        zones = [(-250.0, 52.0), (-120.0, 32.0), (70.0, 19.0), (-440.0, 17.0),
                 (-256.0, STAIR_SAFE), (40.0, STAIR_SAFE), (330.0, STAIR_SAFE), (-14.0, 12.0), (178.0, 5.0),
                 (-60.0, 11.0), (120.0, 14.0), (-160.0, 15.0), (435.0, 16.0),
                 (358.0, 32.0), (285.0, 17.0), (258.0, 12.0), (195.0, 14.0), (162.0, 14.0)]
        reserved = [(zc - zh, zc + zh) for (zc, zh) in zones]
        reserved += [(sx - STAIR_SAFE, sx + STAIR_SAFE) for sx in tuple(STAIR_X) + tuple(self.FAV_STAIR_X)]
        reserved += [(cxs - CROSS_STREET_W * 0.5, cxs + CROSS_STREET_W * 0.5) for cxs in range(-375, 400, 125)]
        reserved.sort()
        merged = []
        for a_, b_ in reserved:
            if merged and a_ <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b_))
            else:
                merged.append((a_, b_))
        x_lo, x_hi = -HX + 2.0, HX - 10.0
        free, cur = [], x_lo
        for a_, b_ in merged:
            if a_ > cur:
                free.append((cur, min(a_, x_hi)))
            cur = max(cur, b_)
            if cur >= x_hi:
                break
        if cur < x_hi:
            free.append((cur, x_hi))

        idx_b = 0

        def place(xl, wl):
            nonlocal idx_b
            at = arch_types[(idx_b + rng.randint(0, 2)) % len(arch_types)]
            if at == "med_villa" and wl > 13.5:
                at = "apt_balcony"
            c_ = xl + wl * 0.5
            pal = palettes[(idx_b * 3 + rng.randint(0, 2)) % len(palettes)]
            if SKYSCRAPERS and wl >= 14.0 and at != "med_villa" and rng.random() < TOWER_CHANCE:
                ti = getattr(self, "_tower_i", 0)
                self._tower_i = ti + 1
                typ = TOWER_TYPES[ti % len(TOWER_TYPES)]
                td_ = rng.uniform(14.0, 20.0)
                tf_ = {"setback": rng.randint(22, 35), "curtain": rng.randint(18, 32),
                       "wrap": rng.randint(15, 28), "classical": rng.randint(16, 30)}[typ]
                self._build_tower(rng, wl, td_, tf_, typ, pal, c_, -25.2 - td_ * 0.5)
            else:
                d_ = rng.uniform(8.0, 14.0)
                fl_ = rng.randint(2, 4) if at == "med_villa" else (rng.randint(5, 9) if at == "modern_glass" else rng.randint(3, 7))
                self._build_real_building(rng, wl, d_, fl_, at, pal, c_, -25.2 - d_ * 0.5)
            idx_b += 1

        self._facade_place = place
        for (fa, fb) in free:
            span = fb - fa
            if span < 7.5:
                continue
            n = max(1, int(round(span / 13.5)))
            while span / n > 20.0:
                n += 1
            while n > 1 and span / n < 8.0:
                n -= 1
            ws = [rng.uniform(0.78, 1.25) for _ in range(n)]
            tot = sum(ws)
            xx = fa
            for k in range(n):
                wl = span * ws[k] / tot
                place(xx, wl)
                xx += wl

    def _west_sea(self):
        tex = self.sea.getTexture() if getattr(self, "sea", None) is not None else None
        bed = CardMaker("west_bed"); bed.setFrame(-2500.0, 1500.0, -700.0, 700.0)
        bn = self.always_visible.attachNewNode(bed.generate())
        bn.setP(-90); bn.setZ(-10.8)
        bn.setColor(0.08, 0.22, 0.36, 1.0)

        self._west_sea_nps = []
        for (xa, xb, ya, yb, nm) in (
            (-2500.0, -540.0, -700.0, 20.0, "west_sea_w"),
            (-540.0,  1500.0, -700.0, -172.0, "west_sea_s"),
        ):
            nx, ny = 24, 16
            fmt = GeomVertexFormat.getV3n3c4t2()
            vd = GeomVertexData(nm, fmt, Geom.UHStatic)
            vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
            for j in range(ny + 1):
                yy = ya + (yb - ya) * j / ny
                for i in range(nx + 1):
                    xx = xa + (xb - xa) * i / nx
                    vw.addData3(xx, yy, SEA_Z)
                    nw.addData3(0, 0, 1)
                    cw.addData4(0.12, 0.36, 0.65, 0.96)
                    tw.addData2(xx, yy)
            prim = GeomTriangles(Geom.UHStatic)
            for j in range(ny):
                for i in range(nx):
                    a = j * (nx + 1) + i
                    b, c = a + 1, a + nx + 1
                    prim.addVertices(a, b, c)
                    prim.addVertices(b, c + 1, c)
            geom = Geom(vd); geom.addPrimitive(prim)
            gn = GeomNode(nm); gn.addGeom(geom)
            sn = self.always_visible.attachNewNode(gn)
            sn.setTransparency(TransparencyAttrib.MAlpha)
            sn.setDepthWrite(False)
            if tex is not None:
                sn.setTexture(tex)
                sn.setTexScale(TextureStage.getDefault(), 1.0 / 14.0, 1.0 / 14.0)
            self._west_sea_nps.append(sn)

    def build_bridge(self):
        def T(name, key, rgb, var=0.05, grid=False):
            t = self._lib_tex(name)
            return t if t is not None else self._proc_tex(key, rgb, var, grid)

        conc_t = T("concrete_worn.png", "port_conc", (0.62, 0.62, 0.60), 0.05, True)
        steel_t = T("rough_metal.png", "br_steel", (0.50, 0.52, 0.56), 0.04)
        p_road = find_file("road.png")
        road_t = self.loader.loadTexture(Filename.fromOsSpecific(p_road)) if p_road else self._proc_tex("road", (0.18, 0.18, 0.20), 0.05)
        asphalt, white = (0.20, 0.20, 0.21, 1), (0.95, 0.95, 0.95, 1)
        steel, steel_d = (0.42, 0.45, 0.52, 1), (0.28, 0.30, 0.34, 1)

        def blk(w, d, h, color, x, y, z, tex=None, ts=None, solid=False, hpr=None, landmark=False):
            n = self.slab(w, d, h, color, x, y, z, hpr=hpr)
            n.setTag("nosolid", "1")
            if landmark:
                n.setTag("landmark", "1")
            if tex is not None:
                n.setTexture(tex)
                if ts:
                    n.setTexScale(TextureStage.getDefault(), ts[0], ts[1])
            if solid:
                self._ext_solids.append((x - w / 2.0, x + w / 2.0, y - d / 2.0, y + d / 2.0, z, z + h, x, y))
            return n

        def bar_xz(y, xl, zl, xr, zr, t, color, tex=None):
            ln = math.hypot(xr - xl, zr - zl)
            ang = math.degrees(math.atan2(zr - zl, xr - xl))
            return blk(ln, t, t, color, (xl + xr) / 2.0, y, (zl + zr) / 2.0 - t / 2.0, tex, (0.3, 0.3), hpr=(0, 0, -ang), landmark=True)

        def bar_yz(x, y0, z0, y1, z1, t, color):
            ln = math.hypot(y1 - y0, z1 - z0)
            ang = math.degrees(math.atan2(z1 - z0, y1 - y0))
            return blk(t, ln, t, color, x, (y0 + y1) / 2.0, (z0 + z1) / 2.0 - t / 2.0, hpr=(0, ang, 0), landmark=True)

        cxl, ln_ = (-HX + BR_X0) / 2.0, abs(BR_X0 + HX)
        rd = self._ground(self.slab(20.0, 19.0, 0.85, asphalt, -510.0, -10.5, 0.0))
        rd.setTexture(road_t); rd.setTag("road", "1")
        rd2 = self._ground(self.slab(20.5, 25.0, 0.85, asphalt, -530.0, -10.5, 0.0))
        rd2.setTexture(road_t); rd2.setTag("road", "1")
        for (cx_p, yc_p, dd_p) in ((-510.0, 2.0, 6.2), (-510.0, -23.0, 6.2), (-530.0, 3.5, 3.2), (-530.0, -24.5, 3.2)):
            q_m = self._ground(self.slab(20.5, dd_p, 1.0, (0.70, 0.70, 0.68, 1), cx_p, yc_p, 0.0))
            q_m.setTexture(conc_t); q_m.setTexScale(TextureStage.getDefault(), PAVE_TEX_SCALE, PAVE_TEX_SCALE)
        q_s = self._ground(self.slab(ln_, 6.0, 4.0, (0.70, 0.70, 0.68, 1), cxl, -26.0, -3.0))
        q_s.setTexture(conc_t); q_s.setTexScale(TextureStage.getDefault(), PAVE_TEX_SCALE, PAVE_TEX_SCALE)
        blk(ln_, 1.0, 1.8, (0.62, 0.62, 0.60, 1), cxl, -28.8, 0.0, conc_t, (0.3, 0.3), solid=True)
        blk(ln_, 1.0, 4.38, (0.62, 0.62, 0.60, 1), cxl, 5.0, -3.0, conc_t, (0.4, 0.4), solid=True)

        SEG = 20.0
        nseg = int((BR_X1 - BR_X0) / -SEG)
        for i in range(nseg):
            xr, xl = BR_X0 - i * SEG, BR_X0 - (i + 1) * SEG
            zr, zl = self._bridge_deck_z(xr), self._bridge_deck_z(xl)
            ang = math.degrees(math.atan2(zr - zl, SEG))
            xm, zm = (xr + xl) / 2.0, (zr + zl) / 2.0
            L = SEG / max(0.2, math.cos(math.radians(ang))) + 0.2
            hp = (0, 0, -ang)

            def deck(yc, wy, thick, color, top, tex=None, ts=None, tag_road=False):
                n = self.slab(L, wy, thick, color, xm, yc, top - thick, hpr=hp)
                n.setTag("nosolid", "1")
                self._ground(n)
                if tex is not None:
                    n.setTexture(tex)
                    if ts:
                        n.setTexScale(TextureStage.getDefault(), ts[0], ts[1])
                if tag_road:
                    n.setTag("road", "1")
                return n

            deck(-17.5, 11.0, 1.0, asphalt, zm, road_t, None, True)
            deck(-3.5, 11.0, 1.0, asphalt, zm, road_t, None, True)
            sw_t = T("sidewalk.png", "br_walk", (0.76, 0.76, 0.78), 0.04, True)
            deck(-10.5, 3.0, 1.0, (0.86, 0.86, 0.88, 1), zm + 0.20, sw_t, (0.9, 1.8))
            deck(-24.4, 2.8, 1.0, (0.70, 0.70, 0.68, 1), zm + 0.15, conc_t, (0.6, 0.6))
            deck(3.4, 2.8, 1.0, (0.70, 0.70, 0.68, 1), zm + 0.15, conc_t, (0.6, 0.6))
            for wy_m in (-12.0, -9.0):
                blk(L, 0.30, 0.85, (0.58, 0.60, 0.62, 1), xm, wy_m, zm, conc_t, (0.4, 0.4), hpr=hp, landmark=True)
                self._ext_solids.append((xl, xr, wy_m - 0.20, wy_m + 0.20, min(zl, zr), max(zl, zr) + 0.85, xm, wy_m))
            for lane_y in (-19.3, -15.7, -5.3, -1.7):
                blk(6.0, 0.14, 0.02, white, xm, lane_y, zm + 0.01, hpr=hp)
            in_tower = (abs(xm - -770.0) < 11.0) or (abs(xm - -1050.0) < 11.0)
            for ry in (-25.6, 4.6):
                if not in_tower:
                    blk(L, 0.12, 0.10, steel, xm, ry, zm + 1.25, hpr=hp, landmark=True)
                    blk(L, 0.12, 0.10, steel, xm, ry, zm + 0.65, hpr=hp, landmark=True)
                for k in range(4):
                    xp = xl + (k + 0.5) * SEG / 4.0
                    zp = zl + (zr - zl) * (xp - xl) / SEG
                    blk(0.14, 0.14, 1.25, steel, xp, ry, zp + 0.1, landmark=True)
            for ty in (-24.8, 3.8):
                bar_xz(ty, xl, zl - 2.8, xr, zr - 2.8, 0.65, steel_d, steel_t)
            if i % 2 == 0:
                for ly in (-25.0, 4.0):
                    blk(0.28, 0.28, 8.5, steel_d, xm, ly, zm + 0.15, landmark=True)
                    arm_dy = 1.8 if ly < -10.5 else -1.8
                    blk(0.2, 2.0, 0.2, steel_d, xm, ly + arm_dy / 2.0, zm + 8.5, landmark=True)
                    br_b = make_box(0.45, 0.65, 0.08, (1.0, 0.88, 0.45, 1.0))
                    br_b.reparentTo(self._night_lights); br_b.setPos(xm, ly + arm_dy, zm + 8.42)
                    pool_y = -17.5 if ly < -10.5 else -3.5
                    # إمالة بقعة الإضاءة بنفس زاوية ميل الجسر حتى لا تقطع الطريق أبداً
                    self._add_ground_light(xm, pool_y, zm + 0.04, 8.5, (1.0, 0.72, 0.30, 0.48), slope_r=-ang)

        ZT = DECK_Z + 78.0
        xt1, xt2 = -770.0, -1050.0
        for xt in (xt1, xt2):
            for ly in (-27.2, -12.1, -8.9, 6.2):
                blk(2.8, 2.8, ZT + 12.0, steel, xt, ly, -12.0, steel_t, (0.15, 0.15), solid=True, landmark=True)
                blk(5.5, 5.5, 16.0, (0.58, 0.58, 0.56, 1), xt, ly, -12.0, conc_t, (0.4, 0.4), solid=True, landmark=True)
            levels = [DECK_Z + 24.0, DECK_Z + 44.0, DECK_Z + 62.0, ZT - 1.5]
            for z in levels:
                blk(2.8, 36.0, 2.0, steel, xt, -10.5, z, steel_t, (0.15, 0.15), landmark=True)
            for a_, b_ in zip(levels[:-1], levels[1:]):
                bar_yz(xt, -26.2, a_ + 2.0, -12.1, b_, 0.85, steel_d)
                bar_yz(xt, -26.2, b_, -12.1, a_ + 2.0, 0.85, steel_d)
                bar_yz(xt, -8.9, a_ + 2.0, 5.2, b_, 0.85, steel_d)
                bar_yz(xt, -8.9, b_, 5.2, a_ + 2.0, 0.85, steel_d)

        xa1, xa2 = -580.0, -1240.0
        z_mid = DECK_Z + 8.0

        def cable_z(x):
            if xt2 <= x <= xt1:
                u = (x - (xt1 + xt2) / 2.0) / ((xt1 - xt2) / 2.0)
                return z_mid + (ZT - z_mid) * u * u
            if x > xt1:
                sfr = (x - xt1) / (xa1 - xt1)
                za = self._bridge_deck_z(xa1) + 0.4
                return ZT + (za - ZT) * sfr - 20.0 * sfr * (1.0 - sfr)
            sfr = (xt2 - x) / (xt2 - xa2)
            za = self._bridge_deck_z(xa2) + 0.4
            return ZT + (za - ZT) * sfr - 20.0 * sfr * (1.0 - sfr)

        for cy in (-25.6, -11.75, -9.25, 4.6):
            for xa in (xa1, xa2):
                blk(6.0, 0.9, 2.8, (0.48, 0.50, 0.52, 1), xa, cy, self._bridge_deck_z(xa) - 0.8, conc_t, (0.4, 0.4), landmark=True)
            x = xa2
            while x < xa1 - 1e-6:
                x2 = min(x + 10.0, xa1)
                bar_xz(cy, x, cable_z(x), x2, cable_z(x2), 0.68, (0.34, 0.36, 0.40, 1))
                x = x2
            sx = xa2 + 10.0
            while sx < xa1 - 8.0:
                if abs(sx - xt1) > 10.0 and abs(sx - xt2) > 10.0:
                    zd = self._bridge_deck_z(sx) - 0.1
                    zc = cable_z(sx)
                    if zc - zd > 0.8:
                        blk(0.14, 0.14, zc - zd, (0.30, 0.32, 0.35, 1), sx, cy, zd, landmark=True)
                sx += 10.0


    def _get_nyc_tex(self, kind):
        cache = self.__dict__.setdefault("_nyc_tex_cache", {})
        if kind in cache:
            return cache[kind]
        rng = random.Random(hash("nyc_" + kind) & 0xFFFF)
        N = 128
        img = PNMImage(N, N)
        pal = {
            "limestone": ((0.76, 0.72, 0.65), (0.20, 0.22, 0.26), (0.58, 0.54, 0.48), 4, 4, False),
            "brownstone":((0.56, 0.38, 0.30), (0.15, 0.16, 0.20), (0.44, 0.30, 0.24), 4, 4, True),
            "classical": ((0.84, 0.79, 0.68), (0.24, 0.26, 0.30), (0.68, 0.63, 0.54), 4, 3, False),
            "darkfin":   ((0.18, 0.19, 0.22), (0.08, 0.10, 0.14), (0.26, 0.28, 0.32), 4, 4, True),
            "gothic":    ((0.68, 0.66, 0.62), (0.16, 0.19, 0.24), (0.50, 0.48, 0.44), 5, 4, False),
            "metlife":   ((0.36, 0.42, 0.46), (0.14, 0.20, 0.25), (0.52, 0.56, 0.60), 6, 4, True),
        }[kind]
        wall, win_d, trim, cols, rows, lit_on = pal
        cw, rh = N // cols, N // rows
        lit_map = [[rng.random() < (0.28 if lit_on else 0.14) for _ in range(cols)] for _ in range(rows)]
        for yy in range(N):
            r, ly = min(rows - 1, yy // rh), yy % rh
            for xx in range(N):
                c, lx = min(cols - 1, xx // cw), xx % cw
                in_win = (4 <= lx <= cw - 5) and (4 <= ly <= rh - 6)
                if in_win:
                    if lit_map[r][c]:
                        col = (0.94, 0.82, 0.52) if kind != "metlife" else (0.72, 0.85, 0.94)
                    else:
                        sh = 0.85 + 0.15 * (ly / float(rh))
                        col = (win_d[0] * sh, win_d[1] * sh, win_d[2] * sh)
                elif ly >= rh - 3:
                    col = trim
                else:
                    n = rng.uniform(-0.025, 0.025)
                    col = (min(1.0, max(0.0, wall[0] + n)), min(1.0, max(0.0, wall[1] + n)), min(1.0, max(0.0, wall[2] + n)))
                img.setXel(xx, yy, *col)
        tex = Texture("nyc_" + kind)
        tex.load(img)
        tex.setWrapU(Texture.WMRepeat); tex.setWrapV(Texture.WMRepeat)
        tex.setMinfilter(Texture.FTLinear); tex.setMagfilter(Texture.FTLinear)
        tex.setAnisotropicDegree(1)
        cache[kind] = tex
        return tex

    def _get_ny_billboard_tex(self, idx):
        cache = self.__dict__.setdefault("_nyc_bb_cache", {})
        if idx in cache:
            return cache[idx]
        N = 128
        img = PNMImage(N, N)
        themes = [
            ((0.10, 0.06, 0.08), (0.94, 0.78, 0.24), (0.78, 0.14, 0.16)),
            ((0.05, 0.12, 0.24), (0.94, 0.96, 0.98), (0.14, 0.60, 0.96)),
            ((0.14, 0.10, 0.04), (0.96, 0.88, 0.42), (0.90, 0.40, 0.10)),
            ((0.12, 0.04, 0.16), (0.30, 0.92, 0.96), (0.76, 0.14, 0.62)),
            ((0.04, 0.14, 0.09), (0.94, 0.95, 0.90), (0.18, 0.74, 0.36)),
        ]
        bg, fg, acc = themes[idx % len(themes)]
        for yy in range(N):
            led_row = 0.86 if (yy % 2 == 0) else 1.0
            for xx in range(N):
                led_col = 0.90 if (xx % 2 == 0) else 1.0
                frame = (xx < 5 or xx >= N - 5 or yy < 5 or yy >= N - 5)
                neon_rim = (5 <= xx < 8 or N - 8 <= xx < N - 5 or 5 <= yy < 8 or N - 8 <= yy < N - 5)
                headline = (20 <= yy <= 42 and 16 <= xx <= N - 16 and ((xx // 10) % 3 != 0 or yy < 30))
                subbar = (54 <= yy <= 74 and 18 <= xx <= N - 18)
                ticker = (96 <= yy <= 112 and 12 <= xx <= N - 12 and ((xx // 6) % 2 == 0))
                if frame:
                    c = (0.08, 0.08, 0.10)
                elif neon_rim or subbar:
                    c = acc
                elif headline or ticker:
                    c = fg
                else:
                    glow_bg = 1.0 + 0.22 * math.sin(yy * math.pi / N)
                    c = (min(1.0, bg[0] * glow_bg), min(1.0, bg[1] * glow_bg), min(1.0, bg[2] * glow_bg))
                s = led_row * led_col
                img.setXel(xx, yy, c[0] * s, c[1] * s, c[2] * s)
        tex = Texture("ny_bb_%d" % idx)
        tex.load(img)
        tex.setWrapU(Texture.WMClamp); tex.setWrapV(Texture.WMClamp)
        tex.setMinfilter(Texture.FTLinear); tex.setMagfilter(Texture.FTLinear)
        cache[idx] = tex
        return tex

    def build_liberty_statue(self):
        cx, cy = -1010.0, -430.0
        S = 2.6
        lroot = self.statics.attachNewNode("liberty_root")
        lroot.setPos(cx, cy, 0.0)
        lroot.setScale(S)
        lroot.setTag("landmark", "1")
        lroot.setTag("nosolid", "1")
        stone_t = self._lib_tex("concrete_worn.png") or self._proc_tex("port_conc", (0.62, 0.62, 0.60), 0.05, True)
        copper_c = (0.36, 0.64, 0.56, 1.0)
        stone_c = (0.76, 0.72, 0.66, 1.0)
        grass_c = (0.24, 0.44, 0.22, 1.0)

        def Lpart(nd, x, y, z, hpr=None):
            nd.reparentTo(lroot)
            nd.setPos(x - cx, y - cy, z)
            if hpr:
                nd.setHpr(*hpr)
            nd.setTag("landmark", "1")
            nd.setTag("nosolid", "1")
            return nd

        isl = make_cylinder(26.0, 14.0, stone_c, 12)
        isl.setTexture(stone_t)
        Lpart(isl, cx, cy, -12.0)
        turf = make_cylinder(24.0, 0.35, grass_c, 12)
        Lpart(turf, cx, cy, 2.0)
        for ang in (0.0, 36.0):
            fort = make_box(28.0, 28.0, 4.0, (0.66, 0.62, 0.56, 1.0))
            fort.setTexture(stone_t)
            Lpart(fort, cx, cy, 2.2, hpr=(ang, 0, 0))

        ped1 = make_box(16.0, 16.0, 10.0, stone_c); ped1.setTexture(stone_t); Lpart(ped1, cx, cy, 6.2)
        ped2 = make_box(12.5, 12.5, 14.0, (0.80, 0.76, 0.70, 1.0)); ped2.setTexture(stone_t); Lpart(ped2, cx, cy, 16.2)
        corn = make_box(14.2, 14.2, 2.2, (0.70, 0.66, 0.60, 1.0)); corn.setTexture(stone_t); Lpart(corn, cx, cy, 30.2)
        base_st = make_cylinder(5.5, 2.5, (0.68, 0.64, 0.58, 1.0), 12); Lpart(base_st, cx, cy, 32.4)

        robe = make_contoured_capsule(
            [(0.0, 3.0, 2.6), (0.25, 3.3, 2.8), (0.55, 3.8, 3.3), (0.85, 4.6, 4.0), (1.0, 5.0, 4.4)],
            length=29.0, color=copper_c, segs=16, cap_top=True, cap_bot=True, z_start=0.0
        )
        Lpart(robe, cx, cy, 64.0)
        for fold_a in (-35.0, 0.0, 35.0):
            fd_nd = make_contoured_capsule([(0.0, 0.7, 0.6), (1.0, 1.2, 0.9)], 26.0, (0.30, 0.56, 0.48, 1.0), segs=8)
            Lpart(fd_nd, cx + math.sin(math.radians(fold_a)) * 2.5, cy - math.cos(math.radians(fold_a)) * 2.2, 62.0)

        head = make_ellipsoid(2.4, 2.7, 3.2, copper_c, segs=14, rings=10)
        Lpart(head, cx, cy, 66.8)
        for k in range(7):
            a_sp = math.radians(-75.0 + k * 25.0)
            spk = make_cone(0.65, 5.4, copper_c, 6)
            Lpart(spk, cx + math.sin(a_sp) * 2.0, cy - 0.3, 68.8, hpr=(0, 14.0, -math.degrees(a_sp)))

        arm_l = make_contoured_capsule([(0.0, 0.95, 0.95), (1.0, 0.75, 0.75)], 9.5, copper_c, segs=10)
        Lpart(arm_l, cx - 2.9, cy, 62.5, hpr=(0, -24.0, 14.0))
        tablet = make_box(3.4, 1.2, 5.0, (0.32, 0.58, 0.50, 1.0))
        Lpart(tablet, cx - 3.3, cy - 1.6, 56.5, hpr=(15.0, -16.0, 10.0))

        arm_r = make_contoured_capsule([(0.0, 0.85, 0.85), (1.0, 1.0, 1.0)], 14.5, copper_c, segs=10, z_start=14.5)
        Lpart(arm_r, cx + 2.8, cy, 61.6, hpr=(0, 0.0, -10.0))
        torch = make_cylinder(1.2, 3.0, (0.82, 0.66, 0.24, 1.0), 10)
        Lpart(torch, cx + 5.3, cy, 75.5)

        flame = make_cone(1.5, 4.0, (1.0, 0.78, 0.24, 1.0), 10)
        flame.reparentTo(lroot); flame.setPos(5.3, 0.0, 78.5)
        flame.setLightOff(); flame.setTag("landmark", "1"); flame.setTag("nosolid", "1")
        if getattr(self, "_night_lights", None) is not None:
            cm_f = CardMaker("torch_halo")
            cm_f.setFrame(-9.0, 9.0, -9.0, 9.0)
            fh = self._night_lights.attachNewNode(cm_f.generate())
            fh.setPos(cx + 5.3 * S, cy, 80.5 * S)
            fh.setBillboardPointEye()
            fh.setTexture(self._get_ground_light_tex())
            fh.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
            fh.setTransparency(TransparencyAttrib.MAlpha)
            fh.setDepthWrite(False)
            fh.setColor(1.0, 0.72, 0.24, 0.85)

        self._ext_solids.append((cx - 24.0 * S, cx + 24.0 * S, cy - 24.0 * S, cy + 24.0 * S, -3.5 * S, 60.0 * S, cx, cy))

    def _add_ny_fire_escape(self, x, y_front, w, h, z0=1.02, facing=1.0):
        """سلالم حريق حديدية سوداء بسلالم مائلة وشرفات حقيقية على عمارات نيويورك."""
        iron = (0.11, 0.12, 0.14, 1.0)
        bw, bd, fl_h = min(4.6, w * 0.42), 1.05, 4.2
        yc = y_front + facing * (bd * 0.5)
        n_fl = min(6, max(2, int((h - 4.0) // fl_h)))
        for f in range(1, n_fl + 1):
            fz = z0 + f * fl_h
            # شرفة الشبك الحديدي + درابزين
            self.slab(bw, bd, 0.08, iron, x, yc, fz).setTag("nosolid", "1")
            self.slab(bw, 0.06, 0.06, iron, x, yc + facing * (bd * 0.48), fz + 0.92).setTag("nosolid", "1")
            for k in range(4):
                px = x - bw * 0.46 + k * (bw * 0.92 / 3.0)
                self.slab(0.05, 0.05, 0.92, iron, px, yc + facing * (bd * 0.48), fz + 0.06).setTag("nosolid", "1")
            # سلم مائل يصل للطابق التالي
            if f < n_fl:
                side = -1.0 if (f % 2 == 0) else 1.0
                ln = math.hypot(bw * 0.55, fl_h)
                ang = math.degrees(math.atan2(fl_h, bw * 0.55)) * side
                lad = self.slab(ln, 0.14, 0.08, iron, x, yc + facing * 0.12, fz + fl_h * 0.5, hpr=(0, 0, -ang))
                lad.setTag("nosolid", "1")

    def build_island2(self):
        rng = random.Random(2025)
        conc_t = self._lib_tex("concrete_worn.png") or self._proc_tex("port_conc", (0.62, 0.62, 0.60), 0.05, True)
        p_road = find_file("road.png")
        road_t = self.loader.loadTexture(Filename.fromOsSpecific(p_road)) if p_road else self._proc_tex("road", (0.18, 0.18, 0.20), 0.05)
        t_lime = self._get_nyc_tex("limestone")
        t_brown = self._get_nyc_tex("brownstone")
        t_class = self._get_nyc_tex("classical")
        t_dark = self._get_nyc_tex("darkfin")
        t_goth = self._get_nyc_tex("gothic")
        t_met = self._get_nyc_tex("metlife")

        asphalt, yellow, white = (0.20, 0.20, 0.21, 1), (0.90, 0.78, 0.26, 1), (0.90, 0.90, 0.90, 1)
        steel, grass_c = (0.18, 0.20, 0.23, 1), (0.24, 0.42, 0.20, 1)

        def part(w, d, h, col, x, y, z, tex=None, ts=(1.0, 1.0), hpr=None, landmark=False, glow=False):
            n = self.slab(w, d, h, col, x, y, z, hpr=hpr)
            if tex is not None:
                n.setTexture(tex)
                n.setTexScale(TextureStage.getDefault(), ts[0], ts[1])
            if landmark:
                n.setTag("landmark", "1")
            if glow:
                n.setLightOff()
            return n

        base = self._ground(self.slab(600.0, 460.0, 3.80, (0.48, 0.48, 0.50, 1), -1580.0, -20.0, -3.0))
        base.setTexture(conc_t); base.setTexScale(TextureStage.getDefault(), PAVE_TEX_SCALE, PAVE_TEX_SCALE)
        for (wx, wy, ww, wd) in ((-1879.5, -20.0, 1.2, 460.0), (-1580.0, 209.5, 600.0, 1.2), (-1580.0, -249.5, 600.0, 1.2)):
            part(ww, wd, 4.02, (0.52, 0.52, 0.54, 1), wx, wy, -3.0, conc_t)
            self._ext_solids.append((wx - ww / 2, wx + ww / 2, wy - wd / 2, wy + wd / 2, -3.0, 1.6, wx, wy))

        for cx, ww in ((-1310.0, 18.0), (-1580.0, 22.0), (-1850.0, 18.0)):
            rd = self._ground(self.slab(ww, 318.0, 0.85, asphalt, cx, -10.0, 0.0))
            rd.setTexture(road_t); rd.setTag("road", "1")
            for ya, yb in ((-151.0, -23.0), (2.0, 131.0)):
                self._ground(self.slab(0.22, yb - ya - 4.0, 0.02, yellow, cx, (ya + yb) * 0.5, 0.855))
        ew_spans = ((-1301.0, -1280.0), (-1569.0, -1319.0), (-1841.0, -1591.0))
        for xa, xb in ew_spans:
            sw_len, scx = xb - xa, (xa + xb) * 0.5
            for cy, wd in ((-10.5, 25.0), (140.0, 18.0), (-160.0, 18.0)):
                if xa == -1301.0 and cy != -10.5:
                    continue
                rd = self._ground(self.slab(sw_len, wd, 0.85, asphalt, scx, cy, 0.0))
                rd.setTexture(road_t); rd.setTag("road", "1")
                self._ground(self.slab(sw_len - 4.0, 0.20, 0.02, yellow, scx, cy, 0.855))
                self._ground(self.slab(sw_len - 4.0, 0.14, 0.02, white, scx, cy - wd * 0.24, 0.855))
                self._ground(self.slab(sw_len - 4.0, 0.14, 0.02, white, scx, cy + wd * 0.24, 0.855))

        for ix, hw_x in ((-1310.0, 10.5), (-1580.0, 12.5), (-1850.0, 10.5)):
            for iy, hw_y in ((-10.5, 13.5), (140.0, 10.0), (-160.0, 10.0)):
                for st in range(-3, 4):
                    self._ground(self.slab(2.6, 0.5, 0.02, white, ix - hw_x - 1.5, iy + st * 2.2, 0.858))
                    self._ground(self.slab(2.6, 0.5, 0.02, white, ix + hw_x + 1.5, iy + st * 2.2, 0.858))
                    self._ground(self.slab(0.5, 2.6, 0.02, white, ix + st * 2.2, iy - hw_y - 1.5, 0.858))
                    self._ground(self.slab(0.5, 2.6, 0.02, white, ix + st * 2.2, iy + hw_y + 1.5, 0.858))

        blocks = [
            (-1569.0, -1319.0, 2.0, 131.0), (-1841.0, -1591.0, 2.0, 131.0),
            (-1569.0, -1319.0, -151.0, -23.0), (-1841.0, -1591.0, -151.0, -23.0),
            (-1569.0, -1319.0, 149.0, 208.0), (-1841.0, -1591.0, 149.0, 208.0),
            (-1569.0, -1319.0, -248.0, -169.0), (-1841.0, -1591.0, -248.0, -169.0),
        ]
        for (bx0, bx1, by0, by1) in blocks:
            sw = self._ground(self.slab(bx1 - bx0, by1 - by0, 0.22, (0.78, 0.76, 0.72, 1), (bx0 + bx1) * 0.5, (by0 + by1) * 0.5, 0.80))
            sw.setTexture(conc_t); sw.setTexScale(TextureStage.getDefault(), PAVE_TEX_SCALE, PAVE_TEX_SCALE)
        for by0, by1 in ((4.8, 208.0), (-248.0, -25.8)):
            sw = self._ground(self.slab(21.0, by1 - by0, 0.22, (0.78, 0.76, 0.72, 1), -1290.5, (by0 + by1) * 0.5, 0.80))
            sw.setTexture(conc_t); sw.setTexScale(TextureStage.getDefault(), PAVE_TEX_SCALE, PAVE_TEX_SCALE)

        for ix, hw_x in ((-1310.0, 11.0), (-1580.0, 13.0), (-1850.0, 11.0)):
            for iy, hw_y in ((-10.5, 14.0), (140.0, 11.0), (-160.0, 11.0)):
                for sx, sy in ((-1.0, -1.0), (1.0, 1.0)):
                    px, py = ix + sx * hw_x, iy + sy * hw_y
                    self.slab(0.30, 0.30, 6.2, steel, px, py, 1.02)
                    self.slab(0.18, 6.5, 0.18, steel, px, py - sy * 3.0, 7.05)
                    self.slab(0.45, 0.35, 1.25, (0.12, 0.12, 0.14, 1), px, py - sy * 5.2, 6.0)
                    for li, lc in enumerate(((1.0, 0.18, 0.12, 1), (0.98, 0.78, 0.12, 1), (0.14, 0.90, 0.28, 1))):
                        is_lit = (li == 0 and sy < 0) or (li == 2 and sy > 0)
                        c_use = lc if is_lit else (0.14, 0.14, 0.16, 1)
                        lb = make_box(0.24, 0.40, 0.24, c_use)
                        lb.reparentTo(self.statics); lb.setPos(px, py - sy * 5.2, 6.90 - li * 0.36)
                        if is_lit:
                            lb.setLightOff()
                        lb.setTag("nosolid", "1")
                if hasattr(self, "_add_ground_light"):
                    self._add_ground_light(ix, iy, 0.88, 13.0, (1.0, 0.78, 0.45, 0.36))

        def rooftop_props(cx, cy, top_z, w, d, water_tower=True, landmark=False):
            if water_tower:
                wx_, wy_ = cx + w * 0.24, cy + d * 0.22
                for lx in (-0.9, 0.9):
                    for ly in (-0.9, 0.9):
                        _leg = self.slab(0.18, 0.18, 2.2, steel, wx_ + lx, wy_ + ly, top_z)
                        if landmark:
                            _leg.setTag("landmark", "1")
                tk = make_cylinder(1.3, 2.6, (0.48, 0.34, 0.22, 1), 10)
                tk.reparentTo(self.statics); tk.setPos(wx_, wy_, top_z + 2.2)
                if landmark:
                    tk.setTag("landmark", "1")
                cn = make_cone(1.4, 1.1, (0.36, 0.26, 0.18, 1), 10)
                cn.reparentTo(self.statics); cn.setPos(wx_, wy_, top_z + 4.8)
                if landmark:
                    cn.setTag("landmark", "1")
            else:
                part(2.6, 1.8, 1.2, (0.62, 0.64, 0.66, 1), cx - w * 0.2, cy, top_z, conc_t, landmark=landmark)

        def ground_arcade(cx, cy, w, d, h_arc, tex, col, landmark=True):
            part(w - 0.8, d - 0.8, h_arc, (0.14, 0.18, 0.24, 1), cx, cy, 1.02, t_met, (1.5, 1.0), landmark=landmark)
            for sx in (-1, -0.33, 0.33, 1):
                for sy in (-1, 1):
                    part(1.3, 1.3, h_arc, col, cx + sx * (w * 0.46), cy + sy * (d * 0.46), 1.02, tex, landmark=landmark)
            part(w + 1.0, d + 1.0, 1.1, col, cx, cy, 1.02 + h_arc, conc_t, landmark=landmark)

        # إصلاح أساسي: إنزال قاعدة الجزيرة تحت الطرق والأرصفة (top = -0.75 بدلاً من +1.05!)
        sky_base = self.slab(602.0, 462.0, 2.4, (0.28, 0.30, 0.34, 1), -1580.0, -20.0, -3.15)
        sky_base.setTag("landmark", "1"); sky_base.setTag("nosolid", "1")

        cx, cy = -1445.0, 68.0
        ground_arcade(cx, cy, 56.0, 56.0, 8.0, t_lime, (0.82, 0.78, 0.72, 1))
        part(52.0, 52.0, 18.0, (0.82, 0.78, 0.72, 1), cx, cy, 10.1, t_lime, (2.2, 0.9), landmark=True)
        part(42.0, 42.0, 26.0, (0.84, 0.80, 0.74, 1), cx, cy, 28.1, t_lime, (1.8, 1.3), landmark=True)
        part(32.0, 34.0, 102.0, (0.86, 0.82, 0.76, 1), cx, cy, 54.1, t_lime, (1.4, 4.5), landmark=True)
        part(24.0, 26.0, 24.0, (0.86, 0.82, 0.76, 1), cx, cy, 156.1, t_lime, (1.2, 1.2), landmark=True)
        part(15.0, 16.0, 12.0, (0.82, 0.80, 0.78, 1), cx, cy, 180.1, t_lime, (0.8, 0.6), landmark=True)
        sp_e = make_cylinder(0.65, 36.0, (0.82, 0.84, 0.88, 1), 8)
        sp_e.reparentTo(self.statics); sp_e.setPos(cx, cy, 192.1); sp_e.setTag("landmark", "1")
        if getattr(self, "_night_lights", None) is not None:
            bc = make_box(1.6, 1.6, 1.6, (1.0, 0.20, 0.15, 1))
            bc.reparentTo(self._night_lights); bc.setPos(cx, cy, 228.5)
        self._ext_solids.append((cx - 28, cx + 28, cy - 28, cy + 28, 1.0, 195.0, cx, cy))

        cx, cy = -1370.0, 86.0
        ground_arcade(cx, cy, 48.0, 30.0, 8.0, t_met, (0.68, 0.70, 0.74, 1))
        part(46.0, 26.0, 108.0, (0.72, 0.78, 0.84, 1), cx, cy, 10.1, t_met, (1.6, 4.0), landmark=True)
        part(34.0, 30.0, 104.0, (0.70, 0.76, 0.82, 1), cx, cy, 10.1, t_met, (1.4, 3.8), landmark=True)
        part(46.5, 28.0, 4.5, (0.20, 0.24, 0.30, 1), cx, cy, 118.1, t_dark, landmark=True)
        part(14.0, 1.2, 3.2, (0.20, 0.88, 0.96, 1), cx, cy - 13.5, 118.6, glow=True, landmark=True)
        self._ext_solids.append((cx - 24, cx + 24, cy - 15, cy + 15, 1.0, 122.0, cx, cy))

        cx, cy = -1518.0, 86.0
        ground_arcade(cx, cy, 36.0, 36.0, 8.0, t_class, (0.78, 0.74, 0.66, 1))
        part(36.0, 36.0, 18.0, (0.78, 0.74, 0.66, 1), cx, cy, 10.1, t_class, (1.8, 0.9), landmark=True)
        part(30.0, 30.0, 88.0, (0.68, 0.76, 0.84, 1), cx, cy, 28.1, t_met, (1.2, 3.5), landmark=True)
        for z_x in (34.0, 56.0, 78.0, 100.0):
            part(30.6, 30.6, 1.2, (0.76, 0.80, 0.84, 1), cx, cy, z_x, conc_t, landmark=True)
        self._ext_solids.append((cx - 18, cx + 18, cy - 18, cy + 18, 1.0, 116.0, cx, cy))

        cx, cy = -1444.0, -86.0
        self._ground(self.slab(94.0, 72.0, 0.06, grass_c, cx, cy, 1.02))
        self._ground(self.slab(94.0, 6.0, 0.08, (0.76, 0.74, 0.70, 1), cx, cy, 1.02))
        self._ground(self.slab(6.0, 72.0, 0.08, (0.76, 0.74, 0.70, 1), cx, cy, 1.02))
        part(40.0, 22.0, 13.5, (0.90, 0.86, 0.76, 1), cx, cy, 1.08, t_class, (2.2, 0.9))
        for px_c in (-16, -10, -4, 4, 10, 16):
            part(1.1, 1.2, 13.5, (0.94, 0.90, 0.80, 1), cx + px_c, cy + 11.4, 1.08, conc_t)
        part(41.5, 23.5, 1.2, (0.86, 0.82, 0.72, 1), cx, cy, 14.58, conc_t)
        part(18.0, 14.0, 4.5, (0.90, 0.86, 0.76, 1), cx, cy, 15.78, t_class)
        cup = make_cylinder(3.2, 7.5, (0.94, 0.90, 0.80, 1), 12)
        cup.reparentTo(self.statics); cup.setPos(cx, cy, 20.28)
        dm = make_cone(3.4, 3.8, (0.42, 0.56, 0.48, 1), 12)
        dm.reparentTo(self.statics); dm.setPos(cx, cy, 27.78)
        for tx_t, ty_t in ((-40, -28), (-40, 28), (40, -28), (40, 28), (-28, 28), (28, 28), (-28, -28), (28, -28)):
            tr = make_cylinder(0.45, 3.5, (0.40, 0.28, 0.18, 1), 7)
            tr.reparentTo(self.statics); tr.setPos(cx + tx_t, cy + ty_t, 1.08)
            cn_t = make_ellipsoid(3.4, 3.4, 3.8, (0.28, 0.46, 0.20, 1), segs=10, rings=6)
            cn_t.reparentTo(self.statics); cn_t.setPos(cx + tx_t, cy + ty_t, 6.2)
        self._ext_solids.append((cx - 20, cx + 20, cy - 11, cy + 11, 1.0, 28.0, cx, cy))

        cx, cy = -1524.0, -114.0
        ground_arcade(cx, cy, 36.0, 36.0, 8.0, t_goth, (0.80, 0.78, 0.74, 1))
        part(34.0, 34.0, 74.0, (0.82, 0.80, 0.76, 1), cx, cy, 10.1, t_goth, (1.8, 3.6), landmark=True)
        part(22.0, 22.0, 68.0, (0.84, 0.82, 0.78, 1), cx, cy, 84.1, t_goth, (1.2, 3.2), landmark=True)
        pyr = make_cone(15.5, 22.0, (0.34, 0.56, 0.48, 1), 4)
        pyr.reparentTo(self.statics); pyr.setPos(cx, cy, 152.1); pyr.setH(45.0); pyr.setTag("landmark", "1")
        self._ext_solids.append((cx - 18, cx + 18, cy - 18, cy + 18, 1.0, 174.0, cx, cy))

        cx, cy = -1366.0, -112.0
        ground_arcade(cx, cy, 34.0, 34.0, 8.5, t_dark, (0.24, 0.26, 0.30, 1))
        part(28.0, 28.0, 128.0, (0.90, 0.90, 0.92, 1), cx, cy, 10.6, t_dark, (0.32, 0.28), landmark=True)
        for sx in (-13.5, 13.5):
            for sy in (-13.5, 13.5):
                part(3.2, 3.2, 138.0, (0.22, 0.23, 0.26, 1), cx + sx, cy + sy, 10.6, conc_t, landmark=True)
        self._ext_solids.append((cx - 17, cx + 17, cy - 17, cy + 17, 1.0, 148.0, cx, cy))

        cx, cy = -1710.0, 74.0
        ground_arcade(cx, cy, 58.0, 36.0, 9.0, t_class, (0.88, 0.84, 0.74, 1))
        part(56.0, 34.0, 56.0, (0.88, 0.84, 0.74, 1), cx, cy, 11.1, t_class, (2.6, 2.4), landmark=True)
        part(18.0, 18.0, 28.0, (0.90, 0.86, 0.76, 1), cx, cy, 67.1, t_class, (1.0, 1.2), landmark=True)
        part(11.0, 11.0, 16.0, (0.92, 0.88, 0.78, 1), cx, cy, 95.1, t_class, landmark=True)
        sp_m = make_cylinder(0.6, 14.0, (0.42, 0.56, 0.48, 1), 8)
        sp_m.reparentTo(self.statics); sp_m.setPos(cx, cy, 111.1); sp_m.setTag("landmark", "1")
        self._ext_solids.append((cx - 29, cx + 29, cy - 18, cy + 18, 1.0, 112.0, cx, cy))

        sj_spots = [
            (-1544.0, 22.0, 28.0, 22.0, 88.0, 0, False),
            (-1544.0, -42.0, 28.0, 22.0, 95.0, 1, False),
            (-1616.0, 22.0, 26.0, 26.0, 78.0, 2, True),
            (-1616.0, -42.0, 28.0, 24.0, 110.0, 3, False),
        ]
        for (sx, sy, sw, sd, sh, b_i, is_cyl) in sj_spots:
            ground_arcade(sx, sy, sw, sd, 7.0, t_brown, (0.72, 0.58, 0.48, 1))
            if is_cyl:
                cyl_t = make_cylinder(sw * 0.46, sh, (0.95, 0.95, 0.98, 1), 16)
                cyl_t.reparentTo(self.statics); cyl_t.setPos(sx, sy, 9.1)
                cyl_t.setTexture(self._get_ny_billboard_tex(b_i)); cyl_t.setLightOff(); cyl_t.setTag("landmark", "1")
            else:
                part(sw * 0.88, sd * 0.88, sh, (0.78, 0.74, 0.70, 1), sx, sy, 9.1, t_brown, (1.4, 3.8), landmark=True)
                for k in range(3):
                    bz = 14.0 + k * 14.0
                    bb = self._get_ny_billboard_tex(b_i + k)
                    bw_y, bd_x = sw * 0.72, sd * 0.72
                    part(bw_y, 0.4, 11.0, (1, 1, 1, 1), sx, sy + sd * 0.45, bz, bb, (4.0 / bw_y, 4.0 / 11.0), glow=True, landmark=True)
                    part(bw_y, 0.4, 11.0, (1, 1, 1, 1), sx, sy - sd * 0.45, bz, bb, (4.0 / bw_y, 4.0 / 11.0), glow=True, landmark=True)
                    part(0.4, bd_x, 11.0, (1, 1, 1, 1), sx + sw * 0.45, sy, bz, bb, (4.0 / bd_x, 4.0 / 11.0), glow=True, landmark=True)
                    part(0.4, bd_x, 11.0, (1, 1, 1, 1), sx - sw * 0.45, sy, bz, bb, (4.0 / bd_x, 4.0 / 11.0), glow=True, landmark=True)
            self._ext_solids.append((sx - sw / 2, sx + sw / 2, sy - sd / 2, sy + sd / 2, 1.0, sh + 9.0, sx, sy))

        mid_plots = [
            (-1370, 22, 42, 26, 36, t_brown, True), (-1495, 22, 36, 26, 44, t_class, False),
            (-1370, -44, 42, 26, 38, t_brown, True), (-1670, 22, 36, 26, 52, t_brown, True),
            (-1795, 24, 36, 26, 42, t_class, False), (-1795, 84, 34, 34, 115, t_brown, True),
            (-1715, -92, 46, 34, 120, t_met, False), (-1795, -92, 36, 34, 64, t_brown, True),
            (-1685, -44, 38, 26, 46, t_class, False),
            (-1380, 178, 42, 34, 62, t_brown, True), (-1485, 178, 44, 34, 96, t_lime, False),
            (-1670, 178, 44, 34, 84, t_dark, False), (-1780, 178, 42, 34, 54, t_brown, True),
            (-1380, -206, 42, 34, 58, t_brown, True), (-1485, -206, 44, 34, 108, t_goth, False),
            (-1670, -206, 44, 34, 72, t_class, False), (-1780, -206, 42, 34, 92, t_met, False),
        ]
        for idx_m, (mx, my, mw, md, mh, mtex, wt) in enumerate(mid_plots):
            ground_arcade(mx, my, mw, md, 6.5, mtex, (0.76, 0.72, 0.68, 1), landmark=(mh > 80))
            part(mw - 1.2, md - 1.2, mh, (0.90, 0.88, 0.86, 1), mx, my, 8.6, mtex, (1.8, max(1.5, mh / 24.0)), landmark=(mh > 80))
            part(mw, md, 1.1, (0.68, 0.66, 0.62, 1), mx, my, 8.6 + mh, conc_t, landmark=(mh > 80))
            rooftop_props(mx, my, 9.7 + mh, mw, md, water_tower=wt, landmark=(mh > 80))
            if mtex is t_brown:
                face_s = 1.0 if my < -10.5 else -1.0
                y_face = my + face_s * (md * 0.5)
                if mh <= 65.0:
                    self._add_ny_fire_escape(mx - mw * 0.18, y_face, mw, min(mh, 30.0), 8.6, facing=face_s)
                # مدخل Brownstone حجري بدرج أمامي
                for st in range(3):
                    self.slab(3.6, 0.55, 0.28 * (3 - st), (0.58, 0.42, 0.34, 1.0), mx, y_face + face_s * (0.30 + st * 0.52), 1.02).setTag("nosolid", "1")
            if idx_m == 5:
                for sx_r in (-8.0, 8.0):
                    part(0.3, 14.0, 9.0, steel, mx + sx_r, my, 9.7 + mh)
                part(16.0, 14.0, 0.3, steel, mx, my, 18.7 + mh)
                part(mw * 0.6, 0.4, 22.0, (1, 1, 1, 1), mx, my - md * 0.5, 22.0, self._get_ny_billboard_tex(4), (4.0 / (mw * 0.6), 4.0 / 22.0), glow=True)
            self._ext_solids.append((mx - mw / 2, mx + mw / 2, my - md / 2, my + md / 2, 1.0, 9.7 + mh, mx, my))

        occ_rects = [(s[0] - 1.5, s[1] + 1.5, s[2] - 1.5, s[3] + 1.5) for s in self._ext_solids if s[1] < -1280.0]
        occ_rects.append((-1488.0, -1400.0, -120.0, -52.0))

        def _is_free(x0, x1, y0, y1):
            return not any(x1 > ox0 and x0 < ox1 and y1 > oy0 and y0 < oy1 for (ox0, ox1, oy0, oy1) in occ_rects)

        fill_texs = (t_brown, t_class, t_lime, t_goth, t_dark)
        fi = [0]
        self._ny_roads = []

        def street(x0, x1, y0, y1):
            n = self._ground(self.slab(x1 - x0 - 2.0, y1 - y0 - 2.0, 0.03, asphalt, (x0 + x1) / 2.0, (y0 + y1) / 2.0, 1.022))
            n.setTexture(road_t)
            n.setTag("road", "1")
            for k in range(int((x1 - x0) // 10)):
                self._ground(self.slab(3.0, 0.16, 0.02, white, x0 + 6.0 + k * 10.0, (y0 + y1) / 2.0, 1.042))
            self._ny_roads.append((x0, x1, y0, y1))

        def giant(fx, fy, fw, fd):
            ft = fill_texs[fi[0] % len(fill_texs)]
            core = max(0.0, 1.0 - math.hypot(fx + 1580.0, fy + 20.0) / 360.0)
            fh = rng.uniform(70.0, 160.0) + core * rng.uniform(70.0, 200.0)
            kind = fi[0] % 4
            col = rng.choice(((0.88, 0.86, 0.84, 1), (0.80, 0.84, 0.90, 1), (0.90, 0.84, 0.76, 1), (0.74, 0.78, 0.84, 1), (0.86, 0.80, 0.80, 1)))
            ground_arcade(fx, fy, fw, fd, 7.0, ft, (0.76, 0.72, 0.68, 1), landmark=True)
            ph = rng.uniform(14.0, 26.0)
            part(fw - 0.6, fd - 0.6, ph, (0.78, 0.74, 0.70, 1), fx, fy, 8.1, ft, (1.5, max(1.2, ph / 16.0)), landmark=True)
            z = 8.1 + ph
            sw, sd = fw * 0.86, fd * 0.86
            part(sw, sd, fh, col, fx, fy, z, ft, (1.4, max(1.2, fh / 18.0)), landmark=True)
            z += fh
            part(sw + 0.8, sd + 0.8, 1.0, (0.68, 0.66, 0.62, 1), fx, fy, z, t_class, landmark=True)
            z += 1.0
            if kind in (0, 2):
                for tw_, th_ in ((0.70, 0.18), (0.46, 0.14)):
                    h_ = fh * th_
                    part(sw * tw_, sd * tw_, h_, col, fx, fy, z, ft, (1.4, max(1.2, h_ / 18.0)), landmark=True)
                    z += h_
                sp = make_cylinder(0.6, rng.uniform(14.0, 30.0), (0.80, 0.82, 0.86, 1.0), 8)
                sp.reparentTo(self.statics)
                sp.setPos(fx, fy, z)
                sp.setTag("landmark", "1")
                sp.setTag("nosolid", "1")
            elif kind == 1:
                part(sw * 0.62, sd * 0.62, 0.8, (0.22, 0.22, 0.25, 1), fx, fy, z, t_dark, landmark=True)
                part(sw * 0.22, sd * 0.22, 6.0, (0.70, 0.70, 0.72, 1), fx + sw * 0.28, fy, z, t_class, landmark=True)
            else:
                h_ = fh * 0.12
                part(sw * 0.66, sd * 0.66, h_, (0.62, 0.72, 0.82, 1), fx, fy, z, t_dark, (1.4, max(1.2, h_ / 18.0)), landmark=True)
                z += h_
                part(1.2, 1.2, 16.0, (0.82, 0.84, 0.88, 1), fx, fy, z, t_class, landmark=True)
                z += 16.0
            self._ext_solids.append((fx - fw / 2.0, fx + fw / 2.0, fy - fd / 2.0, fy + fd / 2.0, 1.0, z, fx, fy))
            occ_rects.append((fx - fw / 2.0 - 0.3, fx + fw / 2.0 + 0.3, fy - fd / 2.0 - 0.3, fy + fd / 2.0 + 0.3))
            fi[0] += 1

        for (bx0, bx1, by0, by1) in blocks:
            ry = by0 + 2.0
            while ry < by1 - 24.0:
                depth = rng.uniform(34.0, 56.0)
                if by1 - 2.0 - (ry + depth) < 30.0:
                    depth = by1 - 2.0 - ry
                y0, y1 = ry, ry + depth
                cuts = sorted((max(o[0], bx0 + 2.0), min(o[1], bx1 - 2.0)) for o in occ_rects
                              if o[3] > y0 and o[2] < y1 and o[1] > bx0 + 2.0 and o[0] < bx1 - 2.0)
                spans, cur = [], bx0 + 2.0
                for (a_, b_) in cuts:
                    if a_ - cur >= 24.0:
                        spans.append((cur, a_))
                    cur = max(cur, b_)
                if (bx1 - 2.0) - cur >= 24.0:
                    spans.append((cur, bx1 - 2.0))
                for (sa, sb) in spans:
                    span = sb - sa
                    n = max(1, int(round(span / 48.0)))
                    while span / n > 80.0:
                        n += 1
                    ws = [rng.uniform(0.8, 1.25) for _ in range(n)]
                    tot, xx = sum(ws), sa
                    for k in range(n):
                        fw = span * ws[k] / tot
                        giant(xx + fw / 2.0, (y0 + y1) / 2.0, fw, depth)
                        xx += fw
                ry = y1
                if ry < by1 - 28.0 and _is_free(bx0 + 2.0, bx1 - 2.0, ry, ry + 12.0):
                    street(bx0 + 2.0, bx1 - 2.0, ry, ry + 12.0)
                    occ_rects.append((bx0, bx1, ry, ry + 12.0))
                    ry += 12.0

        for ax in range(-1820, -1330, 50):
            for ay, ady in ((-24.5, 2.2), (3.5, -2.2)):
                self.slab(0.24, 0.24, 7.5, steel, float(ax), ay, 1.02)
                self.slab(0.16, 2.2, 0.16, steel, float(ax), ay + ady * 0.5, 8.4)
                if getattr(self, "_night_lights", None) is not None:
                    bl = make_box(0.35, 0.50, 0.07, (1.0, 0.88, 0.45, 1.0))
                    bl.reparentTo(self._night_lights); bl.setPos(float(ax), ay + ady, 8.32)
                if hasattr(self, "_add_ground_light"):
                    self._add_ground_light(float(ax), ay + ady * 1.5, 0.88, 9.0, (1.0, 0.72, 0.30, 0.40))
            if ax % 100 == -20:
                for ty_a in (-25.2, 4.2):
                    tr = make_cylinder(0.32, 2.6, (0.40, 0.28, 0.18, 1), 6)
                    tr.reparentTo(self.statics); tr.setPos(float(ax) + 18.0, ty_a, 1.02)
                    cn = make_ellipsoid(2.4, 2.4, 2.6, (0.26, 0.44, 0.18, 1), segs=8, rings=5)
                    cn.reparentTo(self.statics); cn.setPos(float(ax) + 18.0, ty_a, 4.8)

    def build_port(self):
        X0, X1 = HX, WORLD_MAX_X
        rng = random.Random(4242)

        def T(name, key, rgb, var=0.05, grid=False):
            t = self._lib_tex(name)
            return t if t is not None else self._proc_tex(key, rgb, var, grid)

        conc_t = T("concrete_worn.png", "port_conc", (0.62, 0.62, 0.60), 0.05, True)
        cont_t = T("corrugated_white.png", "port_cont", (0.72, 0.72, 0.74), 0.04, True)
        wood_t = T("wood_old.png", "port_wood", (0.55, 0.40, 0.26), 0.06)
        metal_t = T("metal_painted.png", "port_metal", (0.55, 0.58, 0.62), 0.04)
        p_road = find_file("road.png")
        road_t = self.loader.loadTexture(Filename.fromOsSpecific(p_road)) if p_road else self._proc_tex("road", (0.18, 0.18, 0.20), 0.05)
        asphalt, curb, white = (0.20, 0.20, 0.21, 1), (0.72, 0.72, 0.72, 1), (0.95, 0.95, 0.95, 1)
        steel, dark = (0.30, 0.32, 0.35, 1), (0.10, 0.11, 0.13, 1)

        def blk(w, d, h, color, x, y, z=1.0, tex=None, ts=None, solid=True, hpr=None, landmark=False):
            n = self.slab(w, d, h, color, x, y, z, hpr=hpr)
            n.setTag("nosolid", "1")
            if landmark:
                n.setTag("landmark", "1")
            if tex is not None:
                n.setTexture(tex)
                if ts:
                    n.setTexScale(TextureStage.getDefault(), ts[0], ts[1])
            if solid:
                self._ext_solids.append((x - w / 2.0, x + w / 2.0, y - d / 2.0, y + d / 2.0, z, z + h, x, y))
            return n

        def cyl(r, h, color, x, y, z, solid=False):
            n = make_cylinder(r, h, color, 10)
            n.reparentTo(self.statics)
            n.setPos(x, y, z)
            n.setTag("nosolid", "1")
            if solid:
                self._ext_solids.append((x - r, x + r, y - r, y + r, z, z + h, x, y))
            return n

        def bar(x, y0, z0, y1, z1, t, color, landmark=False):
            ln = math.hypot(y1 - y0, z1 - z0)
            ang = math.degrees(math.atan2(z1 - z0, y1 - y0))
            return blk(t, ln, t, color, x, (y0 + y1) / 2.0, (z0 + z1) / 2.0 - t / 2.0, solid=False, hpr=(0, ang, 0), landmark=landmark)

        cx_p = X0 + PORT_LEN / 2.0
        rd = self._ground(self.slab(PORT_LEN, 19.0, 0.85, asphalt, cx_p, -10.5, 0.0))
        rd.setTexture(road_t)
        rd.setTag("road", "1")
        for yy in (-1.15, -19.85):
            self._ground(self.slab(PORT_LEN, 0.3, 0.16, curb, cx_p, yy, 0.85)).setTexture(conc_t)
        for k in range(int(PORT_LEN // 8)):
            lx_p = X0 + 4 + k * 8
            self._ground(self.slab(8.0, 0.16, 0.02, (0.95, 0.82, 0.28, 1), lx_p, -10.5, 0.855))
            self._ground(self.slab(2.4, 0.14, 0.02, white, lx_p, -5.75, 0.855))
            self._ground(self.slab(2.4, 0.14, 0.02, white, lx_p, -15.25, 0.855))
        q = self._ground(self.slab(PORT_LEN, 21.0, 1.0, (0.70, 0.70, 0.68, 1), cx_p, 9.5, 0.0))
        q.setTexture(conc_t)
        q.setTexScale(TextureStage.getDefault(), 0.40, 0.40)
        yd = self._ground(self.slab(PORT_LEN, 38.0, 1.0, (0.64, 0.64, 0.62, 1), cx_p, -39.0, 0.0))
        yd.setTexture(conc_t)
        yd.setTexScale(TextureStage.getDefault(), 0.40, 0.40)
        blk(0.6, 15.0, 1.0, (0.62, 0.62, 0.60, 1), X0 + 0.3, 12.5, 0.0, conc_t, (0.5, 0.5))

        blk(PORT_LEN, 0.5, 0.35, (0.55, 0.55, 0.52, 1), cx_p, 19.75, 1.0, conc_t, (0.5, 0.5))
        for x in range(int(X0) + 14, int(X1) - 8, 14):
            cyl(0.32, 0.62, dark, float(x), 18.6, 1.0, solid=True)
            cyl(0.42, 0.12, steel, float(x), 18.6, 1.55)
        for x in range(int(X0) + 4, int(X1) - 4, 5):
            blk(0.12, 0.12, 1.05, steel, float(x), 18.9, 1.0, solid=False)
        for z in (1.45, 0.95):
            blk(PORT_LEN - 8, 0.07, 0.07, steel, cx_p, 18.9, z, solid=False)

        for x in range(int(X0) + 2, int(X1), 4):
            blk(0.12, 0.12, 2.4, steel, float(x), -58.0, 1.0, solid=False)
        for z in (1.1, 2.0, 3.3):
            blk(PORT_LEN, 0.06, 0.06, steel, cx_p, -58.0, z, solid=False)
        for k in range(int(PORT_LEN // 50)):
            self._ext_solids.append((X0 + k * 50.0, X0 + (k + 1) * 50.0, -58.3, -57.7, 1.0, 3.4, X0 + k * 50.0 + 25.0, -58.0))
        for k in range(int(PORT_LEN // 8)):
            m = blk(8.0, 0.02, 2.2, (0.55, 0.58, 0.60, 0.22), X0 + 4 + k * 8, -58.0, 1.1, solid=False)
            m.setTransparency(TransparencyAttrib.MAlpha)
        ex_ = X1 - 1.0
        for y in range(-58, 20, 4):
            blk(0.12, 0.12, 2.4, steel, ex_, float(y), 1.0, solid=False)
        for z in (1.1, 2.0, 3.3):
            blk(0.06, 78.0, 0.06, steel, ex_, -19.0, z, solid=False)
        self._ext_solids.append((ex_ - 0.3, ex_ + 0.3, -58.0, 20.0, 1.0, 3.4, ex_, -19.0))
        for gy in (-20.4, -0.6):
            blk(0.8, 0.8, 4.4, (0.60, 0.58, 0.55, 1), X1 - 3.0, gy, 0.85, conc_t, (0.5, 0.5), solid=False)
        for k in range(19):
            blk(0.12, 0.12, 3.2, steel, X1 - 3.0, -19.5 + k * 1.0, 0.85, solid=False)
        blk(0.2, 20.0, 0.18, steel, X1 - 3.0, -10.5, 2.4, solid=False)
        self._ext_solids.append((X1 - 3.3, X1 - 2.7, -20.0, -1.0, 0.85, 3.6, X1 - 3.0, -10.5))

        for (x, y) in [(X0 + 40, -3.0), (X0 + 100, -3.0), (X0 + 160, -3.0), (X0 + 220, -3.0), (X0 + 280, -3.0),
                       (X0 + 90.5, -30.0), (X0 + 160.0, -30.0), (X0 + 231.5, -30.0)]:
            blk(0.5, 0.5, 24.0, steel, x, y, 1.0)
            blk(6.0, 0.3, 0.3, steel, x, y, 24.5, solid=False)
            gl = self.statics.attachNewNode("port_flood")
            gl.setLightOff()
            gl.setTag("nosolid", "1")
            for k in range(-2, 3):
                b = make_box(0.9, 0.5, 0.5, (1.0, 0.96, 0.80, 1))
                b.reparentTo(gl)
                b.setPos(x + k * 1.15, y - 0.1, 24.8)

        cols = [(0.70, 0.12, 0.10, 1), (0.10, 0.25, 0.55, 1), (0.12, 0.42, 0.22, 1), (0.66, 0.32, 0.12, 1),
                (0.86, 0.58, 0.10, 1), (0.74, 0.76, 0.78, 1), (0.50, 0.14, 0.32, 1)]

        def stack(x, y, n):
            col = rng.choice(cols)
            for k in range(n):
                blk(6.1, 2.45, 2.6, col, x, y, 1.0 + 2.6 * k, cont_t, (0.55, 0.50), solid=False)
            self._ext_solids.append((x - 3.05, x + 3.05, y - 1.22, y + 1.22, 1.0, 1.0 + 2.6 * n, x, y))

        for x0_, x1_, rows in ((X0 + 6, X0 + 86, (-27.5, -30.0, -32.5, -43.5, -46.0, -48.5, -51.0)),
                               (X0 + 238, X0 + 296, (-27.5, -30.0, -32.5, -43.5, -46.0, -48.5, -51.0))):
            for y in rows:
                x = x0_ + 3.05
                while x + 3.05 <= x1_:
                    stack(x, y, rng.choice((1, 2, 2, 3, 3, 4)))
                    x += 6.2
        for (a, b) in ((X0 + 12, X0 + 42), (X0 + 76, X0 + 116), (X0 + 160, X0 + 200), (X0 + 244, X0 + 292)):
            for y in (10.0, 12.6):
                x = a + 3.05
                while x + 3.05 <= b:
                    stack(x, y, rng.choice((1, 2, 3)))
                    x += 6.2

        crane_c, boom_c = (0.12, 0.34, 0.66, 1), (0.82, 0.18, 0.12, 1)
        for cx in (X0 + 58.0, X0 + 140.0, X0 + 222.0):
            for lx in (-9.5, 9.5):
                for ly in (2.0, 18.0):
                    blk(1.6, 1.6, 34.0, crane_c, cx + lx, ly, 1.0, landmark=True)
            blk(1.4, 17.0, 1.8, crane_c, cx - 9.5, 10.0, 28.0, solid=False, landmark=True)
            blk(1.4, 17.0, 1.8, crane_c, cx + 9.5, 10.0, 28.0, solid=False, landmark=True)
            for ly in (2.0, 18.0):
                blk(20.6, 1.4, 1.8, crane_c, cx, ly, 28.0, solid=False, landmark=True)
            for lx in (-9.5, 9.5):
                bar(cx + lx, 2.0, 1.0, 10.0, 28.0, 0.5, steel, landmark=True)
                bar(cx + lx, 18.0, 1.0, 10.0, 28.0, 0.5, steel, landmark=True)
            blk(3.4, 76.0, 2.6, boom_c, cx, 24.0, 35.0, solid=False, landmark=True)
            blk(2.0, 2.0, 15.0, crane_c, cx, 4.0, 37.6, solid=False, landmark=True)
            bar(cx - 0.8, 4.0, 52.0, 58.0, 36.5, 0.5, steel, landmark=True)
            bar(cx + 0.8, 4.0, 52.0, 58.0, 36.5, 0.5, steel, landmark=True)
            bar(cx - 0.8, 4.0, 52.0, -10.0, 36.5, 0.5, steel, landmark=True)
            bar(cx + 0.8, 4.0, 52.0, -10.0, 36.5, 0.5, steel, landmark=True)
            blk(5.0, 6.0, 3.2, (0.80, 0.80, 0.82, 1), cx, 0.0, 33.0, solid=False, landmark=True)
            blk(4.2, 3.4, 2.4, dark, cx, 34.0, 32.6, solid=False, landmark=True)
            for lx in (-1.2, 1.2):
                for ly in (32.8, 35.2):
                    blk(0.07, 0.07, 14.0, dark, cx + lx, ly, 19.0, solid=False, landmark=True)
            blk(2.6, 6.2, 0.4, dark, cx, 34.0, 18.6, solid=False, landmark=True)
            blk(2.45, 6.1, 2.6, rng.choice(cols), cx, 34.0, 16.0, cont_t, (0.55, 0.5), solid=False, landmark=True)

        L, B, scx, scy = 190.0, 34.0, X0 + 185.0, 37.5
        hull_dark, hull_red = (0.10, 0.13, 0.20, 1), (0.45, 0.08, 0.07, 1)
        blk(L - 20.0, B * 0.9, 7.0, hull_red, scx, scy, -8.0, metal_t, (0.15, 0.15), solid=False)
        blk(L - 12.0, B, 9.0, hull_dark, scx, scy, -1.0, metal_t, (0.15, 0.15), solid=False)
        bx_, prev = scx + (L - 12.0) / 2.0, 0.0
        for ln, wd in ((14.0, 0.84), (11.0, 0.64), (8.0, 0.42)):
            blk(ln, B * wd, 9.0, hull_dark, bx_ + prev + ln / 2.0, scy, -1.0, metal_t, (0.15, 0.15), solid=False)
            prev += ln
        blk(8.0, B * 0.9, 9.0, hull_dark, scx - (L - 12.0) / 2.0 - 4.0, scy, -1.0, metal_t, (0.15, 0.15), solid=False)
        blk(L - 8.0, B - 2.0, 0.5, (0.30, 0.28, 0.25, 1), scx, scy, 8.0, solid=False)
        for k in range(5):
            xa = scx - L / 2.0 + 6.0 + k * 35.5
            self._ext_solids.append((xa, xa + 35.5, scy - B / 2.0, scy + B / 2.0, -8.0, 8.4, xa + 17.7, scy))
        x = scx - 52.0
        while x < scx + 70.0:
            for y in (scy - 6.9, scy - 2.3, scy + 2.3, scy + 6.9):
                col = rng.choice(cols)
                for k in range(rng.choice((1, 2, 3))):
                    blk(6.1, 2.45, 2.6, col, x, y, 8.5 + 2.6 * k, cont_t, (0.55, 0.5), solid=False)
            x += 6.3
        sx_ = scx - 82.0
        for k, (w_, d_) in enumerate(((20.0, 26.0), (18.0, 22.0), (15.0, 20.0))):
            blk(w_, d_, 4.5, (0.92, 0.92, 0.90, 1), sx_, scy, 8.5 + 4.5 * k, solid=False)
            blk(w_ + 0.2, d_ + 0.2, 1.4, (0.08, 0.12, 0.16, 1), sx_, scy, 10.4 + 4.5 * k, solid=False)
        blk(14.0, 30.0, 3.6, (0.92, 0.92, 0.90, 1), sx_, scy, 22.0, solid=False)
        blk(14.2, 30.2, 1.4, (0.08, 0.12, 0.16, 1), sx_, scy, 23.0, solid=False)
        cyl(2.6, 10.0, (0.75, 0.12, 0.10, 1), sx_ - 4.0, scy, 22.0)
        cyl(0.3, 14.0, steel, sx_ + 2.0, scy, 25.6)

        wall_c, roof_c = (0.78, 0.77, 0.74, 1), (0.52, 0.55, 0.60, 1)

        def warehouse(cx, y_front, length, depth, H, bays):
            y_back, ym = y_front - depth, y_front - depth / 2.0
            blk(length, 0.7, H, wall_c, cx, y_back + 0.35, 1.0, conc_t, (0.3, 0.3), landmark=True)
            for sg in (-1, 1):
                blk(0.7, depth, H, wall_c, cx + sg * (length / 2.0 - 0.35), ym, 1.0, conc_t, (0.3, 0.3), landmark=True)
            bay_w = 9.0
            pill = (length - bays * bay_w) / (bays + 1)
            x, centers = cx - length / 2.0, []
            for i in range(bays + 1):
                blk(pill, 0.7, H, wall_c, x + pill / 2.0, y_front - 0.35, 1.0, conc_t, (0.3, 0.3), landmark=True)
                if i < bays:
                    blk(pill * 0.7, 3.0, 0.35, (0.66, 0.66, 0.64, 1), x + pill / 2.0, y_front + 1.6, 1.0, conc_t, (0.5, 0.5), solid=False)
                x += pill
                if i < bays:
                    blk(bay_w, 0.7, H - 7.2, wall_c, x + bay_w / 2.0, y_front - 0.35, 8.2, conc_t, (0.3, 0.3), solid=False)
                    blk(bay_w, 0.9, 1.1, (0.40, 0.44, 0.48, 1), x + bay_w / 2.0, y_front - 0.45, 7.0, metal_t, (0.4, 0.4), solid=False)
                    centers.append(x + bay_w / 2.0)
                    x += bay_w
            blk(length + 1.2, depth + 1.2, 0.6, roof_c, cx, ym, 1.0 + H, metal_t, (0.2, 0.2), solid=False, landmark=True)
            for k in range(5):
                blk(length * 0.12, depth * 0.5, 0.5, (0.45, 0.62, 0.70, 1), cx - length / 2.0 + length * (k + 0.5) / 5.0, ym, 1.6 + H, solid=False)
            yy = y_front - 7.0
            while yy > y_back + 2.5:
                xx = cx - length / 2.0 + 3.0
                while xx < cx + length / 2.0 - 3.0:
                    aisle = any(abs(xx - c) < 5.0 for c in centers) and yy > y_front - 22.0
                    if not aisle and rng.random() < 0.42:
                        n = rng.choice((1, 2, 3))
                        for k in range(n):
                            blk(1.2, 1.2, 1.2, (0.66, 0.50, 0.32, 1), xx, yy, 1.0 + 1.2 * k, wood_t, (0.6, 0.6), solid=False)
                        self._ext_solids.append((xx - 0.6, xx + 0.6, yy - 0.6, yy + 0.6, 1.0, 1.0 + 1.2 * n, xx, yy))
                    xx += 2.6
                yy -= 2.6

        warehouse(X0 + 125.0, -24.0, 60.0, 32.0, 13.0, 3)
        warehouse(X0 + 195.0, -24.0, 60.0, 32.0, 13.0, 3)

    def build_world_ends(self):
        pass

    def build_i_love_sousse_sign(self):
        font = {"I": ("111", "010", "010", "010", "111"), "S": ("111", "100", "111", "001", "111"),
                "O": ("111", "101", "101", "101", "111"), "U": ("101", "101", "101", "101", "111"),
                "E": ("111", "100", "111", "100", "111")}
        heart, cell = ("11011", "11111", "11111", "01110", "00100"), 0.29
        items = [(font["I"], (0.97, 0.97, 0.97, 1)), (heart, (0.88, 0.06, 0.10, 1))] + [(font[ch], (0.97, 0.97, 0.97, 1)) for ch in "SOUSSE"]
        width = (sum(len(p[0]) for (p, _c) in items) + len(items) - 1) * cell
        g = self.statics.attachNewNode("sign")

        def sslab(w, d, h, color, x, y, z):
            b = make_box(w, d, h, color)
            b.reparentTo(g)
            b.setPos(x, y, z)

        sslab(width + 0.4, 1.3, 0.5, (0.88, 0.87, 0.85, 1), 0, 0, 1.0)
        for lx in (-width / 2 + 0.45, width / 2 - 0.45):
            sslab(0.9, 1.3, 1.0, (0.80, 0.79, 0.77, 1), lx, 0, 0.0)
        for lx in (-width / 2 + 0.4, width / 2 - 0.4):
            sslab(0.18, 0.5, 0.14, (0.95, 0.95, 0.95, 1), lx, 0, 1.5)
        sslab(width + 0.2, 0.5, 0.10, (0.95, 0.95, 0.95, 1), 0, 0, 1.64)
        x_edge, base_z = width / 2.0, 1.74
        for (pattern, color) in items:
            for r, row in enumerate(pattern):
                for c, bit in enumerate(row):
                    if bit == "1":
                        sslab(cell * 0.92, 0.45, cell * 0.92, color, x_edge - (c + 0.5) * cell, 0, base_z + (4 - r) * cell)
            x_edge -= (len(pattern[0]) + 1) * cell
        g.setPos(-455.0, 14.5, -0.20)
        g.setH(180)

    def build_boujaafar_hotels(self):
        white, cream = (0.97, 0.96, 0.94, 1), (0.95, 0.91, 0.83, 1)
        trim_w, glass, blue_acc = (0.82, 0.80, 0.77, 1), (0.12, 0.19, 0.28, 1), (0.16, 0.42, 0.68, 1)
        rng = random.Random(77)
        pal_h1 = (white, trim_w, glass, blue_acc)
        cx, cy, r = -250.0, -56.0, 27.0
        for k, fls in enumerate((4, 6, 8, 8, 8, 6, 4)):
            ang = math.radians(-42 + k * 14)
            self._build_real_building(rng, 11.2, 8.2, fls, "hotel", pal_h1, cx + r * math.sin(ang), cy + r * math.cos(ang), 1.0, rot_h=-math.degrees(ang))
        for px in range(-298, -202, 7):
            self.make_palm(px + RNG.uniform(-1.0, 1.0), -19.5, 1.0)

        pal_h2 = (cream, trim_w, glass, (0.62, 0.32, 0.22, 1))
        cx, cy, r = -120.0, -46.0, 17.0
        for k in range(5):
            ang = math.radians(-36 + k * 18)
            self._build_real_building(rng, 10.5, 7.6, 6, "hotel", pal_h2, cx + r * math.sin(ang), cy + r * math.cos(ang), 1.0, rot_h=-math.degrees(ang))

        self._build_real_building(rng, 32.0, 9.5, 7, "hotel", (white, trim_w, glass, blue_acc), 70.0, -31.0, 1.0)
        for px in range(50, 91, 8):
            self.make_palm(px + RNG.uniform(-1.0, 1.0), -19.5, 1.0)

        self._build_real_building(rng, 28.0, 9.5, 6, "modern_glass", ((0.76, 0.75, 0.72, 1), (0.58, 0.58, 0.56, 1), glass, (0.24, 0.30, 0.38, 1)), -440.0, -31.0, 1.0)

    BLOCK_FONT = {
        "A": ("010", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"),
        "C": ("011", "100", "100", "100", "011"), "D": ("110", "101", "101", "101", "110"),
        "E": ("111", "100", "111", "100", "111"), "F": ("111", "100", "110", "100", "100"),
        "G": ("011", "100", "101", "101", "011"), "H": ("101", "101", "111", "101", "101"),
        "I": ("111", "010", "010", "010", "111"), "J": ("001", "001", "001", "101", "010"),
        "K": ("101", "101", "110", "101", "101"), "L": ("100", "100", "100", "100", "111"),
        "M": ("101", "111", "111", "101", "101"), "N": ("101", "111", "111", "101", "101"),
        "O": ("111", "101", "101", "101", "111"), "P": ("110", "101", "110", "100", "100"),
        "Q": ("111", "101", "101", "111", "001"), "R": ("110", "101", "110", "101", "101"),
        "S": ("111", "100", "111", "001", "111"), "T": ("111", "010", "010", "010", "010"),
        "U": ("101", "101", "101", "101", "111"), "V": ("101", "101", "101", "101", "010"),
        "W": ("10001", "10001", "10101", "11011", "10001"), "X": ("101", "101", "010", "101", "101"),
        "Y": ("101", "101", "010", "010", "010"), "Z": ("111", "001", "010", "100", "111"),
    }

    def board_text(self, text, cx, y, cz, cell, color):
        pats = [self.BLOCK_FONT[ch] for ch in text if ch in self.BLOCK_FONT]
        total = (sum(len(p[0]) for p in pats) + len(pats) - 1) * cell
        x_edge = cx + total / 2.0
        for pat in pats:
            for r, row in enumerate(pat):
                for c, bit in enumerate(row):
                    if bit == "1":
                        self.slab(cell * 0.9, 0.10, cell * 0.9, color, x_edge - (c + 0.5) * cell, y, cz + (4 - r) * cell)
            x_edge -= (len(pat[0]) + 1) * cell

    def build_stretch_0_350(self):
        X0 = 500.0
        white, cream, blue = (0.97, 0.97, 0.96, 1), (0.95, 0.91, 0.83, 1), (0.15, 0.40, 0.85, 1)
        trim_w, glass = (0.82, 0.80, 0.77, 1), (0.12, 0.19, 0.28, 1)
        rng = random.Random(350)
        S = lambda s: X0 - s

        for s in (60.0, 180.0, 320.0):
            self.crosswalk_quad(S(s))
        bx = S(65)
        self._build_real_building(rng, 28.0, 8.5, 3, "med_villa", (white, trim_w, glass, blue), bx, -29.2, 1.0)
        for px in (S(128), S(156)):
            for k in range(10):
                ang = 2 * math.pi * k / 10
                seg = self.slab(1.5, 0.3, 0.55, (0.70, 0.68, 0.64, 1), px + 2.2 * math.cos(ang), -23.0 + 2.2 * math.sin(ang), 1.0)
                seg.setH(math.degrees(ang) + 90)
            disc = make_cylinder(2.1, 0.3, (0.35, 0.26, 0.18, 1))
            disc.reparentTo(self.statics)
            disc.setPos(px, -23.0, 1.0)
            self.make_palm(px, -23.0, 1.3, 4.5)
        hx, hy, hr = S(142), -46.0, 19.0
        for k in range(5):
            ang = math.radians(-36 + k * 18)
            self._build_real_building(rng, 10.8, 8.0, 6, "hotel", (white, trim_w, glass, blue), hx + hr * math.sin(ang), hy + hr * math.cos(ang), 1.0, rot_h=-math.degrees(ang))

        bx = S(215)
        self._build_real_building(rng, 28.0, 8.5, 5, "apt_balcony", (cream, trim_w, glass, (0.14, 0.52, 0.32, 1)), bx, -29.2, 1.0)
        bx = S(242)
        self._build_real_building(rng, 19.5, 7.8, 3, "med_villa", (white, trim_w, glass, blue), bx, -28.8, 1.0)
        bx = S(305)
        self._build_real_building(rng, 24.0, 8.5, 6, "hotel", (cream, trim_w, glass, blue), bx, -29.2, 1.0)
        bx = S(338)
        self._build_real_building(rng, 16.0, 9.0, 5, "stepped_corner", (white, trim_w, glass, (0.78, 0.16, 0.16, 1)), bx - 3.0, -29.5, 1.0)
        self._build_real_building(rng, 7.5, 7.5, 5, "apt_balcony", (cream, trim_w, glass, blue), bx + 6.5, -28.0, 1.0, rot_h=45.0)

    def wave_z(self, x, y_world):
        ly = y_world - SEA_Y
        amp = min(1.0, 0.35 + max(y_world - 30.0, 0.0) / 14.0)
        t = self.time
        return amp * (0.26 * math.sin(0.32 * x + 1.7 * t) + 0.18 * math.sin(0.45 * ly - 1.25 * t)) + 0.05 * math.sin(1.35 * x + 0.85 * ly + 3.4 * t)

    SEA_STOPS = ((0.0, (0.82, 0.96, 0.94, 0.45)), (3.0, (0.62, 0.90, 0.88, 0.60)),
                 (8.0, (0.42, 0.80, 0.85, 0.74)), (18.0, (0.28, 0.66, 0.82, 0.85)),
                 (35.0, (0.20, 0.54, 0.78, 0.92)), (60.0, (0.16, 0.44, 0.72, 0.96)),
                 (100.0, (0.12, 0.36, 0.65, 0.96)))
    SEA_ROWS_D = (-10.0, -4.0, -2.0, 0.0, 2.5, 6.0, 12.0, 22.0, 40.0, 75.0, 130.0, 240.0, 420.0, 650.0)

    def sea_color(self, d):
        st = self.SEA_STOPS
        if d <= st[0][0]:
            return st[0][1]
        for k in range(len(st) - 1):
            (d0, c0), (d1, c1) = st[k], st[k + 1]
            if d <= d1:
                f = (d - d0) / (d1 - d0)
                return tuple(c0[i] + (c1[i] - c0[i]) * f for i in range(4))
        return st[-1][1]

    def make_sea(self, w, cx=0.0):
        nx, rows = 84, self.SEA_ROWS_D
        ny = len(rows) - 1
        fmt = GeomVertexFormat.getV3n3c4t2()
        vd = GeomVertexData("sea", fmt, Geom.UHDynamic)
        vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
        self.sea_base, self.sea_amp, self._sea_anim_rows = [], [], 0
        for j, d in enumerate(rows):
            y = d - 20.0
            y_world = y + SEA_Y
            if y_world <= 45.0:
                self._sea_anim_rows = j + 1
            for i in range(nx + 1):
                x = cx - w / 2.0 + w * i / nx
                if x < -540.0:
                    depth_d = 100.0
                    amp = 0.0 if y_world <= 20.5 else min(1.0, 0.25 + (y_world - 20.5) / 14.0)
                elif x > 500.0:
                    depth_d = max(6.0, y_world - 16.0)
                    amp = 0.0 if y_world <= 20.5 else min(1.0, 0.25 + (y_world - 20.5) / 14.0)
                else:
                    blend_w = 1.0 - max(0.0, min(1.0, (-500.0 - x) / 40.0)) if x < -500.0 else 1.0
                    d_beach = max(0.0, y_world - 27.5)
                    depth_d = d_beach * blend_w + 100.0 * (1.0 - blend_w)
                    amp = 0.0 if (y_world <= 28.0 and blend_w > 0.1) else min(1.0, 0.28 + max(0.0, y_world - 28.0) / 14.0)
                col = self.sea_color(depth_d)
                self.sea_base.append((x, y))
                self.sea_amp.append(amp)
                vw.addData3(x, y, 0)
                nw.addData3(0, 0, 1)
                cw.addData4(*col)
                tw.addData2(x, y_world)
        prim = GeomTriangles(Geom.UHStatic)
        for j in range(ny):
            for i in range(nx):
                a = j * (nx + 1) + i
                b, c = a + 1, a + nx + 1
                prim.addVertices(a, b, c)
                prim.addVertices(b, c + 1, c)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        node = GeomNode("sea")
        node.addGeom(geom)
        self.sea_vd, self.sea_nx, self.sea_ny = vd, nx, ny
        return NodePath(node)

    def _tex_repeat(self, node, fname, sx, sy, cs=None):
        cache = getattr(self, "_ext_tex", None)
        if cache is None:
            cache = self._ext_tex = {}
        tex = cache.get(fname)
        if tex is None:
            p = find_file(fname)
            if not p:
                return
            tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
            tex.setWrapU(Texture.WMRepeat)
            tex.setWrapV(Texture.WMRepeat)
            tex.setMinfilter(Texture.FTLinear)
            tex.setMagfilter(Texture.FTLinear)
            cache[fname] = tex
        node.setTexture(tex)
        node.setTexScale(TextureStage.getDefault(), sx, sy)
        if cs is not None:
            node.setColorScale(*cs)

    def build_street_lamps(self):
        if STREET_LAMP_SPACING <= 0.0:
            return
        metal, wire_c = (0.20, 0.21, 0.22, 1.0), (0.08, 0.08, 0.10, 1.0)
        y, H, base_z = STREET_LAMP_Y, STREET_LAMP_HEIGHT, 1.0
        reach = HX - 15.0
        n = int(2.0 * reach // STREET_LAMP_SPACING)
        step = STREET_LAMP_SPACING

        def _box(parent, w, d, h, col, lx, ly, lz):
            b = make_box_open(w, d, h, col, ((0, 0, -1),))
            b.reparentTo(parent)
            b.setPos(lx, ly, lz)
            return b

        prev_x = None
        for i in range(n + 1):
            x = -reach + i * step + 3.0
            pole = self.statics.attachNewNode("street_pole")
            pole.setTag("trunk_r", "0.17")
            pole.setPos(x, y, base_z)
            _box(pole, 0.34, 0.34, 0.45, metal, 0.0, 0.0, 0.0)
            _box(pole, 0.17, 0.17, H, metal, 0.0, 0.0, 0.0)
            _box(pole, 0.09, 2.10, 0.09, metal, 0.0, 1.05, H - 0.20)
            _box(pole, 0.36, 0.62, 0.17, metal, 0.0, 2.15, H - 0.27)
            y_real = (y - 3.0) if y < -15.5 else y
            bulb = make_box(0.38, 0.62, 0.07, (1.0, 0.88, 0.45, 1.0))
            bulb.reparentTo(self._night_lights); bulb.setPos(x, y_real + 2.15, base_z + H - 0.32)
            bulb.setLightOff()
            self._add_ground_light(x, y_real + 3.2, 0.88, 9.5, (1.0, 0.70, 0.28, 0.42))
            _box(pole, 0.10, 1.10, 0.09, metal, 0.0, 0.0, H - 0.75)

            # بناء أسلاك الكهرباء المتدلية الحقيقية بين الأعمدة المتجاورة
            if prev_x is not None:
                segs = 5
                z_w = base_z + H - 0.75
                for wy_off in (-0.42, 0.42):
                    for s in range(segs):
                        u0, u1 = s / float(segs), (s + 1) / float(segs)
                        x0 = prev_x + (x - prev_x) * u0
                        x1 = prev_x + (x - prev_x) * u1
                        z0 = z_w - 0.42 * 4.0 * u0 * (1.0 - u0)
                        z1 = z_w - 0.42 * 4.0 * u1 * (1.0 - u1)
                        ln = math.hypot(x1 - x0, z1 - z0)
                        ang = math.degrees(math.atan2(z1 - z0, x1 - x0))
                        wr = make_box(ln + 0.02, 0.028, 0.028, wire_c)
                        wr.reparentTo(self.statics)
                        wr.setPos((x0 + x1) * 0.5, y + wy_off, (z0 + z1) * 0.5)
                        wr.setHpr(0, 0, -ang)
                        wr.setTag("nosolid", "1")
            prev_x = x

    def build_stairs(self):
        conc, wtex = (0.68, 0.66, 0.64, 1), self._proc_tex("wall", (0.65, 0.63, 0.60), 0.05, True)
        for cx in STAIR_X:
            self.slab(2.0 * STAIR_HALF, 1.3, 1.01, conc, cx, 4.95, 0.0).setTexture(wtex)
            for _ty, _th in ((5.9, 0.75), (6.5, 0.50), (7.1, 0.25)):
                self.slab(2.0 * STAIR_HALF, 0.62, _th, conc, cx, _ty, 0.0).setTexture(wtex)
            for _sdx in (-(STAIR_HALF + 0.12), STAIR_HALF + 0.12):
                self.slab(0.25, 3.3, 0.55, conc, cx + _sdx, 5.85, 0.42, hpr=(0, -17.5, 0)).setTexture(wtex)

    def _grid_key(self, x, y):
        return (int(math.floor(x / GRID_CELL)), int(math.floor(y / GRID_CELL)))

    def _grid_split(self, root, always_np, ground_np=None):
        cells = {}
        for child in list(root.getChildren()):
            if ground_np is not None and child.hasTag("ground"):
                child.reparentTo(ground_np)
                continue
            if child.hasTag("landmark"):
                child.reparentTo(always_np)
                continue
            try:
                mn, mx = child.getTightBounds(self.render)
                cx, cy = (mn.getX() + mx.getX()) / 2.0, (mn.getY() + mx.getY()) / 2.0
                span = max(mx.getX() - mn.getX(), mx.getY() - mn.getY())
            except Exception:
                cx, cy, span = child.getX(self.render), child.getY(self.render), 0.0
            if span > GRID_CELL:
                child.reparentTo(always_np)
                continue
            key = self._grid_key(cx, cy)
            if key not in cells:
                cells[key] = root.attachNewNode("cell_%d_%d" % key)
            child.reparentTo(cells[key])
        for nd in cells.values():
            nd.flattenStrong()
            nd.hide()
        return cells

    def _chunk_statics(self):
        self.always_visible = self.render.attachNewNode("always_visible")
        ground_np = self.always_visible.attachNewNode("ground_always")
        wide_np = self.always_visible.attachNewNode("wide_always")
        road_np = self._road_np = self.always_visible.attachNewNode("road_surface")
        for child in list(self.statics.getChildren()):
            if child.hasTag("road"):
                child.reparentTo(road_np)
        road_np.flattenStrong()
        road_np.setTexGen(TextureStage.getDefault(), TexGenAttrib.MWorldPosition, 1)
        road_np.setTexScale(TextureStage.getDefault(), 1.0 / 6.0, 1.0 / 6.0, 1)
        road_np.setColorScale(ROAD_BRIGHTNESS, ROAD_BRIGHTNESS, ROAD_BRIGHTNESS, 1.0)
        for tex in road_np.findAllTextures():
            self._road_tex_filter(tex)
        self._cells = self._grid_split(self.statics, wide_np, ground_np)
        for lw in list(self.statics.findAllMatches("**/bg_lit")):
            lw.wrtReparentTo(self._night_lights)
        ground_np.flattenStrong()
        self._ground_np = ground_np
        wide_np.flattenStrong()
        self.lm_fog = Fog("lm_fog")
        if hasattr(Fog, "MExponentialSquared"):
            self.lm_fog.setMode(Fog.MExponentialSquared)
            self.lm_fog.setExpDensity(0.00145)
        else:
            self.lm_fog.setLinearRange(LM_FOG_NEAR, LM_FOG_FAR)
        self.lm_fog.setColor(0.64, 0.70, 0.76)
        wide_np.setFog(self.lm_fog)
        for np_ in ([ground_np, road_np] + list(ground_np.findAllMatches("**/+GeomNode"))
                    + list(road_np.findAllMatches("**/+GeomNode"))):
            np_.node().setBounds(OmniBoundingVolume())
            np_.node().setFinal(True)
        self._fav_cells = {}
        if getattr(self, "favela_vis", None) is not None:
            fav_wide = self.favela_vis.attachNewNode("fav_wide")
            fav_wide.detachNode()
            self._fav_cells = self._grid_split(self.favela_vis, fav_wide)
            fav_wide.reparentTo(self.favela_vis)
            fav_wide.flattenStrong()
            self.favela_vis.hide()
        self._grid_state, self._fav_on = None, False
        self._cells_on, self._fav_cells_on = set(), set()
        if getattr(self, "_night_lights", None) is not None:
            self._night_lights.flattenStrong()

    def _road_tex_filter(self, tex):
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        tex.setAnisotropicDegree(1)

    def _show_cells(self, cells, shown, wanted):
        for key in shown - wanted:
            cells[key].hide()
        for key in wanted - shown:
            cells[key].show()
        return wanted

    def _load_hud_font(self):
        if hasattr(self, "_hud_font"):
            return self._hud_font
        self._hud_font = None
        p = find_file("hud_font.ttf")
        if p:
            try:
                f = self.loader.loadFont(Filename.fromOsSpecific(p).getFullpath())
                if f is not None:
                    if hasattr(f, "setMinfilter"):
                        f.setMinfilter(Texture.FTLinear)
                        f.setMagfilter(Texture.FTLinear)
                    self._hud_font = f
            except Exception:
                self._hud_font = None
        return self._hud_font

    def _hud_font_kw(self):
        f = self._load_hud_font()
        return {"font": f} if f is not None else {}

    def _load_hud_icons(self):
        if hasattr(self, "_hud_icons_tex"):
            return self._hud_icons_tex
        self._hud_icons_tex = None
        p_pref = os.path.join(_base_dir(), "textures", "hud_icons.png")
        p = p_pref if os.path.exists(p_pref) else find_file("hud_icons.png")
        if p:
            try:
                tex = self.loader.loadTexture(Filename.fromOsSpecific(p))
                tex.setWrapU(Texture.WMClamp)
                tex.setWrapV(Texture.WMClamp)
                tex.setMinfilter(Texture.FTLinear)
                tex.setMagfilter(Texture.FTLinear)
                self._hud_icons_tex = tex
            except Exception:
                self._hud_icons_tex = None
        return self._hud_icons_tex

    def _make_rounded_panel(self, parent, x0, x1, z0, z1, r=0.022, col=(0.0, 0.0, 0.0, 0.35), segs=5):
        r = min(r, (x1 - x0) * 0.45, (z1 - z0) * 0.45)
        cx, cz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
        corners = (
            (x1 - r, z0 + r, -math.pi * 0.5, 0.0),
            (x1 - r, z1 - r,  0.0,           math.pi * 0.5),
            (x0 + r, z1 - r,  math.pi * 0.5, math.pi),
            (x0 + r, z0 + r,  math.pi,       math.pi * 1.5),
        )
        ring = []
        for ox, oz, a0, a1 in corners:
            for i in range(segs + 1):
                a = a0 + (a1 - a0) * (i / float(segs))
                ring.append((ox + r * math.cos(a), oz + r * math.sin(a)))
        vd = GeomVertexData("hud_panel", GeomVertexFormat.getV3c4(), Geom.UHStatic)
        vw, cw = GeomVertexWriter(vd, "vertex"), GeomVertexWriter(vd, "color")
        vw.addData3(cx, 0.0, cz)
        cw.addData4(*col)
        for px, pz in ring:
            vw.addData3(px, 0.0, pz)
            cw.addData4(*col)
        prim = GeomTriangles(Geom.UHStatic)
        n = len(ring)
        for i in range(n):
            prim.addVertices(0, 1 + i, 1 + ((i + 1) % n))
        geom = Geom(vd)
        geom.addPrimitive(prim)
        gn = GeomNode("hud_panel")
        gn.addGeom(geom)
        nd = parent.attachNewNode(gn)
        nd.setTransparency(TransparencyAttrib.MAlpha)
        nd.setTwoSided(True)
        return nd

    def _make_hud_bar(self, parent, name, x, z, w, h, col):
        self._make_rounded_panel(parent, x - 0.004, x + w + 0.004, z - 0.004, z + h + 0.004,
                                 r=0.008, col=(0.85, 0.90, 0.98, 0.16), segs=3)
        self._make_rounded_panel(parent, x, x + w, z, z + h,
                                 r=0.006, col=(0.05, 0.06, 0.08, 0.84), segs=3)
        pad = 0.003
        cm = CardMaker(name + "_fg")
        cm.setFrame(0.0, max(0.01, w - 2.0 * pad), 0.0, max(0.004, h - 2.0 * pad))
        fg = parent.attachNewNode(cm.generate())
        fg.setPos(x + pad, 0.0, z + pad)
        fg.setTransparency(TransparencyAttrib.MAlpha)
        fg.setColor(*col)
        return fg

    def _make_hud_icon(self, parent, col, row, x, z, size, color=(1, 1, 1, 1)):
        tex = self._load_hud_icons()
        if tex is None:
            return None
        hs = size * 0.5
        cm = CardMaker("hud_icon_%d_%d" % (col, row))
        cm.setFrame(-hs, hs, -hs, hs)
        nd = parent.attachNewNode(cm.generate())
        nd.setPos(x, 0.0, z)
        nd.setTexture(tex)
        uc, vc, ins = 1.0 / 4.0, 1.0 / 3.0, 0.02
        nd.setTexScale(TextureStage.getDefault(), uc * (1.0 - 2.0 * ins), vc * (1.0 - 2.0 * ins))
        nd.setTexOffset(TextureStage.getDefault(), col * uc + uc * ins, 1.0 - (row + 1) * vc + vc * ins)
        nd.setTransparency(TransparencyAttrib.MAlpha)
        nd.setColor(*color)
        return nd

    def _update_hud_status(self):
        bar = getattr(self, "_player_hp_bar", None)
        if bar is not None:
            hp = max(0.0, min(100.0, float(getattr(self, "player_hp", 100.0))))
            if abs(hp - getattr(self, "_hud_hp_last", -1.0)) > 0.25:
                self._hud_hp_last = hp
                r = hp / 100.0
                if r <= 0.005:
                    bar.hide()
                else:
                    bar.show()
                    bar.setSx(r)
                if r > 0.5:
                    t = (r - 0.5) * 2.0
                    col = (0.95 - 0.73 * t, 0.76 + 0.12 * t, 0.18 + 0.16 * t, 1.0)
                else:
                    t = r * 2.0
                    col = (0.94, 0.20 + 0.56 * t, 0.18, 1.0)
                bar.setColor(*col)
        stars = getattr(self, "_wanted_stars", None)
        if stars:
            w = max(0, min(len(stars), int(getattr(self, "wanted", 0))))
            if w != getattr(self, "_wanted_last", -1):
                self._wanted_last = w
                for i, st in enumerate(stars):
                    st.setColor(*( (1.0, 0.86, 0.20, 1.0) if i < w else (0.35, 0.35, 0.38, 0.32) ))

    def _perf_layers(self):
        try:
            from panda3d.core import SceneGraphAnalyzer
            rows = []
            for root in (self.render, self.statics, self.always_visible):
                for c in root.getChildren():
                    if c == self.statics or c == self.always_visible:
                        continue
                    a = SceneGraphAnalyzer()
                    a.addNode(c.node())
                    rows.append((a.getNumTris(), a.getNumGeoms(), c.getName(), c.isHidden()))
            rows.sort(reverse=True)
            print("[LAYERS] tris geoms name hidden")
            for t, g, n, h in rows[:25]:
                print("[LAYERS] %8d %5d %s %s" % (t, g, n, h))
        except Exception as e:
            print("[LAYERS] failed:", e)

    def _perf_log(self, task):
        try:
            fps = globalClock.getAverageFrameRate()
            line = "fps=%.1f x=%.0f y=%.0f cells=%d driving=%s\n" % (
                fps, self.x, self.y,
                len(getattr(self, "_cells_on", ())),
                self.driving is not None)
            with open(os.path.join(_base_dir(), "perf_log.txt"), "a") as f:
                f.write(line)
        except Exception:
            pass
        return Task.again

    def _update_chunks(self):
        if getattr(self, "_cells", None) is None:
            return
        gx, gy = self._grid_key(self.x, self.y)
        heli_high = self.driving is not None and self.driving.get("dyn") is None and self.driving.get("flyz", 0.0) > 8.0
        fog_dense = getattr(self, "_fog_lvl", 0.0) > 0.55 and not heli_high
        fav_on = self.y < -23.0 or heli_high
        if (gx, gy, fav_on, fog_dense) == self._grid_state:
            return
        self._grid_state = (gx, gy, fav_on, fog_dense)
        rng_r = 2 if fog_dense else GRID_RANGE
        r2_max = 4 if fog_dense else 6
        around = [(i, j) for i in range(gx - rng_r, gx + rng_r + 1)
                  for j in range(gy - rng_r, gy + rng_r + 1) if (i - gx) ** 2 + (j - gy) ** 2 <= r2_max]
        self._cells_on = self._show_cells(self._cells, self._cells_on, {k for k in around if k in self._cells})
        fav_around = [(i, j) for i in range(gx - 2, gx + 3) for j in range(gy - 2, gy + 3)]
        self._fav_cells_on = self._show_cells(self._fav_cells, self._fav_cells_on, {k for k in fav_around if k in self._fav_cells})
        if getattr(self, "favela_vis", None) is not None and fav_on != self._fav_on:
            self._fav_on = fav_on
            self.favela_vis.show() if fav_on else self.favela_vis.hide()

    def _cycle_layer(self):
        prev = getattr(self, "_dbg_hidden", None)
        if prev is not None and not prev.isEmpty():
            prev.show()
        layers = [c for c in list(self.render.getChildren()) + list(self.always_visible.getChildren())
                  if c != self.always_visible and not c.isHidden() and c.getTightBounds(self.render) is not None]
        self._dbg_i = getattr(self, "_dbg_i", -1) + 1
        if self._dbg_i >= len(layers):
            self._dbg_i, self._dbg_hidden = -1, None
            print("[LAYER] all layers restored")
            return
        self._dbg_hidden = layers[self._dbg_i]
        self._dbg_hidden.hide()
        print("[LAYER] %d/%d hidden: %s" % (self._dbg_i + 1, len(layers), self._dbg_hidden.getName()))

    def _perf_report(self):
        try:
            print("[PERF] visible cells:", len(getattr(self, "_cells_on", ())), "/", len(getattr(self, "_cells", ())))
            self.render.analyze()
        except Exception as e:
            print("[PERF] failed:", e)

    def build_seabed(self):
        prof, c_sh, c_dp, nx = SEABED_PROFILE, (0.78, 0.72, 0.55), (0.10, 0.22, 0.34), 72
        fmt = GeomVertexFormat.getV3n3c4t2()
        vd = GeomVertexData("seabed", fmt, Geom.UHStatic)
        vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
        for (y, z) in prof:
            f = min(max((y - 27.0) / 45.0, 0.0), 1.0)
            for i in range(nx + 1):
                x = -2400.0 + 3800.0 * i / nx
                # الرمل الضحل فقط على شاطئ سوسة (-500..500)، أما المضيق غرباً والميناء شرقاً فقاع عميق داكن
                beach_w = 1.0 if -500.0 <= x <= 500.0 else max(0.0, 1.0 - max(-500.0 - x, x - 500.0) / 35.0)
                cf = f + (1.0 - f) * (1.0 - beach_w)
                col = tuple(c_sh[k] + (c_dp[k] - c_sh[k]) * cf for k in range(3))
                z_use = z * beach_w + (-10.5) * (1.0 - beach_w)
                vw.addData3(x, y, z_use)
                nw.addData3(0, 0.22, 0.97)
                cw.addData4(col[0], col[1], col[2], 1.0)
                tw.addData2(x / 7.0, y / 7.0)
        prim = GeomTriangles(Geom.UHStatic)
        for j in range(len(prof) - 1):
            for i in range(nx):
                a = j * (nx + 1) + i
                b, c = a + 1, a + nx + 1
                prim.addVertices(a, b, c)
                prim.addVertices(b, c + 1, c)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        node = GeomNode("seabed")
        node.addGeom(geom)
        _sbn = self.always_visible.attachNewNode(node)
        _sbp = find_file("seabed.png")
        if _sbp:
            try:
                _sbt = self.loader.loadTexture(Filename.fromOsSpecific(_sbp))
                _sbt.setWrapU(Texture.WMRepeat); _sbt.setWrapV(Texture.WMRepeat)
                _sbt.setMinfilter(Texture.FTLinear); _sbt.setMagfilter(Texture.FTLinear)
                _sbn.setTexture(_sbt)
                return
            except Exception:
                pass
        _sbn.setTexture(self._proc_tex("seabed_fb", (0.72, 0.66, 0.48), 0.08))

    def anim_sea(self):
        self._sea_tick = getattr(self, "_sea_tick", 0) + 1
        t = self.time
        u, v = (t * 0.012) % 1.0, (-t * 0.025) % 1.0
        for sn in [self.sea] + list(getattr(self, "_west_sea_nps", ())):
            if sn is not None:
                sn.setTexOffset(TextureStage.getDefault(), u, v)
        if self.y < -20.0 or self._sea_tick % 4 != 0:
            return
        vw = GeomVertexWriter(self.sea_vd, "vertex")
        lim = min(len(self.sea_base), getattr(self, "_sea_anim_rows", 7) * (self.sea_nx + 1))
        for idx in range(lim):
            x, y = self.sea_base[idx]
            amp = self.sea_amp[idx]
            z = amp * (0.14 * math.sin(0.28 * x + 1.8 * t) + 0.11 * math.sin(0.50 * y - 1.4 * t)) if amp > 0.0 else 0.0
            vw.setData3(x, y, z)

    def seabed_z(self, y):
        p = SEABED_PROFILE
        if y <= p[0][0]:
            return p[0][1]
        for k in range(len(p) - 1):
            (y0, z0), (y1, z1) = p[k], p[k + 1]
            if y <= y1:
                return z0 + (z1 - z0) * (y - y0) / (y1 - y0)
        return p[-1][1]

    FAV_FRONT_Y = -36.5
    FAV_STAIR_X = (-256.0, 40.0, 330.0)

    def fav_h(self, x, y):
        if x is not None and any(abs(x - cx) <= FAV_STAIR_HALF + 0.05 for cx in self.FAV_STAIR_X):
            step_d, step_h = 11.0 / 8.0, 2.5 / 8.0
            _st = lambda yy: 1.0 if yy >= -36.5 else 1.0 + (min(95, int(math.floor((-36.5 - yy) / step_d))) + 1) * step_h
            return max(_st(y - 0.14), _st(y + 0.14))
        return 1.0 + math.floor(min(max(0.0, (-36.5 - y) / 11.0), 11.0)) * 2.5

    def build_favela(self):
        self.favela_vis = self.render.attachNewNode("favela_vis")
        self._fav_solids = []
        rng = random.Random(7)
        pastel = [(0.96, 0.86, 0.80, 1), (0.96, 0.92, 0.78, 1), (0.85, 0.91, 0.96, 1),
                  (0.86, 0.94, 0.85, 1), (0.95, 0.94, 0.90, 1), (0.94, 0.86, 0.91, 1), (0.97, 0.96, 0.94, 1),
                  (0.72, 0.70, 0.68, 1), (0.80, 0.66, 0.55, 1), (0.64, 0.62, 0.60, 1), (0.88, 0.80, 0.62, 1)]
        trim_f = (0.78, 0.76, 0.72, 1)
        ter_tex = self._proc_tex("fav_terrace", (0.64, 0.60, 0.56), 0.06, True)
        px = -500.0
        while px < 500.0:
            pw = min(50.0, 500.0 - px)
            self._tex_repeat(self._ground(self.slab(pw, 12.6, 1.0, (0.92, 0.90, 0.85, 1), px + pw * 0.5, -31.0, 0.0)), "sidewalk.png", 1.8, 1.8)
            px += pw
        for ex_s in (-470.0, 470.0):
            self._tex_repeat(self._ground(self.slab(62.0, 32.0, 1.0, (0.92, 0.90, 0.85, 1), ex_s, -51.0, 0.0)), "sidewalk.png", 1.8, 1.8)
        spans, cur = [], -440.0
        for cx in sorted(self.FAV_STAIR_X):
            if cx - FAV_STAIR_HALF > cur:
                spans.append((cur, cx - FAV_STAIR_HALF))
            cur = cx + FAV_STAIR_HALF
        if cur < 440.0:
            spans.append((cur, 440.0))

        for t in range(12):
            y_front = -36.5 - t * 11.0
            y_back, h, x = y_front - 11.0, 1.0 + t * 2.5, -440.0
            while x < 440.0:
                wseg = min(55.0, 440.0 - x)
                ts = self.slab(wseg, 11.0, h, (0.92, 0.90, 0.86, 1), x + wseg / 2.0, y_back + 5.5, 0.0)
                ts.reparentTo(self.favela_vis)
                ts.setTexture(ter_tex)
                x += wseg
            for x0, x1 in spans:
                cx = (x0 + x1) * 0.5
                self._fav_solids.append((x0, x1, y_front - 3.5, y_front, 0.0, h, cx, y_front - 1.75))
                self._fav_solids.append((x0, x1, y_back, y_front - 3.5, 0.0, h + 10.0, cx, y_back + 3.75))
            hx, hcount = -440.0, 0
            stairs_f = sorted(self.FAV_STAIR_X)
            while hx < 434.0:
                hw = rng.uniform(7.2, 10.2)
                blocked = False
                for cx in stairs_f:
                    if hx < cx + STAIR_SAFE and hx + hw > cx - STAIR_SAFE:
                        if cx - STAIR_SAFE - hx >= 5.5:
                            hw = cx - STAIR_SAFE - hx
                        else:
                            hx = cx + STAIR_SAFE
                            blocked = True
                        break
                if blocked:
                    continue
                cxh = hx + hw / 2.0
                fl_cnt = rng.choice((2, 2, 3, 3, 4))
                hcount += 1
                gap = 1.8 if hcount % 7 == 0 else rng.uniform(0.0, 0.3)
                self._build_hillside_house(rng, max(4.0, hw - gap), 7.2, fl_cnt, pastel[rng.randrange(len(pastel))], trim_f, cxh, y_back + 3.75, h, self.favela_vis)
                hx += hw
            for cx in self.FAV_STAIR_X:
                for si in range(8):
                    stp = self.slab(2.0 * FAV_STAIR_HALF, 11.0 / 8.0 + 0.05, h + (si + 1) * (2.5 / 8.0), (0.82, 0.80, 0.77, 1), cx, y_front - (si + 0.5) * (11.0 / 8.0), 0.0)
                    stp.setTexture(ter_tex)
                    stp.reparentTo(self.favela_vis)
        for wx in range(-440, 440, 110):
            wl = self.slab(110.5, 2.0, 36.0, (0.78, 0.75, 0.70, 1), wx + 55.0, -169.5, 0.0)
            wl.setTexture(ter_tex)
            wl.reparentTo(self.favela_vis)
        for bx, by, bw, bd, bh in ((-441.0, -103.0, 2.0, 134.0, 34.0), (441.0, -103.0, 2.0, 134.0, 34.0)):
            wl = self.slab(bw, bd, bh, (0.78, 0.75, 0.70, 1), bx, by, 0.0)
            wl.setTexture(ter_tex)
            wl.reparentTo(self.favela_vis)

    def _bridge_deck_z(self, x):
        if x > BR_X0:
            return None
        if x >= BR_UP_END:
            u = (BR_X0 - x) / (BR_X0 - BR_UP_END)
            return 0.85 + (DECK_Z - 0.85) * u * u * (3.0 - 2.0 * u)
        if x >= BR_DOWN_START:
            return DECK_Z
        if x >= BR_X1:
            u = (BR_DOWN_START - x) / (BR_DOWN_START - BR_X1)
            return DECK_Z + (0.85 - DECK_Z) * u * u * (3.0 - 2.0 * u)
        return 0.85

    def _west_ground(self, x, y):
        if math.hypot(x + 1010.0, y + 430.0) < 25.0 * 2.6:
            return 2.35 * 2.6
        if x > BR_X0:
            if x <= -520.0 and -23.0 <= y <= 2.0:
                return 0.85
            if -20.0 <= y < -1.0:
                return 0.85
            if -26.0 <= y <= 5.0:
                return 1.0
            if 5.0 < y <= 28.0:
                return max(-0.2, 0.0 - 0.02 * max(0.0, y - 20.0))
            return -3.0
        if x <= BR_X1:
            if -1880.0 <= x <= -1280.0 and -250.0 <= y <= 210.0:
                if self._ny_extra_road(x, y):
                    return 1.045
                on_ew = (-23.0 <= y <= 2.0) or (131.0 <= y <= 149.0) or (-169.0 <= y <= -151.0)
                on_ns = (-1319.0 <= x <= -1301.0) or (-1591.0 <= x <= -1569.0) or (-1859.0 <= x <= -1841.0)
                return 0.85 if (on_ew or on_ns) else 1.02
            return -3.0
        z = self._bridge_deck_z(x)
        if z is not None and BR_Y0 <= y <= BR_Y1:
            return z
        return -3.0

    def _port_ground(self, x, y):
        if y < -20.0:
            return 1.0
        if y < -5.0:
            return 0.85
        if y <= 20.0:
            return 1.0
        return -3.0

    def ground_z(self, y, x=None):
        if x is not None and x > HX:
            return self._port_ground(x, y)
        if x is not None and x < -HX:
            return self._west_ground(x, y)
        if y < -36.34 and x is not None and any(abs(x - cx) <= FAV_STAIR_HALF + 0.05 for cx in self.FAV_STAIR_X):
            return self.fav_h(x, y)
        if y < -36.5:
            return self.fav_h(x, y)
        if -36.5 <= y < -20.0:
            return 1.0
        if x is not None and 4.3 <= y <= 7.56 and any(abs(x - sx) <= STAIR_HALF for sx in STAIR_X):
            _sea_st = lambda yy: 1.01 if yy < 5.60 else (0.75 if yy < 6.21 else (0.50 if yy < 6.81 else (0.25 if yy < 7.42 else 0.0)))
            return max(_sea_st(y - 0.14), _sea_st(y + 0.14))
        if 4.3 <= y <= 5.0:
            return 1.0 if (x is not None and any(abs(x - gx) <= 2.8 for gx in STONE_GAP_X)) else 1.38
        if -1.0 <= y <= 5.0:
            return 1.0
        if -20.0 <= y < -1.0:
            return 0.85
        if 26.0 < y <= 31.0:
            return -0.55 * (y - 26.0) / 5.0
        if y > 31.0:
            return self.seabed_z(y)
        return 0.0

    def _remove_overlapping_buildings(self):
        items = []
        for ch in self.statics.getChildren():
            bsz = ch.getTag("bldg_size")
            if not bsz:
                continue
            hh = ch.getH() % 90.0
            if min(hh, 90.0 - hh) > 0.5:
                continue
            w, d, h = (float(v) for v in bsz.split(","))
            rad = math.radians(ch.getH())
            cs, sn = abs(math.cos(rad)), abs(math.sin(rad))
            hw, hd = (w * cs + d * sn) * 0.5, (w * sn + d * cs) * 0.5
            cx, cy = ch.getX(), ch.getY()
            items.append((ch, cx - hw, cx + hw, cy - hd, cy + hd, w * d))
        items.sort(key=lambda t: -t[5])
        kept, removed = [], 0
        for it in items:
            clash = False
            for k in kept:
                if min(it[2], k[2]) - max(it[1], k[1]) > 0.6 and min(it[4], k[4]) - max(it[3], k[3]) > 0.6:
                    clash = True
                    break
            if clash:
                it[0].removeNode()
                removed += 1
            else:
                kept.append(it)
        print("overlapping buildings removed:", removed)

    def _fill_facade_gaps(self):
        place = getattr(self, "_facade_place", None)
        if place is None:
            return
        occ = []
        for ch in self.statics.getChildren():
            bsz = ch.getTag("bldg_size")
            if not bsz or not (-62.0 < ch.getY() < -18.0):
                continue
            w, d, _h = (float(v) for v in bsz.split(","))
            rad = math.radians(ch.getH())
            hw = (w * abs(math.cos(rad)) + d * abs(math.sin(rad))) * 0.5
            occ.append((ch.getX() - hw - 0.3, ch.getX() + hw + 0.3))
        occ += [(sx - STAIR_SAFE, sx + STAIR_SAFE) for sx in tuple(STAIR_X) + tuple(self.FAV_STAIR_X)]
        occ += [(c - CROSS_STREET_W * 0.5, c + CROSS_STREET_W * 0.5) for c in range(-375, 400, 125)]
        occ.sort()
        merged = []
        for a_, b_ in occ:
            if merged and a_ <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b_))
            else:
                merged.append((a_, b_))
        x_lo, x_hi = -HX + 2.0, HX - 10.0
        voids, cur = [], x_lo
        for a_, b_ in merged:
            if a_ > cur:
                voids.append((cur, min(a_, x_hi)))
            cur = max(cur, b_)
            if cur >= x_hi:
                break
        if cur < x_hi:
            voids.append((cur, x_hi))
        rng2 = random.Random(1234)
        filled = 0
        for (fa, fb) in voids:
            span = fb - fa
            if span < 9.0:
                continue
            n = max(1, int(round(span / 13.5)))
            while span / n > 20.0:
                n += 1
            while n > 1 and span / n < 8.5:
                n -= 1
            ws = [rng2.uniform(0.8, 1.2) for _ in range(n)]
            tot, xx = sum(ws), fa
            for k in range(n):
                wl = span * ws[k] / tot
                place(xx, wl)
                xx += wl
                filled += 1
        print("facade gap buildings added:", filled)

    def _clear_stair_zones(self):
        strips = [(sx - STAIR_SAFE, sx + STAIR_SAFE, 2.0, 9.0) for sx in STAIR_X]
        strips += [(cx - STAIR_SAFE, cx + STAIR_SAFE, -80.0, -33.0) for cx in self.FAV_STAIR_X]
        removed = 0
        for ch in list(self.statics.getChildren()):
            bsz = ch.getTag("bldg_size")
            if not bsz:
                continue
            w, d, _h = (float(v) for v in bsz.split(","))
            rad = math.radians(ch.getH())
            cs, sn = abs(math.cos(rad)), abs(math.sin(rad))
            hw, hd = (w * cs + d * sn) * 0.5, (w * sn + d * cs) * 0.5
            x0, x1, y0, y1 = ch.getX() - hw, ch.getX() + hw, ch.getY() - hd, ch.getY() + hd
            if any(x1 > a and x0 < b and y1 > c and y0 < e for (a, b, c, e) in strips):
                ch.removeNode()
                removed += 1
        print("buildings removed from stair zones:", removed)

    def collect_solids(self):
        self.solids = []
        for _ch in self.statics.getChildren():
            if _ch.getName() == "street_wire" or _ch.hasTag("nosolid"):
                continue
            bsz = _ch.getTag("bldg_size")
            if bsz:
                w, d, h = (float(v) for v in bsz.split(","))
                cx, cy, z0 = _ch.getX(), _ch.getY(), _ch.getZ()
                rad = math.radians(_ch.getH())
                cs, sn = abs(math.cos(rad)), abs(math.sin(rad))
                hw, hd = (w * cs + d * sn) * 0.5, (w * sn + d * cs) * 0.5
                self.solids.append((cx - hw, cx + hw, cy - hd, cy + hd, z0, z0 + h, cx, cy))
                continue
            try:
                _mn, _mx = _ch.getTightBounds()
            except Exception:
                continue
            if _mn is None or _mx is None:
                continue
            w, d, h = _mx.getX() - _mn.getX(), _mx.getY() - _mn.getY(), _mx.getZ() - _mn.getZ()
            if h < 0.5 or w > 55.0 or d > 55.0:
                continue
            cx, cy = (_mn.getX() + _mx.getX()) * 0.5, (_mn.getY() + _mx.getY()) * 0.5
            tr = _ch.getTag("trunk_r")
            if tr:
                rr = float(tr)
                px, py = _ch.getX(), _ch.getY()
                self.solids.append((px - rr, px + rr, py - rr, py + rr, _mn.getZ(), _mx.getZ(), px, py))
                continue
            if min(w, d) < 0.12:
                if h >= 3.0 and max(w, d) >= 2.0 and _mn.getZ() <= self.ground_z(cy) + 0.4:
                    self.solids.append((min(_mn.getX(), cx - 0.25), max(_mx.getX(), cx + 0.25),
                                        min(_mn.getY(), cy - 0.25), max(_mx.getY(), cy + 0.25),
                                        _mn.getZ(), _mn.getZ() + min(h, 5.0), cx, cy))
                continue
            if abs(cy - 4.65) < 0.6 and h <= 0.6:
                continue
            if abs(cy - 5.05) < 0.35 and h <= 1.05:
                cuts = sorted([(sx - STAIR_HALF - 0.6, sx + STAIR_HALF + 0.6) for sx in STAIR_X])
                x0, x1 = _mn.getX(), _mx.getX()
                cur = x0
                for g0, g1 in cuts:
                    if g0 > cur + 0.2 and g0 < x1:
                        self.solids.append((cur, min(g0, x1), _mn.getY(), _mx.getY(), _mn.getZ(), _mx.getZ(), (cur + min(g0, x1)) * 0.5, cy))
                    cur = max(cur, g1)
                if x1 - cur > 0.2:
                    self.solids.append((max(cur, x0), x1, _mn.getY(), _mx.getY(), _mn.getZ(), _mx.getZ(), (max(cur, x0) + x1) * 0.5, cy))
                continue
            gz = self.ground_z(cy)
            if _mn.getZ() > gz + 0.35 or _mx.getZ() < gz + 0.5:
                continue
            self.solids.append((_mn.getX(), _mx.getX(), _mn.getY(), _mx.getY(), _mn.getZ(), _mx.getZ(), cx, cy))
        _cuts = sorted([(gx - 2.8, gx + 2.8) for gx in STONE_GAP_X] + [(sx - STAIR_HALF - 0.5, sx + STAIR_HALF + 0.5) for sx in STAIR_X])
        _cur = -HX
        for _g0, _g1 in _cuts:
            if _g0 > _cur + 0.5:
                self.solids.append((_cur, _g0, 4.3, 5.0, 1.0, 1.38, (_cur + _g0) * 0.5, 4.65))
            _cur = max(_cur, _g1)
        if HX - _cur > 0.5:
            self.solids.append((_cur, HX, 4.3, 5.0, 1.0, 1.38, (_cur + HX) * 0.5, 4.65))

        def _in_stair(sol):
            for sx in STAIR_X:
                if abs(sol[6] - sx) < STAIR_HALF + 0.2 and 3.5 < sol[7] < 9.0:
                    return True
            for fx in self.FAV_STAIR_X:
                if abs(sol[6] - fx) < FAV_STAIR_HALF - 0.2 and sol[7] < -33.0:
                    return True
            return False

        self.solids = [sol for sol in self.solids if not _in_stair(sol)]
        self.solids.extend(getattr(self, "_ext_solids", ()))
        self.solids.extend(getattr(self, "_fav_solids", ()))
        self._rebuild_solid_bins()
        print("solids:", len(self.solids))

    def _rebuild_solid_bins(self):
        bins = {}
        for s in self.solids:
            b0 = int(math.floor((s[0] - 4.0) / 25.0))
            b1 = int(math.floor((s[1] + 4.0) / 25.0))
            for b in range(b0, b1 + 1):
                bins.setdefault(b, []).append(s)
        self._solid_bins = bins

    def collide(self):
        cand = self._solid_bins.get(int(math.floor(self.x / 25.0)), ()) if self._solid_bins else self.solids
        r = PLAYER_RADIUS
        if cand:
            feet = self.swim_z if self.is_swimming else getattr(self, "_feet_z", 0.0)
            for _ in range(2):
                pushed = False
                for (x0, x1, y0, y1, z0, z1, cx, cy) in cand:
                    if feet > z1 - 0.25 or feet + 1.7 < z0:
                        continue
                    if abs(self.x - cx) > (x1 - x0) * 0.5 + r + 0.05 or abs(self.y - cy) > (y1 - y0) * 0.5 + r + 0.05:
                        continue
                    nx, ny = min(max(self.x, x0), x1), min(max(self.y, y0), y1)
                    dx, dy = self.x - nx, self.y - ny
                    d2 = dx * dx + dy * dy
                    if d2 > r * r:
                        continue
                    pushed = True
                    if d2 > 1e-9:
                        dl = math.sqrt(d2)
                        self.x, self.y = nx + dx / dl * r, ny + dy / dl * r
                    else:
                        exits = [(self.x - x0 + r, 0), (x1 - self.x + r, 1), (self.y - y0 + r, 2), (y1 - self.y + r, 3)]
                        exits.sort()
                        side = exits[0][1]
                        if side == 0:
                            self.x = x0 - r
                        elif side == 1:
                            self.x = x1 + r
                        elif side == 2:
                            self.y = y0 - r
                        else:
                            self.y = y1 + r
                if not pushed:
                    break
        for v in getattr(self, "vehicles", []):
            if v.get("dyn") is None or v.get("sunk") or v["root"].isHidden():
                continue
            vx, vy = v["x"], v["y"]
            if abs(vx - self.x) > 5.0 or abs(vy - self.y) > 5.0:
                continue
            vfx, vfy = self._car_forward(v)
            for (cx, cy, cr) in self._car_circles(vx, vy, vfx, vfy, v["fname"]):
                dx, dy = self.x - cx, self.y - cy
                d2, rr = dx * dx + dy * dy, cr + r
                if d2 < rr * rr:
                    d = math.sqrt(d2) or 0.01
                    self.x, self.y = cx + dx / d * rr, cy + dy / d * rr

    def set_key(self, name, value):
        self.keys[name] = value

    def _on_b(self):
        self.keys["back"] = 1
        if self.driving is None:
            self.try_beg()

    def _make_sky(self):
        R, LAT, LON = 400.0, 20, 28
        vd = GeomVertexData("sky_grad", GeomVertexFormat.getV3c4(), Geom.UHDynamic)
        vw, cw = GeomVertexWriter(vd, "vertex"), GeomVertexWriter(vd, "color")
        self._sky_dirs = []
        for i in range(LAT + 1):
            phi = math.pi * i / LAT
            sp, cp = math.sin(phi), math.cos(phi)
            for j in range(LON + 1):
                th = 2.0 * math.pi * j / LON
                dx, dy, dz = sp * math.cos(th), sp * math.sin(th), cp
                self._sky_dirs.append((dx, dy, dz))
                vw.addData3(R * dx, R * dy, R * dz)
                cw.addData4(0.5, 0.6, 0.8, 1.0)
        prim = GeomTriangles(Geom.UHStatic)
        for i in range(LAT):
            for j in range(LON):
                a = i * (LON + 1) + j
                b = a + LON + 1
                prim.addVertices(a, b, a + 1)
                prim.addVertices(a + 1, b, b + 1)
        geom = Geom(vd); geom.addPrimitive(prim)
        gn = GeomNode("sky_grad"); gn.addGeom(geom)
        gn.setBounds(OmniBoundingVolume()); gn.setFinal(True)
        np_ = self.render.attachNewNode(gn)
        np_.setBin("background", 0); np_.setDepthTest(False); np_.setDepthWrite(False)
        np_.setLightOff(1); np_.setFogOff(1); np_.setTwoSided(True)
        self._sky_vd = vd

        cimg = PNMImage(128, 128, 4)
        for yy in range(128):
            for xx in range(128):
                u, v = xx * math.tau / 128.0, yy * math.tau / 128.0
                n = (0.50 + 0.25 * math.sin(u + v) * math.cos(u - 2 * v)
                     + 0.15 * math.sin(2 * u + 3 * v) + 0.10 * math.cos(3 * u - v))
                a = max(0.0, min(0.72, (n - 0.42) * 1.45))
                cimg.setXelA(xx, yy, 1.0, 1.0, 1.0, a)
        ctex = Texture("clouds_tex"); ctex.load(cimg)
        ctex.setWrapU(Texture.WMRepeat); ctex.setWrapV(Texture.WMRepeat)
        ctex.setMinfilter(Texture.FTLinear)

        cld_vd = GeomVertexData("clouds", GeomVertexFormat.getV3c4t2(), Geom.UHStatic)
        cvw, ccw, ctw = (GeomVertexWriter(cld_vd, k) for k in ("vertex", "color", "texcoord"))
        R_c, LAT_c, LON_c = 370.0, 10, 24
        for i in range(LAT_c + 1):
            phi = (math.pi * 0.48) * (i / float(LAT_c))
            sp, cp = math.sin(phi), math.cos(phi)
            fade = max(0.0, min(1.0, (0.48 * math.pi - phi) / 0.35))
            for j in range(LON_c + 1):
                th = 2.0 * math.pi * j / LON_c
                cvw.addData3(R_c * sp * math.cos(th), R_c * sp * math.sin(th), R_c * cp)
                ccw.addData4(1.0, 1.0, 1.0, fade)
                ctw.addData2(j / float(LON_c) * 3.0, i / float(LAT_c) * 1.5)
        cprim = GeomTriangles(Geom.UHStatic)
        for i in range(LAT_c):
            for j in range(LON_c):
                a = i * (LON_c + 1) + j
                b = a + LON_c + 1
                cprim.addVertices(a, b, a + 1); cprim.addVertices(a + 1, b, b + 1)
        cgeom = Geom(cld_vd); cgeom.addPrimitive(cprim)
        cgn = GeomNode("clouds_dome"); cgn.addGeom(cgeom)
        cgn.setBounds(OmniBoundingVolume()); cgn.setFinal(True)
        cld_np = np_.attachNewNode(cgn)
        cld_np.setTexture(ctex); cld_np.setTransparency(TransparencyAttrib.MAlpha)
        cld_np.setBin("background", 1); cld_np.setDepthTest(False); cld_np.setDepthWrite(False)
        cld_np.setTwoSided(True); cld_np.setLightOff(1); cld_np.setFogOff(1)
        self._cloud_dome = cld_np
        return np_

    def _set_sky(self, key):
        pass

    def _toggle_rain(self):
        self.rain_level = 0.0 if self.rain_level > 0.1 else 0.7
        self._apply_sky(force=True)

    def _cycle_weather(self):
        self._weather_idx = (getattr(self, "_weather_idx", 0) + 1) % len(self._weather_states)
        name, lvl, flvl = self._weather_states[self._weather_idx]
        self.rain_level = lvl
        self._fog_lvl = flvl
        self._weather_timer = 90.0
        self._apply_sky(force=True)
        if hasattr(self, "_flash_money"):
            self._flash_money("WEATHER: " + name, (0.75, 0.90, 1.0, 1), 1.6)

    def _get_ground_light_tex(self):
        if getattr(self, "_glight_tex", None) is None:
            img = PNMImage(64, 64, 4)
            for yy in range(64):
                for xx in range(64):
                    dx, dy = (xx - 31.5) / 31.5, (yy - 31.5) / 31.5
                    r2 = dx * dx + dy * dy
                    a = max(0.0, math.exp(-r2 * 2.5) - 0.02)
                    img.setXelA(xx, yy, a, a, a, a)
            tex = Texture("ground_light_tex")
            tex.load(img)
            tex.setWrapU(Texture.WMClamp); tex.setWrapV(Texture.WMClamp)
            tex.setMinfilter(Texture.FTLinear)
            self._glight_tex = tex
        return self._glight_tex

    def _add_ground_light(self, x, y, z, radius, col, slope_r=0.0):
        if getattr(self, "_night_lights", None) is None:
            return None
        piv = self._night_lights.attachNewNode("gl_piv")
        piv.setPos(x, y, z)
        if slope_r:
            piv.setR(slope_r)
        cm = CardMaker("gl_pool")
        cm.setFrame(-radius, radius, -radius, radius)
        nd = piv.attachNewNode(cm.generate())
        nd.setP(-90.0)
        nd.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
        nd.setTransparency(TransparencyAttrib.MAlpha)
        nd.setDepthWrite(False)
        nd.setBin("fixed", 17)
        nd.setTexture(self._get_ground_light_tex())
        nd.setColor(col[0], col[1], col[2], col[3])
        return piv

    def _apply_sky(self, force=False):
        h = self.hour % 24.0
        lvl = getattr(self, "rain_level", 0.0)
        fl = getattr(self, "_fog_lvl", 0.0)
        if not force and abs(h - getattr(self, "_sky_last_h", -99.0)) < 0.03 and abs(lvl - getattr(self, "_sky_last_r", -1.0)) < 0.02 and abs(fl - getattr(self, "_sky_last_f", -1.0)) < 0.02:
            return
        self._sky_last_h, self._sky_last_r, self._sky_last_f = h, lvl, fl

        stops = (
            (0.0,  (0.11, 0.16, 0.30), (0.09, 0.13, 0.26), (0.05, 0.08, 0.18), (0.03, 0.05, 0.12)),
            (5.2,  (0.72, 0.38, 0.38), (0.76, 0.44, 0.44), (0.38, 0.32, 0.52), (0.12, 0.16, 0.34)),
            (6.5,  (0.98, 0.72, 0.44), (0.96, 0.60, 0.40), (0.64, 0.68, 0.86), (0.26, 0.48, 0.80)),
            (11.5, (0.76, 0.88, 0.98), (0.56, 0.78, 0.96), (0.36, 0.64, 0.92), (0.16, 0.42, 0.80)),
            (16.6, (0.94, 0.72, 0.46), (0.90, 0.58, 0.34), (0.52, 0.62, 0.82), (0.22, 0.42, 0.76)),
            (17.9, (0.99, 0.50, 0.16), (0.96, 0.38, 0.18), (0.72, 0.26, 0.38), (0.20, 0.13, 0.34)),
            (19.2, (0.62, 0.26, 0.24), (0.44, 0.18, 0.28), (0.22, 0.12, 0.28), (0.07, 0.07, 0.16)),
            (20.5, (0.11, 0.16, 0.30), (0.09, 0.13, 0.26), (0.05, 0.08, 0.18), (0.03, 0.05, 0.12)),
            (24.0, (0.11, 0.16, 0.30), (0.09, 0.13, 0.26), (0.05, 0.08, 0.18), (0.03, 0.05, 0.12)),
        )
        idx = 0
        while idx < len(stops) - 2 and h > stops[idx + 1][0]:
            idx += 1
        h0, *c0 = stops[idx]
        h1, *c1 = stops[idx + 1]
        f = (h - h0) / max(0.01, h1 - h0)
        lerp = lambda a, b, t: tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
        c_hor, c_low, c_mid, c_top = (lerp(c0[k], c1[k], f) for k in range(4))

        haze_mix = max(min(0.65, max(0.0, lvl - 0.15) * 0.75), fl * 0.80)
        if haze_mix > 0.01:
            grey = (0.56, 0.59, 0.62) if 6.0 <= h <= 19.3 else (0.10, 0.12, 0.16)
            c_hor = lerp(c_hor, grey, haze_mix)
            c_low = lerp(c_low, grey, haze_mix * 0.90)
            c_mid = lerp(c_mid, grey, haze_mix * 0.85)
            c_top = lerp(c_top, grey, haze_mix * 0.80)

        dayf = max(0.0, math.sin(math.pi * (h - 5.2) / 14.5)) if 5.2 <= h <= 19.7 else 0.0
        _fr = min(1.0, max(0.0, (h - 5.5) / 14.0))
        az = math.radians(SUN_AZ_RISE + (SUN_AZ_SET - SUN_AZ_RISE) * _fr)
        el = math.radians(5.0 + 55.0 * dayf)
        sx, sy, sz = -math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)
        sun_glow_strength = dayf * (1.0 - min(0.9, max(lvl, fl * 0.8)))
        sun_col = (1.0, 0.65 + 0.30 * dayf, 0.30 + 0.45 * dayf)

        if getattr(self, "_sky_vd", None) is not None:
            cw = GeomVertexWriter(self._sky_vd, "color")
            for dx, dy, dz in self._sky_dirs:
                if dz <= 0.0:
                    col = c_hor
                elif dz < 0.22:
                    col = lerp(c_hor, c_low, dz / 0.22)
                elif dz < 0.55:
                    col = lerp(c_low, c_mid, (dz - 0.22) / 0.33)
                else:
                    col = lerp(c_mid, c_top, (dz - 0.55) / 0.45)
                if sun_glow_strength > 0.02 and dz > -0.05:
                    dot = max(0.0, dx * sx + dy * sy + dz * sz)
                    g_add = (dot ** 8) * 0.45 * sun_glow_strength + (dot ** 90) * 0.85 * sun_glow_strength
                    if g_add > 0.002:
                        col = (min(1.0, col[0] + sun_col[0] * g_add), min(1.0, col[1] + sun_col[1] * g_add), min(1.0, col[2] + sun_col[2] * g_add))
                cw.setData4(col[0], col[1], col[2], 1.0)

        if getattr(self, "fog", None) is not None:
            self.fog.setColor(*c_hor)
        if getattr(self, "lm_fog", None) is not None:
            self.lm_fog.setColor(*c_hor)
        self.setBackgroundColor(*c_hor)

        ov = 1.0 - 0.50 * max(0.0, lvl - 0.15)
        is_sun = (5.0 <= h < 7.2) or (16.8 <= h < 19.8)
        if is_sun:
            self.amb_light.setColor((0.46 * ov, 0.32 * ov, 0.30 * ov, 1))
            self.sun_light.setColor((1.0 * ov, 0.62 * ov, 0.32 * ov, 1))
            self.sun_np.setHpr(SUN_AZ_RISE + (SUN_AZ_SET - SUN_AZ_RISE) * _fr, -16.0 - 20.0 * dayf, 0)
        elif dayf > 0.03:
            self.amb_light.setColor((0.36 + 0.10 * dayf, 0.38 + 0.10 * dayf, 0.42 + 0.10 * dayf, 1))
            self.sun_light.setColor(((0.55 + 0.42 * dayf) * ov, (0.54 + 0.40 * dayf) * ov, (0.50 + 0.36 * dayf) * ov, 1))
            self.sun_np.setHpr(SUN_AZ_RISE + (SUN_AZ_SET - SUN_AZ_RISE) * _fr, -25 - 45 * dayf, 0)
        else:
            self.amb_light.setColor((0.26, 0.30, 0.44, 1))
            self.sun_light.setColor((0.36, 0.42, 0.60, 1))
            self.sun_np.setHpr(200, -40, 0)
        if getattr(self, "sky_fill", None) is not None:
            self.sky_fill.setColor((0.24, 0.18, 0.18, 1) if is_sun else (0.12 + 0.14 * dayf, 0.14 + 0.16 * dayf, 0.18 + 0.20 * dayf, 1))

        if getattr(self, "_cloud_dome", None) is not None:
            cc = lerp(c_low, (1.0, 0.96, 0.90) if 6.5 <= h <= 17.5 else c_hor, 0.45)
            self._cloud_dome.setColorScale(cc[0], cc[1], cc[2], (0.28 + 0.55 * dayf) if lvl < 0.3 else 0.72)

        nl = getattr(self, "_night_lights", None)
        if nl is not None:
            nl.show() if (h >= 16.9 or h < 6.6) else nl.hide()

    def _update_clock_hud(self):
        hh, mm = int(self.hour) % 24, int((self.hour - int(self.hour)) * 60.0) % 60
        key = hh * 60 + mm
        if getattr(self, "_clock_key", None) == key:
            return
        self._clock_key = key
        if getattr(self, "clock_hud", None) is None:
            try:
                from direct.gui.OnscreenText import OnscreenText as _OSTc
                self.clock_hud = _OSTc(text="", pos=(0.0, 0.90), scale=0.07, fg=(1, 1, 1, 1),
                                       shadow=(0, 0, 0, 0.8), parent=self.aspect2d, mayChange=True, **self._hud_font_kw())
            except Exception:
                self.clock_hud = False
        if self.clock_hud:
            self.clock_hud.setText("%02d:%02d" % (hh, mm))

    def _update_shadows(self):
        h = self.hour
        dayf = max(0.0, math.sin(math.pi * (h - 6.0) / 13.0)) if 6.0 <= h <= 19.0 else 0.0
        ao_tex = self._get_car_ao_tex()
        dims_map = {
            "proc_supercar.proc": (4.94, 1.88), "proc_police.proc": (4.92, 1.86),
            "proc_roadster.proc": (4.68, 1.82), "rx7.bam": (4.32, 1.82),
            "challenger.bam": (5.02, 2.00), "motorcycle.bam": (2.12, 0.72),
        }
        dims_map.update(CAR_DIMS_EXTRA)

        def _sync_ao(item, is_traffic=False):
            if item.get("fname") == "helicopter.bam" or item.get("root") is None:
                return
            ao = item.get("ao_np")
            if ao is None:
                L_v, W_v = dims_map.get(item["fname"], (4.60, 1.85))
                cm = CardMaker("car_ao")
                cm.setFrame(-W_v * 0.62, W_v * 0.62, -L_v * 0.54, L_v * 0.54)
                ao = self.render.attachNewNode(cm.generate())
                ao.setP(-90.0)
                ao.setTexture(ao_tex)
                ao.setTransparency(TransparencyAttrib.MAlpha)
                ao.setDepthWrite(False)
                ao.setLightOff(1)
                ao.setBin("fixed", 15)
                ao.setColorScale(1.0, 1.0, 1.0, CAR_AO_STRENGTH)
                item["ao_np"] = ao
            vis = not item["root"].isHidden() and not item.get("sunk")
            if is_traffic:
                vis = vis and (item.get("state") != "parked") and (abs(item["x"] - self.x) < 75.0)
            if not vis:
                ao.hide()
            else:
                ao.show()
                iy = item.get("lane_y", item["y"]) if is_traffic else item["y"]
                gz = item.get("cz", self.ground_z(iy, item["x"])) if (is_traffic and item.get("state") == "crashed") else self.ground_z(iy, item["x"])
                ah = item["root"].getH()
                k_ao = (round(item["x"], 2), round(iy, 2), round(gz, 2), round(ah, 1))
                if item.get("_ao_k") != k_ao:
                    item["_ao_k"] = k_ao
                    ao.setPos(item["x"], iy, gz + 0.018)
                    ao.setH(ah)

        for v in getattr(self, "vehicles", []):
            _sync_ao(v, is_traffic=False)
        for c in getattr(self, "traffic", []):
            _sync_ao(c, is_traffic=True)

        cs = getattr(self, "_char_shadow", None)
        if dayf <= 0.03:
            if getattr(self, "_ns_np", None) is not None:
                self._ns_np.hide()
            a, b = -0.45, -0.30
        else:
            d = self.render.getRelativeVector(self.sun_np, Vec3(0, 1, 0))
            dz = min(d.getZ(), -0.30)
            a, b = d.getX() / dz, d.getY() / dz
            self._update_near_shadows(a, b, dayf)
        if self.char is None:
            return
        if cs is None:
            cm = CardMaker("char_shadow")
            cm.setFrame(-0.5, 0.5, 0.0, 1.0)
            cs = self._char_shadow = self.render.attachNewNode(cm.generate())
            cs.setTexture(ao_tex)
            cs.setTransparency(TransparencyAttrib.MAlpha)
            cs.setDepthWrite(False)
            cs.setLightOff(1)
            cs.setBin("fixed", 16)
            cs.setDepthOffset(2)
        if self.char.isHidden() or self.driving is not None:
            cs.hide()
            return
        cs.show()
        ox, oy = -a, -b
        ln = math.hypot(ox, oy)
        ux, uy = (ox / ln, oy / ln) if ln > 1e-4 else (0.0, 1.0)
        length = min(2.4, PLAYER_HEIGHT_M * ln) + 0.55
        cs.setPos(self.x - ux * 0.30, self.y - uy * 0.30, self._feet_z + 0.025)
        cs.setHpr(math.degrees(math.atan2(-ux, uy)), -90.0, 0.0)
        cs.setScale(0.85, 1.0, length)
        cs.setColorScale(1.0, 1.0, 1.0, CHAR_SHADOW_ALPHA / 0.10 * (0.6 + 0.4 * dayf) * (1.0 - 0.5 * getattr(self, "rain_level", 0.0)))

    @staticmethod
    def _convex_hull(pts):
        pts = sorted(set(pts))
        if len(pts) < 3:
            return pts

        def _cr(o, p1, p2):
            return (p1[0] - o[0]) * (p2[1] - o[1]) - (p1[1] - o[1]) * (p2[0] - o[0])
        lo = []
        for q in pts:
            while len(lo) >= 2 and _cr(lo[-2], lo[-1], q) <= 0:
                lo.pop()
            lo.append(q)
        up = []
        for q in reversed(pts):
            while len(up) >= 2 and _cr(up[-2], up[-1], q) <= 0:
                up.pop()
            up.append(q)
        return lo[:-1] + up[:-1]

    def _ns_fill(self, gn, polys, expand):
        gn.removeAllGeoms()
        if not polys:
            return
        vd = GeomVertexData("ns", GeomVertexFormat.getV3(), Geom.UHDynamic)
        vw = GeomVertexWriter(vd, "vertex")
        prim = GeomTriangles(Geom.UHDynamic)
        n = 0
        for hull, z in polys:
            if expand > 0.0:
                cx = sum(q[0] for q in hull) / len(hull)
                cy = sum(q[1] for q in hull) / len(hull)
                pts = []
                for (x, y) in hull:
                    dx, dy = x - cx, y - cy
                    dl = math.hypot(dx, dy) or 1.0
                    pts.append((x + dx / dl * expand, y + dy / dl * expand))
            else:
                pts = hull
            for (x, y) in pts:
                vw.addData3(x, y, z)
            for k in range(1, len(pts) - 1):
                prim.addVertices(n, n + k, n + k + 1)
            n += len(pts)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        gn.addGeom(geom)

    def _update_near_shadows(self, a, b, dayf):
        if not NEAR_SHADOWS:
            return

    def _skip_hour(self):
        self.hour = (self.hour + 1.0) % 24.0
        self._apply_sky(force=True)

    # ---------- الصوت والواجهة والخريطة ----------
    def _ensure_nfs_sfx(self):
        if "crash_real.mp3" in self.sfx:
            self.sfx["crash_hit.wav"] = self.sfx["crash_real.mp3"]
        sdir = os.path.join(_base_dir(), "sfx_gen")
        try:
            os.makedirs(sdir, exist_ok=True)
        except Exception:
            return
        sr, fade = 22050, 1100

        def _write_wav(fname, samples):
            path = os.path.join(sdir, fname)
            if not os.path.exists(path):
                with wave.open(path, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sr)
                    wf.writeframes(b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples))
            return path

        def _seamless(buf):
            n = len(buf) - fade
            out = buf[:n]
            for i in range(fade):
                u = i / float(fade)
                out[i] = out[i] * u + buf[n + i] * (1.0 - u)
            return out

        def _make_eng(f0, harms, rasp, turbo_hz=0.0, wobble=0.0):
            f = float(max(2, round(f0 / 2.0) * 2))
            idle_buf, load_buf, rng, lp1, lp2 = [], [], random.Random(int(f0 * 100)), 0.0, 0.0
            for i in range(int(sr * (1.0 + fade / float(sr)))):
                t = i / sr
                ph = 2.0 * math.pi * f * t
                pulse = math.sin(ph) + 0.65 * math.sin(2 * ph) + 0.42 * math.sin(3 * ph) + 0.25 * math.sin(5 * ph)
                sub = 0.28 * math.sin(0.5 * ph)
                w = 1.0 + wobble * math.sin(2.0 * math.pi * 12.0 * t) if wobble else 1.0
                lp1 = lp1 * 0.84 + (0.55 * pulse + sub) * w * 0.16
                idle_buf.append(math.tanh(lp1 * 1.4) * 0.48)
                raw_l = sum(amp * math.sin(h * ph) for h, amp in harms) + sub * 0.8 + rng.uniform(-1, 1) * (rasp * 0.45)
                shaped = math.tanh(raw_l * (1.8 + rasp * 1.4))
                lp2 = lp2 * 0.70 + shaped * 0.30
                s_load = lp2 * 0.85 + shaped * 0.25 + (0.07 * math.sin(2 * math.pi * round(turbo_hz) * t) if turbo_hz > 0 else 0.0)
                load_buf.append(s_load * 0.62)
            return _seamless(idle_buf), _seamless(load_buf)

        try:
            rng, files = random.Random(31), {}
            for fam, args in {
                "small": (46.0, ((1, 0.55), (2, 0.45), (3, 0.20), (4, 0.22)), 0.25, 0.0, 0.0),
                "v8": (34.0, ((1, 0.65), (1.5, 0.35), (2, 0.52), (3, 0.32), (4, 0.25), (6, 0.14)), 0.55, 0.0, 0.12),
                "rotary": (64.0, ((1, 0.50), (2, 0.58), (3, 0.35), (4, 0.28), (5, 0.18), (6, 0.12)), 0.38, 1850.0, 0.18),
                "gtr": (52.0, ((1, 0.52), (2, 0.40), (3, 0.48), (4, 0.25), (6, 0.26), (9, 0.12)), 0.45, 2400.0, 0.0),
            }.items():
                ib, lb = _make_eng(*args)
                files["eng_%s_idle_v3.wav" % fam] = _write_wav("eng_%s_idle_v3.wav" % fam, ib)
                files["eng_%s_load_v3.wav" % fam] = _write_wav("eng_%s_load_v3.wav" % fam, lb)

            files["crash_hit.wav"] = _write_wav("crash_hit_v2.wav", [(math.sin(2 * math.pi * (85 * math.exp(-(i / sr) * 4) + 32) * (i / sr)) * 0.75 + rng.uniform(-0.9, 0.9) * math.exp(-(i / sr) * 16) * 0.55) * math.exp(-(i / sr) * 11) * 0.85 for i in range(int(sr * 0.45))])
            files["service_ok.wav"] = _write_wav("service_ok_v2.wav", [math.sin(2 * math.pi * (520 if i / sr < 0.14 else 780) * (i / sr)) * math.exp(-(i / sr) * 6) * 0.45 for i in range(int(sr * 0.35))])
            for _sk, _f0, _dec, _grit in (("step_asphalt_v1.wav", 165.0, 42.0, 0.25), ("step_sidewalk_v1.wav", 215.0, 52.0, 0.18), ("step_sand_v1.wav", 95.0, 18.0, 0.72)):
                n_st = int(sr * 0.90)
                files[_sk] = _write_wav(_sk, [(math.sin(2 * math.pi * _f0 * ((i % (n_st // 2)) / sr)) * (1 - _grit) + rng.uniform(-0.8, 0.8) * _grit) * (math.exp(-((i % (n_st // 2)) / sr) * _dec) if (i % (n_st // 2)) / sr < 0.18 else 0.0) * 0.55 for i in range(n_st)])
            files["crash_light_v1.wav"] = _write_wav("crash_light_v1.wav", [(math.sin(2 * math.pi * 190 * (i / sr)) * 0.45 + rng.uniform(-0.8, 0.8) * 0.55) * math.exp(-(i / sr) * 22) * 0.65 for i in range(int(sr * 0.24))])
            files["crash_heavy_v1.wav"] = _write_wav("crash_heavy_v1.wav", [(math.sin(2 * math.pi * (72 * math.exp(-(i / sr) * 3.5) + 26) * (i / sr)) * 0.78 + rng.uniform(-1, 1) * math.exp(-(i / sr) * 11) * 0.62) * math.exp(-(i / sr) * 8.5) * 0.92 for i in range(int(sr * 0.55))])

            def _vocal_grunt(f_start, f_end, dur, f_formant, breath, vol):
                buf, y1, y2 = [], 0.0, 0.0
                w = 2.0 * math.pi * f_formant / sr
                r_f = 0.91
                a1, a2 = 2.0 * r_f * math.cos(w), -(r_f * r_f)
                ph = 0.0
                n_s = int(sr * dur)
                for i in range(n_s):
                    u = i / float(max(1, n_s - 1))
                    f0 = f_start + (f_end - f_start) * (u ** 0.75)
                    ph += f0 / sr
                    glottal = (2.0 * (ph % 1.0) - 1.0) + 0.6 * math.sin(2.0 * math.pi * ph)
                    exc = glottal * 0.032 + rng.uniform(-1.0, 1.0) * breath * 0.025
                    y = exc + a1 * y1 + a2 * y2
                    y2, y1 = y1, y
                    env = math.sin(min(1.0, u / 0.14) * math.pi * 0.5) * math.exp(-u * 2.8)
                    buf.append(math.tanh(y * 1.45) * env * vol)
                return buf

            def _hit_sfx(f0, dec, slap, vol, dur=0.22):
                buf, lp = [], 0.0
                for i in range(int(sr * dur)):
                    t = i / float(sr)
                    thump = math.sin(2.0 * math.pi * (f0 * math.exp(-t * 14.0) + 34.0) * t) * math.exp(-t * dec)
                    lp = lp * 0.55 + rng.uniform(-1.0, 1.0) * 0.45
                    crack = lp * math.exp(-t * 42.0) * slap
                    buf.append(math.tanh((thump * 0.85 + crack) * 1.6) * vol)
                return buf

            files["swing_light.wav"] = _write_wav("swing_light_v1.wav", [
                (rng.uniform(-1.0, 1.0) * 0.45 + 0.25 * math.sin(2.0 * math.pi * 240.0 * (i / sr)))
                * math.sin(math.pi * (i / float(int(sr * 0.16)))) ** 1.6 * 0.38
                for i in range(int(sr * 0.16))
            ])
            files["swing_heavy.wav"] = _write_wav("swing_heavy_v1.wav", [
                (rng.uniform(-1.0, 1.0) * 0.55 + 0.35 * math.sin(2.0 * math.pi * 155.0 * (i / sr)))
                * math.sin(math.pi * (i / float(int(sr * 0.24)))) ** 1.4 * 0.48
                for i in range(int(sr * 0.24))
            ])
            files["hit_flesh_light.wav"] = _write_wav("hit_flesh_light_v1.wav", _hit_sfx(115.0, 22.0, 0.75, 0.72, 0.18))
            files["hit_flesh_heavy.wav"] = _write_wav("hit_flesh_heavy_v1.wav", _hit_sfx(82.0, 14.0, 0.95, 0.92, 0.28))
            files["hit_kick.wav"]        = _write_wav("hit_kick_v1.wav",        _hit_sfx(68.0, 12.0, 0.85, 0.95, 0.30))
            files["hit_block.wav"]       = _write_wav("hit_block_v1.wav",       _hit_sfx(130.0, 30.0, 0.35, 0.65, 0.15))
            files["body_fall.wav"]       = _write_wav("body_fall_v1.wav",       _hit_sfx(52.0, 9.5, 0.40, 0.88, 0.38))
            files["pain_1.wav"]   = _write_wav("pain_1_v1.wav",   _vocal_grunt(152.0, 98.0,  0.34, 540.0, 0.25, 0.78))
            files["pain_2.wav"]   = _write_wav("pain_2_v1.wav",   _vocal_grunt(138.0, 86.0,  0.42, 470.0, 0.32, 0.82))
            files["pain_3.wav"]   = _write_wav("pain_3_v1.wav",   _vocal_grunt(166.0, 108.0, 0.30, 620.0, 0.28, 0.76))
            files["ko_groan.wav"] = _write_wav("ko_groan_v1.wav", _vocal_grunt(118.0, 64.0,  0.68, 410.0, 0.45, 0.88))
            files["effort_1.wav"] = _write_wav("effort_1_v1.wav", _vocal_grunt(155.0, 125.0, 0.16, 650.0, 0.55, 0.45))
            files["effort_2.wav"] = _write_wav("effort_2_v1.wav", _vocal_grunt(142.0, 112.0, 0.19, 580.0, 0.60, 0.48))
            for nm, p in files.items():
                if nm == "crash_hit.wav" and "crash_real.mp3" in self.sfx:
                    continue
                self.sfx[nm] = self.loader.loadSfx(Filename.fromOsSpecific(p))
        except Exception as e:
            print("gen sfx failed:", e)

    def _init_nfs_hud(self):
        self.rep = 0
        self.wanted = getattr(self, "wanted", 0)
        try:
            with open(self._money_file, "r", encoding="utf-8") as _mf:
                self.rep = max(0, int(json.load(_mf).get("rep", 0)))
        except Exception:
            pass
        _fkw = self._hud_font_kw()
        self._nfs_panel = self.aspect2d.attachNewNode("nfs_bars")
        self._make_rounded_panel(self._nfs_panel, 0.82, 1.24, -0.785, -0.525, r=0.022, col=(0.0, 0.0, 0.0, 0.35))
        try:
            from direct.gui.OnscreenText import OnscreenText as _OST
            self.rep_text = _OST(text="REP: %d" % self.rep, pos=(0.70, 0.735), scale=0.052, fg=(0.45, 0.88, 1.0, 1), shadow=(0, 0, 0, 0.7), **_fkw)
            self.drift_text = _OST(text="", pos=(0.0, 0.62), scale=0.072, fg=(1.0, 0.72, 0.15, 1), shadow=(0, 0, 0, 0.85), **_fkw)
            self.nfs_title = _OST(text="", pos=(1.03, -0.58), scale=0.048, fg=(0.95, 0.95, 0.95, 1), shadow=(0, 0, 0, 0.8), parent=self._nfs_panel, **_fkw)
        except Exception:
            self.rep_text = self.drift_text = self.nfs_title = None
        self._bar_hp = self._make_hud_bar(self._nfs_panel, "hp", 0.85, -0.66, 0.36, 0.026, (0.25, 0.88, 0.35, 1))
        self._bar_nitro = self._make_hud_bar(self._nfs_panel, "nitro", 0.85, -0.76, 0.36, 0.026, (0.20, 0.82, 1.0, 1))
        self._bar_rpm = self._make_hud_bar(self._nfs_panel, "rpm", 0.85, -0.61, 0.36, 0.026, (0.25, 0.92, 0.45, 1))
        self._nfs_panel.hide()
        self._drift_pts = self._drift_cool = self._crash_cd = 0.0

    def add_rep(self, n):
        n = int(n)
        if n <= 0:
            return
        self.rep = getattr(self, "rep", 0) + n
        self._save_money()
        if getattr(self, "rep_text", None) is not None:
            self.rep_text.setText("REP: %d" % self.rep)

    def _init_minimap(self):
        mm = self.aspect2d.attachNewNode("minimap")
        mm.setPos(-1.08, 0, -0.70)

        def _card(parent, x0, x1, y0, y1, col):
            c = CardMaker("mm_c")
            c.setFrame(x0, x1, y0, y1)
            nd = parent.attachNewNode(c.generate())
            nd.setColor(*col)
            return nd

        _card(mm, -0.250, 0.250, -0.230, 0.230, (0.0, 0.0, 0.0, 0.35)).setTransparency(1)
        _card(mm, -0.240, 0.240, -0.220, 0.220, (0.05, 0.07, 0.10, 1.0))
        rim_c, t_rim = (0.82, 0.88, 0.96, 0.88), 0.0045
        for x0, x1, y0, y1 in (
            (-0.244, 0.244,  0.220, 0.220 + t_rim),
            (-0.244, 0.244, -0.220 - t_rim, -0.220),
            (-0.240 - t_rim, -0.240, -0.220, 0.220),
            ( 0.240,  0.240 + t_rim, -0.220, 0.220),
        ):
            _card(mm, x0, x1, y0, y1, rim_c).setTransparency(1)
        W, H = 1024, 256
        img = PNMImage(W, H)
        img.fill(0.12, 0.45, 0.78)

        def _fill_world(x0, x1, y0, y1, rgb):
            px0 = max(0, min(W - 1, int((x0 + 1920.0) / 2760.0 * W)))
            px1 = max(0, min(W, int((x1 + 1920.0) / 2760.0 * W)))
            py0 = max(0, min(H - 1, int((220.0 - y1) / 480.0 * H)))
            py1 = max(0, min(H, int((220.0 - y0) / 480.0 * H)))
            for yy in range(py0, py1):
                for xx in range(px0, px1):
                    img.setXel(xx, yy, *rgb)

        _fill_world(-1880, -1280, -250, 210, (0.42, 0.44, 0.48))
        for cy, wd in ((-10.5, 25), (140, 18), (-160, 18)):
            _fill_world(-1860, -1280, cy - wd / 2, cy + wd / 2, (0.20, 0.21, 0.24))
        for cx, ww in ((-1310, 18), (-1580, 22), (-1850, 18)):
            _fill_world(cx - ww / 2, cx + ww / 2, -170, 150, (0.20, 0.21, 0.24))
        _fill_world(-1280, -540, -25.8, 4.8, (0.34, 0.36, 0.40))
        _fill_world(-1072.4, -947.6, -492.4, -367.6, (0.36, 0.64, 0.56))
        _fill_world(-540, 500, 5, 28, (0.82, 0.72, 0.48))
        _fill_world(-540, 800, -1, 5, (0.72, 0.70, 0.65))
        _fill_world(-540, 800, -20, -1, (0.22, 0.23, 0.26))
        _fill_world(-540, 500, -36.5, -20, (0.60, 0.58, 0.54))
        _fill_world(500, 800, 5, 20, (0.66, 0.66, 0.64))
        _fill_world(500, 800, -58, -20, (0.50, 0.50, 0.52))
        _fill_world(-440, 440, -175, -36.5, (0.45, 0.34, 0.26))
        tex = Texture("minimap_tex")
        tex.load(img)
        tex.setWrapU(Texture.WMBorderColor)
        tex.setWrapV(Texture.WMBorderColor)
        tex.setBorderColor((0.06, 0.09, 0.13, 1.0))
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        self._mm_map = _card(mm, -0.235, 0.235, -0.215, 0.215, (1, 1, 1, 1))
        self._mm_map.setTexture(tex)
        self._mm_su, self._mm_sv, self._mm_scx, self._mm_scy = 320.0 / 2760.0, 200.0 / 480.0, 0.47 / 320.0, 0.43 / 200.0
        self._mm_map.setTexScale(TextureStage.getDefault(), self._mm_su, self._mm_sv)
        self._mm_cars = [_card(mm, -0.008, 0.008, -0.008, 0.008, (0.92, 0.92, 0.96, 0.88)) for _ in range(8)]
        for nd in self._mm_cars:
            nd.hide()
        self._mm_player = mm.attachNewNode("mm_pl")
        _card(self._mm_player, -0.012, 0.012, -0.014, 0.010, (1.0, 1.0, 1.0, 1))
        _card(self._mm_player, -0.006, 0.006, 0.010, 0.022, (1.0, 0.25, 0.20, 1))
        try:
            from direct.gui.OnscreenText import OnscreenText as _OST
            _fkw = self._hud_font_kw()
            for cx, cz, lbl, sc, col, bw, bh in (
                ( 0.0,    0.218, "N", 0.042, (1.00, 0.84, 0.26, 1.0), 0.026, 0.024),
                ( 0.0,   -0.212, "S", 0.028, (0.86, 0.90, 0.96, 0.88), 0.019, 0.017),
                (-0.220,  0.0,   "W", 0.028, (0.86, 0.90, 0.96, 0.88), 0.020, 0.017),
                ( 0.220,  0.0,   "E", 0.028, (0.86, 0.90, 0.96, 0.88), 0.019, 0.017),
            ):
                self._make_rounded_panel(mm, cx - bw, cx + bw, cz - bh, cz + bh, r=0.007, col=(0.05, 0.07, 0.11, 0.88), segs=3)
                _OST(text=lbl, pos=(cx, cz - sc * 0.28), scale=sc, fg=col, shadow=(0, 0, 0, 0.85), parent=mm, **_fkw)
            _OST(text="ENTER:Car", pos=(-1.08, -0.955), scale=0.036, fg=(0.95, 0.88, 0.45, 0.9), shadow=(0, 0, 0, 0.8), **_fkw)
        except Exception:
            pass

    def _update_minimap(self):
        if not getattr(self, "_mm_map", None):
            return
        self._mm_map.setTexOffset(TextureStage.getDefault(), (self.x + 1920.0) / 2760.0 - self._mm_su * 0.5, (self.y + 260.0) / 480.0 - self._mm_sv * 0.5)
        ang = self.heading if self.driving is None else math.degrees(math.atan2(-self._car_forward(self.driving)[0], self._car_forward(self.driving)[1]))
        self._mm_player.setR(-ang)
        idx = 0
        for v in getattr(self, "vehicles", []):
            if v is self.driving or v.get("sunk") or idx >= len(self._mm_cars):
                continue
            dx, dy = (v["x"] - self.x) * self._mm_scx, (v["y"] - self.y) * self._mm_scy
            if abs(dx) < 0.22 and abs(dy) < 0.20:
                self._mm_cars[idx].setPos(dx, 0, dy)
                self._mm_cars[idx].show()
                idx += 1
        while idx < len(self._mm_cars):
            self._mm_cars[idx].hide()
            idx += 1

    def build_showroom(self):
        pass

    def _toggle_showroom_menu(self):
        pass

    def _close_menu(self):
        self._menu_mode = None

    def _apply_car_upgrades(self, v):
        u, sp, dyn = self.car_upgrades.get(v["fname"], {}), v["spec"], v["dyn"]
        if dyn is not None:
            top = sp.get("top")
            if top:
                ef, tf = u.get("eng", 0) / 3.0, u.get("tires", 0) / 3.0
                dyn.MAX_FWD = sp["max_fwd"] + (top["max_fwd"] - sp["max_fwd"]) * ef
                dyn.GEAR_TOP = tuple(a + (b - a) * ef for a, b in zip(sp["gear_top"], top["gear_top"]))
                dyn.GEAR_ACC = tuple(a + (b - a) * ef for a, b in zip(sp["gear_acc"], top["gear_acc"]))
                dyn.TORQUE_CURVE = tuple(a + (b - a) * ef for a, b in zip(sp["torque_curve"], top["torque_curve"]))
                dyn.GRIP = sp["grip"] + (top["grip"] - sp["grip"]) * tf
                dyn.A_LAT = sp["a_lat"] + (top["a_lat"] - sp["a_lat"]) * tf
                dyn.BRAKE = sp.get("brake", 19.0) + (top["brake"] - sp.get("brake", 19.0)) * tf
            else:
                eng_m, tir_m = 1.0 + 0.12 * u.get("eng", 0), 1.0 + 0.10 * u.get("tires", 0)
                dyn.MAX_FWD, dyn.GEAR_TOP, dyn.GEAR_ACC = sp["max_fwd"] * eng_m, tuple(g * eng_m for g in sp["gear_top"]), tuple(a * eng_m for a in sp["gear_acc"])
                dyn.GRIP, dyn.A_LAT = sp["grip"] * tir_m, sp["a_lat"] * tir_m
            dyn.aero_k = (0.34 * dyn.GEAR_ACC[-1]) / max(dyn.MAX_FWD ** 2, 1.0) * sp.get("drag_m", 1.0) * 0.72
        v["max_hp"] = sp["max_hp"] * (1.0 + 0.30 * u.get("armor", 0))
        v["hp"] = min(v["hp"], v["max_hp"])
        v["upg"] = u

    def _on_menu_key(self, num):
        pass

    def _load_physics_hz(self):
        hz = 120
        p = find_file("SpeedCarbonPhys.ini")
        if p:
            try:
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    for raw in f:
                        ln = raw.split("//", 1)[0].split("#", 1)[0].strip()
                        if ln.lower().startswith("physicshz") and "=" in ln:
                            hz = int(float(ln.split("=", 1)[1].strip()))
                            break
            except Exception:
                pass
        return max(21, min(240, hz))

    def _init_speed_fx(self):
        self._spd_fx, self._spd_lines = self.aspect2d.attachNewNode("speed_fx"), []
        for i in range(14):
            ang = 2.0 * math.pi * i / 14.0
            cm = CardMaker("spl")
            cm.setFrame(-0.0035, 0.0035, -0.09, 0.09)
            nd = self._spd_fx.attachNewNode(cm.generate())
            nd.setR(-math.degrees(ang) + 90.0)
            nd.setTransparency(1)
            nd.setColor(0.92, 0.97, 1.0, 0.0)
            self._spd_lines.append((nd, math.cos(ang), math.sin(ang), (i * 0.29) % 1.0))
        self._spd_fx.hide()
        self._nitro_flames = []

    def _init_car_vfx(self):
        img = PNMImage(32, 32, 4)
        for yy in range(32):
            for xx in range(32):
                dx, dy = (xx - 15.5) / 15.5, (yy - 15.5) / 15.5
                img.setXelA(xx, yy, 1.0, 1.0, 1.0, min(1.0, max(0.0, math.exp(-(dx * dx + dy * dy) * 3.8) - 0.02)))
        tex = Texture("vfx_puff")
        tex.load(img)
        tex.setMinfilter(Texture.FTLinear)
        self._vfx_tex, self._vfx_pool, self._vfx_idx = tex, [], 0
        p_smk = find_file("smoke_puff.png")
        if p_smk:
            simg = PNMImage()
            if simg.read(Filename.fromOsSpecific(p_smk)):
                W_s, H_s = simg.getXSize(), simg.getYSize()
                if not simg.hasAlpha():
                    simg.addAlpha()
                for yy in range(H_s):
                    for xx in range(W_s):
                        rad = max(0.0, 1.0 - (math.hypot((xx / float(max(1, W_s - 1)) - 0.5) * 2.0, (yy / float(max(1, H_s - 1)) - 0.5) * 2.0)) ** 2) ** 1.5
                        br = simg.getBright(xx, yy)
                        simg.setAlpha(xx, yy, min(1.0, simg.getAlpha(xx, yy) * rad * (0.35 + 0.65 * br)))
                stx = Texture("smoke_clean"); stx.load(simg)
                stx.setWrapU(Texture.WMClamp); stx.setWrapV(Texture.WMClamp); stx.setMinfilter(Texture.FTLinear)
                self._smoke_tex = stx
            else:
                self._smoke_tex = tex
        else:
            self._smoke_tex = tex
        for _ in range(32):
            cm = CardMaker("vfx")
            cm.setFrame(-0.5, 0.5, -0.5, 0.5)
            np_ = self.render.attachNewNode(cm.generate())
            np_.setTexture(tex)
            np_.setBillboardPointEye()
            np_.setTransparency(1)
            np_.setDepthWrite(False)
            np_.hide()
            self._vfx_pool.append({"np": np_, "t": 0.0, "max": 1.0, "vx": 0.0, "vy": 0.0, "vz": 0.0, "s0": 0.4, "s1": 1.6, "r": 1.0, "g": 1.0, "b": 1.0, "a": 0.5, "grav": 0.0})
        self._smoke_cd = self._dmg_smoke_cd = self._bf_flash_t = 0.0
        self._car_fx_root = self.render.attachNewNode("car_lights_fx")
        self._car_fx_root.setLightOff()
        self._brake_lights = []
        for sx in (-0.54, 0.54):
            bl = make_box(0.22, 0.025, 0.065, (1.0, 0.14, 0.12, 1.0))
            bl.reparentTo(self._car_fx_root)
            bl.setPos(sx, -2.30, 0.76)
            self._brake_lights.append(bl)
        self._hl_beams = []
        for sx in (-0.65, 0.65):
            cm = CardMaker("hl")
            cm.setFrame(-1.25, 1.25, 0.0, 11.5)
            hl = self._car_fx_root.attachNewNode(cm.generate())
            hl.setTexture(tex)
            hl.setP(-88.5)
            hl.setPos(sx, 2.25, 0.28)
            hl.setDepthOffset(2)
            hl.setTransparency(1)
            hl.setDepthWrite(False)
            hl.setColor(1.0, 0.96, 0.80, 0.34)
            self._hl_beams.append(hl)
        self._police_bars = []
        for sx, col in ((-0.32, (1.0, 0.15, 0.12, 0.85)), (0.32, (0.15, 0.42, 1.0, 0.85))):
            cm_p = CardMaker("pbar")
            cm_p.setFrame(-0.45, 0.45, -0.45, 0.45)
            pb = self._car_fx_root.attachNewNode(cm_p.generate())
            pb.setTexture(tex)
            pb.setBillboardPointEye()
            pb.setPos(sx, -0.26, 1.54)
            pb.setTransparency(1)
            pb.setDepthWrite(False)
            pb.setColor(*col)
            self._police_bars.append(pb)
        self._bf_flames = []
        self._car_fx_root.hide()

    def _emit_vfx(self, x, y, z, vx, vy, vz, s0, s1, col, life=0.75, grav=0.0, glow=True, smoke=False):
        if not getattr(self, "_vfx_pool", None):
            return
        p = self._vfx_pool[self._vfx_idx]
        self._vfx_idx = (self._vfx_idx + 1) % len(self._vfx_pool)
        p.update({"t": life, "max": life, "vx": vx, "vy": vy, "vz": vz, "s0": s0, "s1": s1, "r": col[0], "g": col[1], "b": col[2], "a": col[3], "grav": grav})
        np_ = p["np"]
        np_.setTexture(getattr(self, "_smoke_tex", self._vfx_tex) if smoke else self._vfx_tex)
        if glow:
            np_.setLightOff()
        else:
            np_.clearLight()
        np_.setPos(x, y, z)
        np_.setScale(s0)
        np_.setColorScale(col[0], col[1], col[2], col[3])
        np_.show()

    def _update_car_vfx(self, dt, v, thr, hand, drifting_now, burnout):
        for p in getattr(self, "_vfx_pool", []):
            if p["t"] > 0.0:
                p["t"] -= dt
                u = 1.0 - max(0.0, p["t"] / p["max"])
                p["vz"] += p["grav"] * dt
                nd = p["np"]
                nd.setPos(nd.getX() + p["vx"] * dt, nd.getY() + p["vy"] * dt, nd.getZ() + p["vz"] * dt)
                nd.setScale(p["s0"] + (p["s1"] - p["s0"]) * u)
                nd.setColorScale(p["r"], p["g"], p["b"], max(0.0, p["a"] * (1.0 - u)))
                if p["t"] <= 0.0:
                    nd.hide()
        if self._bf_flash_t > 0.0:
            self._bf_flash_t -= dt
        if v is None or v.get("dyn") is None:
            if not self._car_fx_root.isHidden():
                self._car_fx_root.hide()
            return
        if self._car_fx_root.getParent() != v["root"]:
            self._car_fx_root.reparentTo(v["root"])
        if self._car_fx_root.isHidden():
            self._car_fx_root.show()
        dyn, night, moto = v["dyn"], (self.hour >= 17.5 or self.hour < 6.5), (v["fname"] == "motorcycle.bam")
        braking = (thr < 0 and dyn.vf > 0.5) or hand
        L_v, W_v = self._car_dims(v["fname"])
        _bl_y = -(L_v * 0.492)
        _bl_x = W_v * 0.285
        _bl_z = 0.70 if v["fname"] == "rx7.bam" else 0.77
        for idx_b, bl in enumerate(self._brake_lights):
            bl.setPos(-_bl_x if idx_b == 0 else _bl_x, _bl_y, _bl_z)
            if moto:
                bl.hide()
            elif braking:
                bl.setColorScale(1.0, 0.14, 0.12, 1.0)
                bl.show()
            elif night:
                bl.setColorScale(0.45, 0.05, 0.05, 1.0)
                bl.show()
            else:
                bl.hide()
        for hl in self._hl_beams:
            hl.show() if night else hl.hide()
        is_cop, phase = ("police" in v["fname"] and getattr(self, "_player_siren", False)), int(self.time * 8.0) % 2
        for idx, pb in enumerate(self._police_bars):
            pb.show() if (is_cop and idx == phase) else pb.hide()
        self._smoke_cd -= dt
        if (drifting_now or burnout) and self._smoke_cd <= 0.0:
            self._smoke_cd = 0.055 if burnout else 0.075
            fx, fy = dyn.fwd()
            rx, ry = -fy, fx
            for side in (-0.82, 0.82):
                self._emit_vfx(v["x"] - fx * 1.45 + rx * side, v["y"] - fy * 1.45 + ry * side, v["z"] + 0.25,
                               random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), random.uniform(0.9, 1.6), 0.45, 2.2, (0.90, 0.90, 0.92, 0.42), life=0.70, smoke=True, glow=False)
        self._dmg_smoke_cd -= dt
        if v["hp"] < v["max_hp"] * 0.35 and self._dmg_smoke_cd <= 0.0:
            self._dmg_smoke_cd = 0.14
            fx, fy = dyn.fwd()
            self._emit_vfx(v["x"] + fx * 1.45, v["y"] + fy * 1.45, v["z"] + 0.95,
                           random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), 1.8, 0.40, 1.9, (0.18, 0.18, 0.20, 0.55), life=0.90, smoke=True, glow=False)

    def _update_speed_fx(self, speed, nitro, v):
        if not getattr(self, "_spd_fx", None):
            return
        sp = abs(speed)
        if self.driving is None or sp < 34.0:
            if not self._spd_fx.isHidden():
                self._spd_fx.hide()
        else:
            if self._spd_fx.isHidden():
                self._spd_fx.show()
            f = min(1.0, (sp - 34.0) / 36.0)
            alpha = 0.14 + 0.26 * f + (0.14 if nitro else 0.0)
            for nd, cx, cy, ph in self._spd_lines:
                u = (self.time * (1.6 + 1.8 * f) + ph) % 1.0
                r = 0.70 + u * 0.65
                nd.setPos(cx * r * 1.25, 0.0, cy * r * 0.88)
                nd.setColor(0.65 if nitro else 0.92, 0.95, 1.0, alpha * math.sin(u * math.pi))

    # ---------- المال والمهام ----------
    def _save_money(self):
        try:
            car_states = {v["fname"]: {"x": round(v["x"], 2), "y": round(v["y"], 2), "h": round(v["h"], 2), "hp": round(v["hp"], 1)}
                          for v in getattr(self, "vehicles", []) if v.get("dyn") is not None and not v.get("sunk")}
            with open(self._money_file, "w", encoding="utf-8") as _mf:
                json.dump({"money": self.money, "rep": getattr(self, "rep", 0), "owned": getattr(self, "owned_cars", ["proc_roadster.proc"]),
                           "upgrades": getattr(self, "car_upgrades", {}),
                           "best_times": getattr(self, "best_times", {}), "last_pos": [round(self.x, 2), round(self.y, 2)],
                           "car_states": car_states}, _mf)
        except Exception:
            pass

    def _money_hud(self):
        if self.money_text is not None:
            self.money_text.setText("CASH: %d DT" % self.money)

    def _flash_money(self, txt, color=(1, 1, 1, 1), t=2.2):
        if self.money_flash is not None:
            self.money_flash.setText(txt)
            self.money_flash.setFg(color)
        self._flash_t = t

    def add_money(self, n, why=""):
        if int(n) <= 0:
            return
        self.money += int(n)
        self._save_money()
        self._money_hud()
        self._flash_money("+%d DT  %s" % (int(n), why), (0.45, 1.0, 0.45, 1))

    def spend_money(self, n, why=""):
        n = int(n)
        if n <= 0:
            return True
        if self.money < n:
            self._flash_money("NOT ENOUGH CASH", (1.0, 0.4, 0.4, 1))
            return False
        self.money -= n
        self._save_money()
        self._money_hud()
        self._flash_money("-%d DT  %s" % (n, why), (1.0, 0.55, 0.45, 1))
        return True

    def lose_money(self, n, why=""):
        n = min(int(n), self.money)
        if n <= 0:
            return
        self.money -= n
        self._save_money()
        self._money_hud()
        self._flash_money("-%d DT  %s" % (n, why), (1.0, 0.4, 0.4, 1))

    def try_beg(self):
        if self.driving is None and not self.is_swimming and self._beg_cd <= 0 and self._beg_t <= 0:
            self._beg_t = 2.5

    def toggle_job(self):
        if self.job is not None:
            self._end_job()
            self._flash_money("JOB CANCELLED", (1.0, 0.7, 0.4, 1))
            return
        if self.driving is None or self.driving.get("dyn") is None:
            self._flash_money("JOB: NEED A CAR (M)", (1.0, 0.85, 0.4, 1))
            return
        tx = 500.0 - random.uniform(120.0, 950.0)
        if abs(tx - self.x) < 120.0:
            tx = 500.0 - (120.0 if self.x > 0 else 950.0)
        d0 = abs(tx - self.x)
        self.job = {"x": tx, "y": -10.5, "pay": int(18 + d0 / 10.0), "t": d0 / 8.5 + 30.0}
        try:
            mk = make_cylinder(1.1, 26.0, (1.0, 0.8, 0.15, 1), 10)
            mk.reparentTo(self.render)
            mk.setPos(tx, -12.5, 0.85)
            mk.setTransparency(1)
            mk.setColorScale(1.0, 0.8, 0.15, 0.45)
            self._job_marker = mk
        except Exception:
            self._job_marker = None

    def _end_job(self):
        self.job = None
        if self.job_text is not None:
            self.job_text.setText("")
        if self._job_marker is not None:
            try:
                self._job_marker.removeNode()
            except Exception:
                pass
            self._job_marker = None

    def buy_coffee(self):
        if not self.is_swimming and math.hypot(self.x - 435.0, self.y + 22.0) < 7.0:
            self.spend_money(3, "LA SIRENE COFFEE")

    def _tick_money(self, dt):
        if self._flash_t > 0:
            self._flash_t -= dt
            if self._flash_t <= 0 and self.money_flash is not None:
                self.money_flash.setText("")
        if self._beg_cd > 0:
            self._beg_cd -= dt
        if self._beg_t > 0:
            self._beg_t -= dt
            self._flash_money("BEGGING...", (1, 1, 1, 1), 0.3)
            if self._beg_t <= 0:
                self._beg_cd = 25.0
                self.add_money(random.randint(1, 4), "BEGGING")
        if self.job is not None:
            self.job["t"] -= dt
            d = math.hypot(self.x - self.job["x"], self.y - self.job["y"])
            if d < 8.0:
                pay = self.job["pay"]
                self._end_job()
                self.add_money(pay, "DELIVERY")
            elif self.job["t"] <= 0:
                self._end_job()
                self._flash_money("JOB FAILED - TOO LATE", (1.0, 0.4, 0.4, 1))
            elif self.job_text is not None:
                self.job_text.setText("DELIVERY %d m | %d s | +%d DT" % (int(d), int(self.job["t"]), self.job["pay"]))
        if self.driving is not None and self.driving.get("dyn") is not None:
            dv_x, dv_y = self.driving["x"], self.driving["y"]
            in_fc_sea = (-HX <= dv_x <= HX and dv_y > 34.0)
            in_ext_sea = ((dv_x < -HX or dv_x > HX) and self.ground_z(dv_y, dv_x) <= -1.5)
            if in_fc_sea or in_ext_sea:
                v = self.driving
                self._end_job()
                self.toggle_car()
                v["y"], v["sunk"] = 48.0, True
                try:
                    v["node"].setPos(v["x"], 48.0, -2.5)
                except Exception:
                    pass
                self.lose_money(40, "CAR LOST AT SEA")

    def toggle_sit(self):
        if self.driving is None and not self.is_swimming:
            self.sitting = not self.sitting

    def _setup_pivot_wheels(self, node, fwd):
        wheels, (fx, fy) = [], fwd if fwd else (0.0, -1.0)
        steer_h = math.degrees(math.atan2(-fx, fy))
        for _np in node.findAllMatches("**/wheel_*"):
            _mn, _mx = _np.getTightBounds(node)
            _r = (_mx.z - _mn.z) * 0.5
            if _r < 0.05:
                continue
            _cx, _cy, _cz = (_mn.x + _mx.x) * 0.5, (_mn.y + _mx.y) * 0.5, (_mn.z + _mx.z) * 0.5
            _piv = node.attachNewNode("wheelsteer_" + _np.getName())
            _piv.setPos(_cx, _cy, _cz)
            _piv.setH(steer_h)
            _spin = _piv.attachNewNode("wheelspin_" + _np.getName())
            _np.wrtReparentTo(_spin)
            wheels.append({"np": _piv, "spin_np": _spin, "radius": _r, "sign": -1.0,
                           "front": (_cx * fx + _cy * fy) > 0.0, "steerable": True, "base_h": steer_h, "angle": 0.0})
        return wheels

    def _setup_vehicle_wheels(self, node, fname, fwd=None):
        try:
            if fname in EXTERNAL_CARS or fname in ("proc_police.proc", "proc_supercar.proc", "proc_roadster.proc",
                         "rx7.bam", "challenger.bam", "motorcycle.bam"):
                wheels = self._setup_pivot_wheels(node, fwd)
                body_grp = node.attachNewNode("car_body")
                for ch in list(node.getChildren()):
                    if ch != body_grp and not ch.getName().startswith("wheelsteer_"):
                        ch.reparentTo(body_grp)
                body_grp.flattenStrong()
                return wheels
        except Exception as e:
            print("wheel setup failed:", fname, e)
        return []

    def _spin_wheels(self, v, ground_speed, dt):
        if not dt or abs(ground_speed) < 0.001:
            return
        for _w in v.get("wheels") or ():
            if _w["radius"] > 0.01:
                _w["angle"] = (_w.get("angle", 0.0) + _w["sign"] * math.degrees(ground_speed * dt / _w["radius"])) % 360.0
                (_w.get("spin_np") or _w["np"]).setP(_w["angle"])

    def _init_drift_marks(self):
        self._skid_pool, self._skid_idx = [], 0
        img = PNMImage(32, 32, 4)
        for y in range(32):
            for x in range(32):
                img.setXelA(x, y, 0.05, 0.05, 0.05, max(0.0, 1.0 - abs(x - 15.5) / 14.0) * 0.55)
        tex = Texture("skid")
        tex.load(img)
        tex.setMinfilter(Texture.FTLinear)
        for _ in range(160):
            q = make_box(0.28, 0.75, 0.01, (1, 1, 1, 1))
            q.reparentTo(self.render)
            q.setTexture(tex)
            q.setTransparency(1)
            q.setDepthWrite(False)
            q.hide()
            self._skid_pool.append(q)

    def _emit_skid(self, v, dyn):
        if not getattr(self, "_skid_pool", None) or (abs(dyn.vl) < 1.6 and not (self.keys["handbrake"] and abs(dyn.vf) > 3.5)) or v["z"] > self.ground_z(v["y"], v["x"]) + 0.18:
            return
        fx, fy = dyn.fwd()
        rx, ry, px, py = -fy, fx, v["x"] - fx * 1.35, v["y"] - fy * 1.35
        if hasattr(self, "_last_skid") and math.hypot(px - self._last_skid[0], py - self._last_skid[1]) < 0.55:
            return
        self._last_skid = (px, py)
        ang = math.degrees(math.atan2(-dyn.vx, dyn.vy)) if math.hypot(dyn.vx, dyn.vy) > 0.5 else dyn.yaw
        for side in (-0.82, 0.82):
            q = self._skid_pool[self._skid_idx]
            self._skid_idx = (self._skid_idx + 1) % len(self._skid_pool)
            q.setPos(px + rx * side, py + ry * side, v["z"] + 0.025)
            q.setHpr(ang, 0, 0)
            q.show()

    def _init_ripples(self):
        self._ripples, self._rip_idx, self._rip_cd = [], 0, 0.0
        img = PNMImage(64, 64, 4)
        for y in range(64):
            for x in range(64):
                r = math.hypot((x - 31.5) / 31.5, (y - 31.5) / 31.5)
                a = math.exp(-((r - 0.72) / 0.11) ** 2) * 0.45 if r < 0.98 else 0.0
                img.setXelA(x, y, 0.88, 0.95, 1.0, a)
        tex = Texture("ripple_ring")
        tex.load(img); tex.setMinfilter(Texture.FTLinear)
        for _ in range(12):
            cm = CardMaker("rip"); cm.setFrame(-0.6, 0.6, -0.6, 0.6)
            r = self.render.attachNewNode(cm.generate())
            r.setP(-90); r.setTexture(tex); r.setTransparency(1)
            r.setDepthWrite(False); r.setLightOff(); r.hide()
            self._ripples.append({"np": r, "t": 0.0, "max": 0.95})

    def _emit_ripple(self, x, y, z):
        if not getattr(self, "_ripples", None):
            return
        rp = self._ripples[self._rip_idx]
        self._rip_idx = (self._rip_idx + 1) % len(self._ripples)
        rp["np"].setPos(x, y, z + 0.03)
        rp["np"].setScale(0.4)
        rp["np"].setColorScale(1, 1, 1, 0.50)
        rp["np"].show()
        rp["t"] = rp["max"]

    def _make_proc_rain_tex(self):
        N = 256
        rng = random.Random(707)
        img = PNMImage(N, N)
        img.fill(0.0, 0.0, 0.0)
        for _ in range(95):
            x0 = rng.randint(0, N - 1)
            y0 = rng.randint(0, N - 1)
            ln = rng.randint(24, 58)
            br = rng.uniform(0.22, 0.55)
            for k in range(ln):
                yy = (y0 + k) % N
                xx = (x0 + int(k * 0.16)) % N
                fade = math.sin(math.pi * k / float(ln))
                img.setXel(xx, yy, br * fade, br * fade, br * 1.08 * fade)
        tex = Texture("proc_rain_overlay")
        tex.load(img)
        tex.setWrapU(Texture.WMRepeat)
        tex.setWrapV(Texture.WMRepeat)
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        return tex

    def _load_fog_tex(self):
        img = PNMImage()
        p = find_file("ground_fog.png")
        if p and img.read(Filename.fromOsSpecific(p)):
            W, H = img.getXSize(), img.getYSize()
            if not img.hasAlpha():
                img.addAlpha()
            for yy in range(H):
                v = yy / float(max(1, H - 1))
                for xx in range(W):
                    u = xx / float(max(1, W - 1))
                    rad = max(0.0, 1.0 - (math.hypot(u - 0.5, v - 0.5) * 2.0) ** 2) ** 1.6
                    br = img.getBright(xx, yy)
                    a = img.getAlpha(xx, yy) * rad
                    # تفتيح لون الضباب إلى رمادي/أبيض ناعم حتى لا يغمّق المباني
                    c = min(1.0, 0.72 + 0.28 * br)
                    img.setXelA(xx, yy, c, c, min(1.0, c * 1.02), min(1.0, a * 0.85))
        else:
            N = 128
            img = PNMImage(N, N, 4)
            for yy in range(N):
                v = yy / float(N - 1)
                for xx in range(N):
                    u = xx / float(N - 1)
                    rad = max(0.0, 1.0 - (math.hypot(u - 0.5, v - 0.5) * 2.0) ** 2) ** 1.6
                    n = 0.55 + 0.22 * math.sin(u * math.tau * 2.0 + v * math.tau) + 0.15 * math.cos(v * math.tau * 3.0 - u * math.tau * 2.0)
                    img.setXelA(xx, yy, 0.92, 0.94, 0.96, max(0.0, min(1.0, rad * n)))
        tex = Texture("ground_fog")
        tex.load(img)
        tex.setWrapU(Texture.WMClamp)
        tex.setWrapV(Texture.WMClamp)
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        return tex

    def _make_fog_slice(self, half_w, height, flat):
        vd = GeomVertexData("fog_slice", GeomVertexFormat.getV3c4t2(), Geom.UHStatic)
        vw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "color", "texcoord"))
        xs = (-1.0, -0.6, 0.0, 0.6, 1.0)
        rows = ((-1.0, 0.0), (-0.6, 1.0), (0.0, 1.0), (0.6, 1.0), (1.0, 0.0)) if flat else ((0.0, 0.0), (0.10, 0.20), (0.30, 1.0), (0.65, 0.55), (1.0, 0.0))
        for t, a in rows:
            for x in xs:
                edge = 0.0 if abs(x) >= 1.0 else 1.0
                if flat:
                    vw.addData3(x * half_w, t * half_w, 0.0)
                    tw.addData2(x * 2.0, t * 2.0)
                else:
                    vw.addData3(x * half_w, 0.0, t * height)
                    tw.addData2(x * half_w / 22.0, t * max(1.0, height / 18.0))
                cw.addData4(1.0, 1.0, 1.0, a * edge)
        prim = GeomTriangles(Geom.UHStatic)
        n = len(xs)
        for r in range(len(rows) - 1):
            for c in range(n - 1):
                i = r * n + c
                prim.addVertices(i, i + 1, i + n + 1)
                prim.addVertices(i, i + n + 1, i + n)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        gn = GeomNode("fog_slice")
        gn.addGeom(geom)
        return self.render.attachNewNode(gn)

    def _make_horizon_veil(self, radius=100.0, segs=32):
        vd = GeomVertexData("horizon", GeomVertexFormat.getV3c4(), Geom.UHDynamic)
        vw, cw = GeomVertexWriter(vd, "vertex"), GeomVertexWriter(vd, "color")
        self._hor_dirs = []
        for h_r, a in HORIZON_ROWS:
            for i in range(segs + 1):
                th = math.tau * i / segs
                dx, dy = math.cos(th), math.sin(th)
                self._hor_dirs.append((dx, dy, a))
                vw.addData3(radius * dx, radius * dy, radius * h_r)
                cw.addData4(1.0, 1.0, 1.0, a)
        prim = GeomTriangles(Geom.UHStatic)
        n = segs + 1
        for r in range(len(HORIZON_ROWS) - 1):
            for c in range(segs):
                i = r * n + c
                prim.addVertices(i, i + 1, i + n + 1)
                prim.addVertices(i, i + n + 1, i + n)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        gn = GeomNode("horizon_veil")
        gn.addGeom(geom)
        self._hor_vd = vd
        np_ = self.render.attachNewNode(gn)
        np_.setTransparency(TransparencyAttrib.MAlpha)
        np_.setBin("background", 1)
        np_.setDepthTest(False)
        np_.setDepthWrite(False)
        np_.setTwoSided(True)
        np_.setLightOff(1)
        np_.setFogOff(1)
        np_.setCollideMask(BitMask32.allOff())
        return np_

    def _init_weather(self):
        self._horizon_np = self._make_horizon_veil()
        ftex = self._load_fog_tex()
        self._fog_stage = TextureStage.getDefault()
        self._fog_slices = []

        # سحب ضباب أرضي عضوية متدرجة بدون حواف مستطيلة (Silent Hill 2 Vibe)
        rng_m = random.Random(313)
        self._mist_cards = []
        for i in range(8):
            w_m = rng_m.uniform(18.0, 28.0)
            h_m = rng_m.uniform(4.2, 7.2)
            cm = CardMaker("mist_%d" % i)
            cm.setFrame(-w_m * 0.5, w_m * 0.5, -0.5, h_m)
            nd = self.render.attachNewNode(cm.generate())
            nd.setTexture(ftex)
            nd.setBillboardAxis()
            nd.setTransparency(TransparencyAttrib.MAlpha)
            nd.setDepthWrite(False)
            nd.setLightOff(1)
            nd.setFogOff(1)
            nd.setBin("transparent", 12)
            nd.setCollideMask(BitMask32.allOff())
            ang = 2.0 * math.pi * i / 8.0 + rng_m.uniform(-0.2, 0.2)
            rad = rng_m.uniform(14.0, 48.0)
            self._mist_cards.append({
                "np": nd, "ox": math.cos(ang) * rad, "oy": math.sin(ang) * rad,
                "vx": rng_m.uniform(-1.2, 1.2), "vy": rng_m.uniform(-0.8, 0.8),
                "ph": rng_m.uniform(0.0, 6.28),
            })

        rng = random.Random(55)
        self._rain_drops = [
            [rng.uniform(-9.0, 9.0), rng.uniform(-9.0, 9.0), rng.uniform(-3.0, 4.5), rng.uniform(9.5, 13.0)]
            for _ in range(RAIN_DROPS)
        ]
        fmt = GeomVertexFormat.getV3c4()
        vd = GeomVertexData("rain_vd", fmt, Geom.UHDynamic)
        vd.setNumRows(RAIN_DROPS * 4)
        prim = GeomTriangles(Geom.UHStatic)
        for i in range(RAIN_DROPS):
            b = i * 4
            prim.addVertices(b, b + 1, b + 2)
            prim.addVertices(b, b + 2, b + 3)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        gn = GeomNode("rain_batch")
        gn.addGeom(geom)
        gn.setBounds(OmniBoundingVolume())
        gn.setFinal(True)
        rnp = self.render.attachNewNode(gn)
        rnp.setTransparency(TransparencyAttrib.MAlpha)
        rnp.setDepthWrite(False)
        rnp.setLightOff(1)
        rnp.setFogOff(1)
        rnp.setTwoSided(True)
        rnp.setBin("transparent", 18)
        self._rain_vd = vd
        self._rain_np = rnp
        self.rain_level = max(0.0, min(1.0, RAIN_LEVEL))
        self._wet = 0.6 * self.rain_level
        self._flash, self._next_bolt, self._thunder_t, self._flash_on = 0.0, random.uniform(6.0, 14.0), -1.0, False
        self._rain_cards = []
        self._init_rain_overlay()
        self._init_wet_road()
        self._load_weather_sfx()
        if self._rain_cards:
            rnp.hide()

    def _weather_tex(self, fname):
        p = find_file(fname) if fname else None
        if not p:
            return None
        try:
            t = self.loader.loadTexture(Filename.fromOsSpecific(p))
            t.setWrapU(Texture.WMRepeat)
            t.setWrapV(Texture.WMRepeat)
            t.setMinfilter(Texture.FTLinear)
            t.setMagfilter(Texture.FTLinear)
            return t
        except Exception as e:
            print("weather texture failed:", fname, e)
            return None

    def _init_rain_overlay(self):
        tex = self._weather_tex(RAIN_OVERLAY_FILE)
        if tex is None:
            tex = self._make_proc_rain_tex()
        scales = ((2.2, 1.5), (3.6, 2.4))
        for i in range(max(1, min(2, RAIN_OVERLAY_LAYERS))):
            cm = CardMaker("rain_overlay%d" % i)
            cm.setFrame(-1.0, 1.0, -1.0, 1.0)
            nd = self.render2d.attachNewNode(cm.generate())
            nd.setTexture(tex)
            nd.setTexScale(TextureStage.getDefault(), scales[i][0], scales[i][1])
            nd.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOne))
            nd.setBin("background", 30 + i)
            nd.setDepthTest(False)
            nd.setDepthWrite(False)
            nd.setLightOff()
            nd.setFogOff()
            self._rain_cards.append((nd, scales[i], 0.55 if i == 0 else 0.34, 0.95 if i == 0 else 0.55))

    def _init_wet_road(self):
        self._wet_tex = self._weather_tex(WET_ROAD_FILE)
        if self._wet_tex is None:
            self._wet_tex = self._make_proc_road_tex(wet=True)
        if self._wet_tex is not None:
            self._road_tex_filter(self._wet_tex)
        self._road_is_wet, self._road_scale = False, ROAD_BRIGHTNESS

    def _update_wet_road(self):
        road, tex = getattr(self, "_road_np", None), getattr(self, "_wet_tex", None)
        if road is None or tex is None:
            return
        wet = self._wet > 0.03
        stage = TextureStage.getDefault()
        if wet != self._road_is_wet:
            self._road_is_wet = wet
            if wet:
                road.setTexture(tex, 1)
                road.setTexGen(stage, TexGenAttrib.MWorldPosition, 1)
                road.setTexScale(stage, 1.0 / WET_ROAD_TILE, 1.0 / WET_ROAD_TILE, 1)
            else:
                road.clearTexture()
                road.setTexGen(stage, TexGenAttrib.MWorldPosition, 1)
                road.setTexScale(stage, 1.0 / 6.0, 1.0 / 6.0, 1)
        wet_f = min(1.0, self._wet / 0.6) if wet else 0.0
        k = ROAD_BRIGHTNESS + (WET_ROAD_BRIGHTNESS - ROAD_BRIGHTNESS) * wet_f
        if abs(k - self._road_scale) > 0.02:
            self._road_scale = k
            road.setColorScale(k, k, k * (1.0 + 0.06 * wet_f), 1.0)
            gnp = getattr(self, "_ground_np", None)
            if gnp is not None:
                c = 1.0 - 0.24 * wet_f
                gnp.setColorScale(c, c, c + 0.03 * wet_f, 1.0)

    def _load_weather_sfx(self):
        self._wx_sfx = {}
        for key, base in RAIN_SFX.items():
            for ext in (".mp3", ".ogg", ".wav"):
                p = find_file(base + ext)
                if p:
                    try:
                        snd = self.loader.loadSfx(Filename.fromOsSpecific(p))
                        if key in ("rain", "wind"):
                            snd.setLoop(True)
                            snd.setVolume(0.0)
                            snd.play()
                        self._wx_sfx[key] = snd
                    except Exception:
                        pass
                    break

    def _init_sky_life(self):
        rng = random.Random(77)

        def mk_tex(name, w, h, fn):
            img = PNMImage(w, h, 4)
            for yy in range(h):
                for xx in range(w):
                    r, g, b, a = fn(xx / (w - 1.0), yy / (h - 1.0))
                    img.setXelA(xx, yy, r, g, b, a)
            t = Texture(name)
            t.load(img)
            t.setWrapU(Texture.WMClamp)
            t.setWrapV(Texture.WMClamp)
            t.setMinfilter(Texture.FTLinear)
            t.setMagfilter(Texture.FTLinear)
            return t

        def sm(x):
            x = max(0.0, min(1.0, x))
            return x * x * (3.0 - 2.0 * x)
        halo_t = mk_tex("sky_halo", 64, 64, lambda u, v: (1.0, 0.93, 0.78, sm(1.0 - math.hypot(u - 0.5, v - 0.5) * 2.0) ** 1.6))
        disc_t = mk_tex("sky_disc", 64, 64, lambda u, v: (1.0, 0.97, 0.88, sm((0.46 - math.hypot(u - 0.5, v - 0.5)) * 18.0)))
        moon_t = mk_tex("sky_moon", 64, 64, lambda u, v: (0.88, 0.90, 0.96, sm((0.46 - math.hypot(u - 0.5, v - 0.5)) * 18.0) * (0.9 - 0.18 * math.sin(u * 17.0) * math.cos(v * 13.0))))
        blobs = [(rng.uniform(0.15, 0.85), rng.uniform(0.28, 0.6), rng.uniform(0.07, 0.16), rng.uniform(0.6, 1.0)) for _ in range(26)]

        def cloud_fn(u, v):
            a = 0.0
            for (bx, by, br, ba) in blobs:
                a += ba * math.exp(-((u - bx) ** 2 / (br * br * 2.2) + (v - by) ** 2 / (br * br * 0.8)))
            a = min(1.0, a * 0.9) * sm(1.0 - abs(u - 0.5) * 2.0) * sm(v * 2.2)
            sh = 0.78 + 0.22 * v
            return (sh, sh, min(1.0, sh + 0.04), a)
        cloud_t = mk_tex("sky_cloud", 128, 64, cloud_fn)
        bird_t = mk_tex("sky_bird", 32, 16, lambda u, v: (0.05, 0.05, 0.06, 1.0 if abs((v - 0.62) + abs(u - 0.5) * 0.9) < 0.11 else 0.0))
        trail_t = mk_tex("sky_trail", 64, 8, lambda u, v: (1.0, 1.0, 1.0, (1.0 - u) ** 1.5 * sm(1.0 - abs(v - 0.5) * 2.0) * 0.55))

        def card(parent, tex, w, h, additive=False, billboard=True):
            cm = CardMaker("sky_card")
            cm.setFrame(-w / 2.0, w / 2.0, -h / 2.0, h / 2.0)
            n = parent.attachNewNode(cm.generate())
            n.setTexture(tex)
            n.setTwoSided(True)
            n.setTransparency(TransparencyAttrib.MAlpha)
            n.setLightOff()
            n.setFogOff()
            n.setDepthWrite(False)
            if additive:
                n.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
            if billboard:
                n.setBillboardPointEye()
            return n
        root = self.render.attachNewNode("sky_life")
        root.setBin("background", 8)
        self._sky_root = root
        self._sun_halo = card(root, halo_t, 1500.0, 1500.0, True)
        self._sun_disc = card(root, disc_t, 230.0, 230.0)
        self._moon = card(root, moon_t, 170.0, 170.0)
        self._clouds = []
        for _ in range(14):
            ang = rng.uniform(0.0, 6.283)
            rad = rng.uniform(700.0, 2100.0)
            c = card(root, cloud_t, rng.uniform(500.0, 1300.0), rng.uniform(200.0, 420.0))
            c.setPos(math.cos(ang) * rad, math.sin(ang) * rad, rng.uniform(420.0, 1000.0))
            self._clouds.append([c, rng.uniform(1.5, 6.0)])
        world = self.render.attachNewNode("sky_world")
        world.setLightOff()
        world.setFogOff()
        self._sky_world = world
        self._birds = []
        for f in range(5):
            fl = {"cx": rng.uniform(-600.0, 600.0), "cy": rng.uniform(-300.0, 300.0), "h": rng.uniform(60.0, 160.0),
                  "r": rng.uniform(80.0, 220.0), "w": rng.uniform(0.10, 0.22), "ph": rng.uniform(0.0, 6.283), "b": []}
            for k in range(7):
                bn = card(world, bird_t, 3.2, 1.3)
                fl["b"].append((bn, rng.uniform(-14.0, 14.0), rng.uniform(-14.0, 14.0), rng.uniform(-5.0, 5.0), rng.uniform(0.0, 6.283)))
            self._birds.append(fl)
        self._planes = []
        for k in range(2):
            pn = world.attachNewNode("airliner")
            cyl = make_cylinder(2.3, 44.0, (0.90, 0.91, 0.93, 1.0), 10)
            cyl.reparentTo(pn)
            cyl.setP(-90)
            cyl.setY(-22.0)
            for (bw, bd, bh, bx, by, bz, col) in ((50.0, 7.0, 0.7, 0.0, -2.0, 0.6, (0.86, 0.87, 0.89, 1.0)),
                                                   (16.0, 3.6, 0.5, 0.0, -20.0, 1.4, (0.86, 0.87, 0.89, 1.0)),
                                                   (0.7, 6.0, 8.0, 0.0, -19.0, 1.8, (0.80, 0.12, 0.12, 1.0))):
                b = make_box(bw, bd, bh, col)
                b.reparentTo(pn)
                b.setPos(bx, by, bz)
            lights = []
            for (lx, col) in ((-25.0, (1.0, 0.1, 0.1, 1.0)), (25.0, (0.1, 1.0, 0.2, 1.0))):
                lb = make_box(1.2, 1.2, 1.2, col)
                lb.reparentTo(pn)
                lb.setPos(lx, -3.0, 1.0)
                lights.append(lb)
            st = make_box(1.4, 1.4, 1.4, (1.0, 1.0, 1.0, 1.0))
            st.reparentTo(pn)
            st.setPos(0.0, -40.0, 4.0)
            lights.append(st)
            tr = card(pn, trail_t, 260.0, 2.8, False, False)
            tr.setP(-90.0)
            tr.setPos(0.0, -760.0, 0.0)
            tr.setH(90.0)
            tr2 = card(pn, trail_t, 260.0, 2.8, False, False)
            tr2.setH(90.0)
            tr2.setPos(0.0, -760.0, 0.0)
            self._planes.append({"n": pn, "lights": lights, "x": rng.uniform(-2500.0, 2500.0), "y": rng.uniform(-900.0, 900.0),
                                 "z": rng.uniform(650.0, 900.0), "dir": rng.choice((-1.0, 1.0)), "v": rng.uniform(70.0, 95.0)})

    def _update_sky_life(self, dt):
        root = getattr(self, "_sky_root", None)
        if root is None:
            return
        cam = self.camera.getPos(self.render)
        root.setPos(cam)
        d = self.render.getRelativeVector(self.sun_np, Vec3(0, 1, 0))
        elev = -d.getZ()
        dayf = max(0.0, min(1.0, elev * 1.8 + 0.1))
        sp = Vec3(-d.getX(), -d.getY(), -d.getZ()) * 2000.0
        sun_a = max(0.0, min(1.0, (elev + 0.06) * 9.0)) * (1.0 - 0.7 * getattr(self, "rain_level", 0.0))
        self._sun_disc.setPos(sp)
        self._sun_halo.setPos(sp)
        self._sun_disc.setColorScale(1.0, 1.0, 1.0, sun_a)
        self._sun_halo.setColorScale(1.0, 0.9, 0.7, 0.55 * sun_a)
        self._moon.setPos(-sp)
        self._moon.setColorScale(1.0, 1.0, 1.0, max(0.0, min(1.0, (0.12 - elev) * 5.0)) * 0.95 * (1.0 - 0.8 * getattr(self, "rain_level", 0.0)))
        fc = self.fog.getColor()
        br = 0.14 + 0.86 * dayf
        rainy = 0.55 * getattr(self, "rain_level", 0.0)
        night_alpha = 0.12 + 0.70 * dayf
        for cl in self._clouds:
            n, spd = cl[0], cl[1]
            p = n.getPos()
            n.setPos(p.getX() - spd * dt, p.getY() + spd * 0.4 * dt, p.getZ())
            if p.getX() < -2300.0:
                n.setPos(2300.0, p.getY(), p.getZ())
            lum = br * (1.0 - 0.45 * rainy)
            n.setColorScale(min(1.0, lum * 0.55 + fc.getX() * 0.45), min(1.0, lum * 0.55 + fc.getY() * 0.45), min(1.0, lum * 0.58 + fc.getZ() * 0.45), night_alpha * (0.55 + 0.35 * rainy))
        t = getattr(self, "time", 0.0)
        for fl in self._birds:
            a = fl["ph"] + t * fl["w"]
            bx, by = self.x + fl["cx"] + math.cos(a) * fl["r"], self.y + fl["cy"] + math.sin(a) * fl["r"]
            show = dayf > 0.15 and getattr(self, "rain_level", 0.0) < 0.6
            for (bn, ox, oy, oz, fp) in fl["b"]:
                if not show:
                    bn.hide()
                    continue
                bn.show()
                bn.setPos(bx + ox, by + oy, fl["h"] + oz + math.sin(t * 2.0 + fp) * 2.0)
                bn.setScale(1.0, 1.0, 0.35 + 0.65 * abs(math.sin(t * 7.0 + fp)))
        blink = 1.0 if (t % 1.2) < 0.18 else 0.15
        for pl in self._planes:
            pl["x"] += pl["dir"] * pl["v"] * dt
            if abs(pl["x"] - self.x) > 3000.0:
                pl["x"] = self.x - pl["dir"] * 2800.0
                pl["y"] = self.y + random.uniform(-900.0, 900.0)
            pl["n"].setPos(pl["x"], pl["y"], pl["z"])
            pl["n"].setH(-90.0 if pl["dir"] > 0 else 90.0)
            body = 0.35 + 0.65 * dayf
            pl["n"].setColorScale(body, body, body, 1.0)
            pl["lights"][2].setColorScale(blink, blink, blink, 1.0)

    def _update_weather(self, dt):
        self._update_sky_life(dt)
        self._weather_timer = getattr(self, "_weather_timer", 90.0) - dt
        if self._weather_timer <= 0.0:
            self._weather_idx = (getattr(self, "_weather_idx", 0) + 1) % len(self._weather_states)
            self._weather_timer = random.uniform(75.0, 120.0)
        _ws = self._weather_states[getattr(self, "_weather_idx", 0)]
        target_rain, target_fog = _ws[1], _ws[2]
        self.rain_level += (target_rain - self.rain_level) * min(1.0, 0.15 * dt)
        self._fog_lvl = getattr(self, "_fog_lvl", 0.0) + (target_fog - getattr(self, "_fog_lvl", 0.0)) * min(1.0, 0.15 * dt)
        gz_pl = self.ground_z(self.y, self.x) if self.y <= 30.0 else SEA_Z
        if self.camera is not None:
            cp = self.camera.getPos(self.render)
            cx, cy, cz = cp.getX(), cp.getY(), cp.getZ()
            cam_h = self.camera.getH(self.render)
        else:
            cx, cy, cz, cam_h = self.x, self.y, gz_pl + 1.5, 0.0

        # تلوّن الضباب باتجاه الشمس (أجواء Squad الذهبية) + ضباب رمادي ناعم (أجواء Silent Hill 2)
        h = self.hour % 24.0
        fl = getattr(self, "_fog_lvl", 0.0)
        lvl = getattr(self, "rain_level", 0.0)
        dayf = max(0.0, math.sin(math.pi * (h - 5.2) / 14.5)) if 5.2 <= h <= 19.7 else 0.0
        sun_d = self.render.getRelativeVector(self.sun_np, Vec3(0, 1, 0))
        sdx, sdy = -sun_d.getX(), -sun_d.getY()
        sln = math.hypot(sdx, sdy) or 1.0
        sdx, sdy = sdx / sln, sdy / sln
        cam_fx, cam_fy = -math.sin(math.radians(cam_h)), math.cos(math.radians(cam_h))
        sun_align = max(0.0, cam_fx * sdx + cam_fy * sdy)

        fc_base = self.sky_tex.get("c_hor") if isinstance(self.sky_tex, dict) else None
        base_c = self.fog.getColor()
        warm_mix = 0.24 * sun_align * dayf * (1.0 - 0.85 * fl) * (1.0 - 0.7 * lvl)
        fog_c = (
            min(1.0, base_c.getX() * (1.0 - warm_mix) + 0.98 * warm_mix),
            min(1.0, base_c.getY() * (1.0 - warm_mix) + 0.72 * warm_mix),
            min(1.0, base_c.getZ() * (1.0 - warm_mix) + 0.44 * warm_mix),
        )
        hz = getattr(self, "_horizon_np", None)
        if hz is not None:
            hz.setPos(cx, cy, cz)
            hor_key = (int(cam_h), int(h * 20), int(fl * 20), int(lvl * 20))
            if getattr(self, "_hor_vd", None) is not None and hor_key != getattr(self, "_hor_key", None):
                self._hor_key = hor_key
                cw = GeomVertexWriter(self._hor_vd, "color")
                for dx, dy, a in self._hor_dirs:
                    sa = max(0.0, dx * sdx + dy * sdy) * dayf * (1.0 - 0.85 * fl) * (1.0 - 0.7 * lvl) * 0.35
                    cw.setData4(
                        min(1.0, base_c.getX() * (1.0 - sa) + 1.0 * sa),
                        min(1.0, base_c.getY() * (1.0 - sa) + 0.74 * sa),
                        min(1.0, base_c.getZ() * (1.0 - sa) + 0.44 * sa),
                        a,
                    )

        # سحب الضباب الأرضي الملتف حول اللاعب
        dawn_dusk = 0.28 if (5.3 <= h <= 7.0 or 17.0 <= h <= 19.2) else 0.0
        mist_amt = fl
        for m in getattr(self, "_mist_cards", ()):
            nd = m["np"]
            if mist_amt <= 0.05:
                nd.hide()
                continue
            m["ox"] += m["vx"] * dt
            m["oy"] += m["vy"] * dt
            if abs(m["ox"]) > 52.0:
                m["ox"] = -math.copysign(48.0, m["ox"])
            if abs(m["oy"]) > 52.0:
                m["oy"] = -math.copysign(48.0, m["oy"])
            wx, wy = self.x + m["ox"], self.y + m["oy"]
            dist_c = math.hypot(wx - cx, wy - cy)
            fade_d = min(1.0, max(0.0, (dist_c - 6.0) / 10.0)) * min(1.0, max(0.0, (54.0 - dist_c) / 16.0))
            gz_m = self.ground_z(wy, wx) if wy <= 30.0 else SEA_Z
            nd.show()
            nd.setPos(wx, wy, max(SEA_Z, gz_m) - 0.15)
            nd.setColorScale(
                min(1.0, fog_c[0] * 1.10), min(1.0, fog_c[1] * 1.10), min(1.0, fog_c[2] * 1.10),
                0.26 * mist_amt * fade_d * (0.85 + 0.15 * math.sin(self.time * 0.6 + m["ph"])),
            )

        if hasattr(Fog, "MExponentialSquared"):
            d_base = (0.0018 + 0.0135 * (fl ** 1.3)) * (1.0 + 0.30 * lvl)
            self.fog.setExpDensity(d_base)
            if getattr(self, "lm_fog", None) is not None:
                self.lm_fog.setExpDensity(d_base * (0.68 + 0.24 * fl))
        else:
            f_near = FOG_NEAR * (1.0 - 0.80 * fl)
            f_far = FOG_FAR * (1.0 - 0.74 * fl)
            self.fog.setLinearRange(max(18.0, f_near * (1.0 - 0.20 * lvl)), max(95.0, f_far * (1.0 - 0.15 * lvl)))
            if getattr(self, "lm_fog", None) is not None:
                self.lm_fog.setLinearRange(LM_FOG_NEAR * (1.0 - 0.65 * fl), LM_FOG_FAR * (1.0 - 0.65 * fl))

        tgt = max(0.0, (lvl - 0.22) / 0.78)
        self._wet += (tgt - self._wet) * min(1.0, dt * (0.12 if tgt > self._wet else 0.05))
        self._update_wet_road()

        # رذاذ قطرات المطر على الأسفلت الرطب
        if lvl > 0.35 and random.random() < lvl * 0.45:
            rx = self.x + random.uniform(-18.0, 18.0)
            ry = self.y + random.uniform(-18.0, 18.0)
            if -20.0 <= ry <= 4.5:
                self._emit_ripple(rx, ry, self.ground_z(ry, rx))

        for k_, (nd, sc, gain, speed) in enumerate(getattr(self, "_rain_cards", ())):
            if lvl <= 0.25:
                nd.hide()
                continue
            nd.show()
            g = gain * (0.35 + 0.9 * lvl)
            nd.setColorScale(g, g, g, 1.0)
            tt = self.time * speed * (0.8 + 0.5 * lvl)
            nd.setTexOffset(TextureStage.getDefault(), -0.15 * tt - 0.02 * k_, tt)
        if LIGHTNING and lvl >= 0.6:
            self._next_bolt -= dt
            if self._next_bolt <= 0.0:
                self._flash, self._thunder_t, self._next_bolt = 1.0, random.uniform(0.6, 3.5), random.uniform(10.0, 28.0)
        if self._flash > 0.0:
            self._flash = max(0.0, self._flash - dt * 3.0)
            g = 1.0 + 1.0 * self._flash * (0.65 + 0.35 * random.random())
            self.render.setColorScale(g, g, g * 1.06, 1.0)
            self._flash_on = True
        elif self._flash_on:
            self.render.setColorScale(1.0, 1.0, 1.0, 1.0)
            self._flash_on = False
        if self._thunder_t > 0.0:
            self._thunder_t -= dt
            if self._thunder_t <= 0.0:
                th = self._wx_sfx.get("thunder")
                if th is not None:
                    th.setVolume(random.uniform(0.55, 1.0))
                    th.play()
        rs, ws = self._wx_sfx.get("rain"), self._wx_sfx.get("wind")
        if rs is not None:
            rs.setVolume(min(1.0, 0.15 + 0.85 * lvl) if lvl > 0.02 else 0.0)
        if ws is not None:
            ws.setVolume(min(1.0, 0.12 + 0.55 * lvl * (0.7 + 0.3 * math.sin(self.time * 0.37))))

    def _update_ripples(self, dt):
        for rp in getattr(self, "_ripples", []):
            if rp["t"] > 0.0:
                rp["t"] -= dt
                u = 1.0 - max(0.0, rp["t"] / rp["max"])
                rp["np"].setScale(0.4 + u * 2.2)
                rp["np"].setColorScale(1, 1, 1, max(0.0, 0.50 * (1.0 - u)))
                if rp["t"] <= 0.0:
                    rp["np"].hide()

    def _car_forward(self, v):
        h, (fx, fy) = math.radians(v["h"]), v["fwd"] or (0.0, -1.0)
        return (fx * math.cos(h) - fy * math.sin(h), fx * math.sin(h) + fy * math.cos(h))

    def _init_npcs(self):
        self.npcs = []
        self._grab_target = None
        self._grab_t = 0.0
        self._atk_hit_done = False
        roster = [
            ("leo_gang",      "leo_gang",      485.0, -21.5, 1.79, 1.04, "male",   0.95),
            ("leo_gang",      "leo_gang",      472.0, -22.2, 1.75, 0.96, "male",   0.95),
            ("favela_gang",   "favela_gang",  -140.0, -29.0, 1.76, 0.92, "male",   0.75),
            ("favela_gang",   "favela_gang",  -256.0, -42.0, 1.82, 1.05, "male",   0.85),
            ("corniche_gang", "corniche_gang", 220.0,   2.2, 1.80, 1.00, "male",   0.70),
            ("corniche_gang", "corniche_gang",  80.0,   1.8, 1.77, 0.95, "male",   0.65),
            ("port_gang",     "port_gang",     610.0,  12.0, 1.88, 1.32, "male",   0.92),
            ("port_gang",     "port_gang",     680.0, -22.0, 1.91, 1.38, "male",   0.95),
            ("ny_mafia",      "ny_mafia",    -1420.0, -24.5, 1.84, 1.08, "male",   1.00),
            ("ny_mafia",      "ny_mafia",    -1560.0,  12.0, 1.86, 1.12, "male",   1.00),
            ("civ",           "civ_f",         340.0,   1.6, 1.65, 0.86, "female", 0.15),
            ("civ",           "civ_f",       -1360.0,   4.0, 1.67, 0.88, "female", 0.20),
            ("civ",           "corniche_gang", 420.0,   2.0, 1.78, 0.98, "male",   0.25),
            ("civ",           "civ_f",         455.0, -22.5, 1.68, 0.90, "female", 0.20),
            ("civ",           "port_gang",     140.0, -22.5, 1.81, 1.04, "male",   0.35),
            ("civ",           "civ_f",       -1490.0, -24.5, 1.66, 0.88, "female", 0.20),
        ]
        for idx, (team, tset, nx, ny, h_, w_, g_, brav) in enumerate(roster):
            root, rig = self.build_human_character("npc_%d" % idx, height=h_, weight=w_, gender=g_, tex_set=tset)
            gz = max(0.0, self.ground_z(ny, nx))
            root.reparentTo(self.render)
            root.setPos(nx, ny, gz)
            self.npcs.append({
                "id": idx, "team": team, "tset": tset, "root": root, "rig": rig,
                "x": nx, "y": ny, "z": gz, "h": random.uniform(0, 360), "home": (nx, ny),
                "weight": w_, "hp": 100.0 if team != "civ" else 65.0, "max_hp": 100.0 if team != "civ" else 65.0,
                "bravery": brav, "state": "wander", "vx": 0.0, "vy": 0.0,
                "down_t": 0.0, "punch_t": 0.0, "flinch_t": 0.0, "atk_cd": 0.0, "head_hits": 0,
                "broken_nose": False, "gait": random.uniform(0, 6.2), "w_t": random.uniform(1, 4),
                "vz": 0.0, "block_t": 0.0, "flinch_kind": "head", "freeze_t": 0.0, "balance": 100.0,
                "fall_mode": "back", "fall_p": 0.0, "fall_vp": 0.0,
                "fall_r": 0.0, "fall_vr": 0.0, "fall_yaw": 0.0, "fall_vyaw": 0.0,
                "fall_ground_hit": False, "stagger_t": 0.0,
                "atk_kind": "jab", "atk_hit_done": False,
                "strafe_dir": random.choice((-1.0, 1.0)), "strafe_t": random.uniform(0.8, 2.0), "dead": False,
            })

    def _trigger_npc_fall(self, n, vx, vy, vz=0.0, mode="auto", down_t=2.4):
        n["down_t"] = max(n.get("down_t", 0.0), down_t)
        n["fall_ground_hit"] = False
        n["block_t"] = 0.0
        if vz > 0.0:
            n["vz"] = max(n.get("vz", 0.0), vz)
        hr = math.radians(n["h"])
        nfx, nfy = -math.sin(hr), math.cos(hr)
        nrx, nry = math.cos(hr), math.sin(hr)
        fwd_imp = vx * nfx + vy * nfy
        side_imp = vx * nrx + vy * nry

        if mode == "sweep":
            n["fall_mode"] = "sweep"
            n["fall_vp"] = -340.0 if fwd_imp <= 0.5 else 310.0
            n["fall_vr"] = side_imp * 55.0 + random.uniform(-45.0, 45.0)
            n["fall_vyaw"] = side_imp * 32.0
        elif mode == "side" or abs(side_imp) > abs(fwd_imp) * 1.15:
            n["fall_mode"] = "side"
            n["fall_vp"] = fwd_imp * 45.0
            sgn = 1.0 if side_imp >= 0.0 else -1.0
            n["fall_vr"] = sgn * max(240.0, abs(side_imp) * 80.0)
            n["fall_vyaw"] = sgn * 145.0
        elif fwd_imp > 0.8:
            n["fall_mode"] = "front"
            n["fall_vp"] = max(230.0, fwd_imp * 85.0)
            n["fall_vr"] = side_imp * 45.0
            n["fall_vyaw"] = side_imp * 25.0
        else:
            n["fall_mode"] = "back"
            n["fall_vp"] = -max(250.0, abs(fwd_imp) * 90.0)
            n["fall_vr"] = side_imp * 50.0
            n["fall_vyaw"] = -side_imp * 30.0
        if abs(n["fall_p"]) < 4.0 and abs(n["fall_r"]) < 4.0:
            n["fall_p"] = 4.0 if n["fall_vp"] > 0 else -4.0
            n["fall_r"] = 2.0 if n["fall_vr"] >= 0 else -2.0

    def _npc_collide_world(self, n):
        r = 0.34
        cand = self._solid_bins.get(int(math.floor(n["x"] / 25.0)), ()) if self._solid_bins else self.solids
        fz = n["z"]
        wall_hit = False
        for (x0, x1, y0, y1, z0, z1, cx, cy) in cand:
            if fz > z1 - 0.25 or fz + 1.65 < z0:
                continue
            if abs(n["x"] - cx) > (x1 - x0) * 0.5 + r + 0.05 or abs(n["y"] - cy) > (y1 - y0) * 0.5 + r + 0.05:
                continue
            nx_p, ny_p = min(max(n["x"], x0), x1), min(max(n["y"], y0), y1)
            dx, dy = n["x"] - nx_p, n["y"] - ny_p
            d2 = dx * dx + dy * dy
            if d2 <= r * r:
                wall_hit = True
                if d2 > 1e-9:
                    dl = math.sqrt(d2)
                    n["x"], n["y"] = nx_p + dx / dl * r, ny_p + dy / dl * r
                else:
                    exits = [(n["x"] - x0 + r, 0), (x1 - n["x"] + r, 1), (n["y"] - y0 + r, 2), (y1 - n["y"] + r, 3)]
                    exits.sort()
                    side = exits[0][1]
                    if side == 0:
                        n["x"] = x0 - r
                    elif side == 1:
                        n["x"] = x1 + r
                    elif side == 2:
                        n["y"] = y0 - r
                    else:
                        n["y"] = y1 + r
        if wall_hit and math.hypot(n["vx"], n["vy"]) > 4.2 and n["hp"] > 0.0:
            imp = math.hypot(n["vx"], n["vy"])
            n["hp"] = max(0.0, n["hp"] - imp * 3.0)
            n["vx"] *= -0.32; n["vy"] *= -0.32
            n["fall_vp"] = -n.get("fall_vp", 0.0) * 0.45
            self._trigger_npc_fall(n, n["vx"], n["vy"], vz=1.2, down_t=max(n.get("down_t", 0.0), 2.5))
            self._spawn_blood(n["x"], n["y"], n["z"] + 1.2)
            self._emit_vfx(n["x"], n["y"], n["z"] + 1.0, 0.0, 0.0, 0.5, 0.45, 1.4, (0.78, 0.75, 0.70, 0.40), life=0.45, smoke=True, glow=False)
            self._play_sfx_var("body_fall.wav", 0.85)
            self._play_sfx_var("ko_groan.wav" if n["hp"] <= 0.0 else ("pain_1.wav", "pain_2.wav"), 0.85)
        for v in getattr(self, "vehicles", []):
            if v.get("dyn") is None or v.get("sunk") or v["root"].isHidden():
                continue
            if abs(v["x"] - n["x"]) > 5.0 or abs(v["y"] - n["y"]) > 5.0:
                continue
            vfx, vfy = self._car_forward(v)
            for (cx, cy, cr) in self._car_circles(v["x"], v["y"], vfx, vfy, v["fname"]):
                dx, dy = n["x"] - cx, n["y"] - cy
                d2, rr = dx * dx + dy * dy, cr + r
                if d2 < rr * rr:
                    d = math.sqrt(d2) or 0.01
                    n["x"], n["y"] = cx + dx / d * rr, cy + dy / d * rr

    def _spawn_ejected_driver(self, ex, ey):
        # استدعاء مدني/مار غير حليف فقط (لا يسرق رجال عصابتك!)
        pool = [n for n in self.npcs if n["team"] == "civ" and n["state"] != "follow"]
        if not pool:
            pool = [n for n in self.npcs if n["team"] != "leo_gang" and n["state"] != "follow"]
        if not pool:
            return
        cand = max(pool, key=lambda n: math.hypot(n["x"] - self.x, n["y"] - self.y))
        cand["x"], cand["y"], cand["z"] = ex, ey, max(0.0, self.ground_z(ey, ex))
        cand["hp"] = cand["max_hp"]
        cand["down_t"] = 1.25
        cand["vx"], cand["vy"] = random.uniform(-2.0, 2.0), random.uniform(-2.0, 2.0)
        cand["state"] = "fight" if random.random() < 0.45 else "flee"
        cand["root"].show()

    def recruit_gang(self):
        if self.driving is not None:
            return
        allies = [n for n in self.npcs if n["team"] == "leo_gang" and n["down_t"] <= 0.0 and n["hp"] > 0.0]
        for n in allies:
            if math.hypot(n["x"] - self.x, n["y"] - self.y) < 4.5:
                n["state"] = "wander" if n["state"] == "follow" else "follow"
                self._flash_money("HOMIE FOLLOWING!" if n["state"] == "follow" else "HOMIE DISMISSED", (0.4, 0.85, 1.0, 1), 1.4)
                return

    def player_grab(self):
        if not self.char or self.driving is not None or self.is_swimming or self._dead_t > 0.0:
            return
        if self._grab_target is not None:
            tgt = self._grab_target
            self._grab_target, self._grab_t = None, 0.0
            _hr = math.radians(self.heading)
            tgt["vx"], tgt["vy"] = -math.sin(_hr) * 7.8, math.cos(_hr) * 7.8
            tgt["down_t"] = 2.6
            self._trigger_npc_fall(tgt, tgt["vx"], tgt["vy"], vz=1.8, down_t=2.8)
            self._flash_money("THROWN!", (1.0, 0.8, 0.3, 1), 0.9)
            return
        best = min((n for n in self.npcs if n["hp"] > 0.0 and n["down_t"] <= 0.0),
                   key=lambda n: math.hypot(n["x"] - self.x, n["y"] - self.y), default=None)
        if best is not None and math.hypot(best["x"] - self.x, best["y"] - self.y) < 1.85:
            self._grab_target, self._grab_t = best, 2.4
            best["state"] = "fight" if best["team"] != "civ" else best["state"]
            self._combat_t = 2.5

    def _spawn_blood(self, x, y, z):
        for _ in range(7):
            self._emit_vfx(x, y, z, random.uniform(-2.4, 2.4), random.uniform(-2.4, 2.4), random.uniform(0.6, 2.8),
                           0.055, 0.025, (0.42, 0.02, 0.02, 0.85), life=0.42, grav=-12.5, glow=False)

    FACE_12_GRID = (4, 3)
    HUD_ICON_CELLS = {"money": (0, 0), "star": (1, 0)}

    def _update_face_damage(self, rig, hp_frac, broken_nose=False):
        """تبديل ملامح الوجه بين النظيف والمجروح والمدمّى إذا توفرت ورقة face_12.png."""
        if rig is None or "cranium" not in rig:
            return
        p_f12 = find_file("face_12.png")
        if p_f12:
            tx = self.__dict__.setdefault("_f12_tex", self.loader.loadTexture(Filename.fromOsSpecific(p_f12)))
            cols, rows = self.FACE_12_GRID
            tot = cols * rows
            idx = 0 if hp_frac > 0.82 else min(tot - 1, int((1.0 - hp_frac) * tot) + (2 if broken_nose else 0))
            c, r = idx % cols, idx // cols
            hd = rig["cranium"]
            hd.setTexture(tx, 1)
            hd.setTexScale(TextureStage.getDefault(), 1.0 / cols, 1.0 / rows)
            hd.setTexOffset(TextureStage.getDefault(), c / float(cols), 1.0 - (r + 1) / float(rows))
        elif broken_nose or hp_frac < 0.55:
            hd = rig["cranium"]
            bruise = 0.85 if hp_frac < 0.55 else 1.0
            hd.setColorScale(1.0, bruise, bruise * 0.92, 1.0)

    def _check_player_melee(self):
        if self._punch_t <= 0.0 and self._kick_t <= 0.0:
            self._atk_hit_done = False
            self._prev_strike_pos = None
            return
        dur = max(self._atk_dur, 0.1)
        prog = 1.0 - max(self._punch_t, self._kick_t) / dur
        is_kick = (self._kick_t > 0.0)
        k_kind = getattr(self, "_kick_kind", "roundhouse")
        p_kind = getattr(self, "_punch_kind", "cross")

        # قراءة موضع القبضة أو القدم الفعلي في الفضاء ثلاثي الأبعاد
        rig = getattr(self, "char_rig", None)
        if rig is not None:
            if is_kick:
                limb_np = rig["legs"]["L"]["foot"] if (k_kind not in ("stomp", "low", "push") and not self._kick_alt) else rig["legs"]["R"]["foot"]
            else:
                limb_np = rig["arms"]["L"]["hand"] if p_kind == "jab" else rig["arms"]["R"]["hand"]
            cur_pos = limb_np.getPos(self.render)
            sx, sy, sz = cur_pos.getX(), cur_pos.getY(), cur_pos.getZ()
        else:
            _hr0 = math.radians(self.heading)
            sx, sy, sz = self.x - math.sin(_hr0) * 0.85, self.y + math.cos(_hr0) * 0.85, self._feet_z + 1.35

        prev = getattr(self, "_prev_strike_pos", None)
        self._prev_strike_pos = (sx, sy, sz)
        if prog < 0.18 or prog > 0.72:
            return
        ax, ay, az = prev if prev is not None else (sx, sy, sz)

        _hr = math.radians(self.heading)
        fx, fy = -math.sin(_hr), math.cos(_hr)
        rx, ry = fy, -fx
        hit_ids = getattr(self, "_atk_hit_ids", set())
        sweep = (p_kind == "hook") or (is_kick and k_kind == "roundhouse")
        abx, aby = sx - ax, sy - ay
        ab2 = abx * abx + aby * aby

        for n in self.npcs:
            if n["id"] in hit_ids or n["hp"] <= 0.0:
                continue
            can_hit_down = is_kick and k_kind in ("stomp", "low")
            if n["down_t"] > 0.0 and not can_hit_down:
                continue
            dx_b, dy_b = n["x"] - self.x, n["y"] - self.y
            d_body = math.hypot(dx_b, dy_b)
            if d_body > 2.45:
                continue

            # أقرب نقطة من مسار حركة القبضة/القدم إلى محور جسم الخصم
            t_proj = max(0.0, min(1.0, ((n["x"] - ax) * abx + (n["y"] - ay) * aby) / ab2)) if ab2 > 1e-6 else 1.0
            cx, cy, cz_hit = ax + abx * t_proj, ay + aby * t_proj, az + (sz - az) * t_proj
            d_limb = math.hypot(n["x"] - cx, n["y"] - cy)
            hit_rad = 0.34 * n["weight"] + (0.36 if is_kick else 0.30)
            if d_limb > hit_rad and (d_body > (1.55 if is_kick else 1.35) or (dx_b * fx + dy_b * fy) / max(0.01, d_body) < 0.35):
                continue

            hit_ids.add(n["id"])
            self._atk_hit_done = True

            # تحديد منطقة الإصابة الفعلية من ارتفاع الضربة
            z_rel = cz_hit - n["z"]
            zone = "head" if (z_rel >= 1.30 and not is_kick) or (is_kick and z_rel >= 1.25) else ("legs" if z_rel < 0.72 else "torso")
            if p_kind == "uppercut":
                zone = "head"
            elif is_kick and k_kind == "low":
                zone = "legs"
            elif is_kick and k_kind == "push":
                zone = "torso"

            heavy_strike = (p_kind in ("hook", "uppercut")) or (is_kick and k_kind in ("roundhouse", "push", "stomp")) or getattr(self, "_atk_dmg_mul", 1.0) > 1.1
            blocked = (n.get("block_t", 0.0) > 0.0) and (n is not self._grab_target) and (n["down_t"] <= 0.0) and (zone != "legs")
            if blocked and not heavy_strike:
                n["hp"] = max(0.0, n["hp"] - 4.0)
                n["vx"] += fx * 2.2 / max(0.8, n["weight"])
                n["vy"] += fy * 2.2 / max(0.8, n["weight"])
                n["flinch_t"], n["flinch_kind"] = 0.20, "block"
                n["freeze_t"] = self._melee_freeze_t = 0.035
                self._play_sfx_var("hit_block.wav", 0.75)
                if not sweep:
                    break
                continue
            if blocked and heavy_strike:
                n["block_t"] = 0.0
                self._flash_money("GUARD BREAK!", (1.0, 0.80, 0.25, 1), 0.7)

            base_dmg = (
                {"stomp": 26.0, "low": 15.0, "roundhouse": 24.0, "push": 28.0}.get(k_kind, 22.0)
                if is_kick else
                {"jab": 12.0, "cross": 17.0, "hook": 22.0, "uppercut": 28.0}.get(p_kind, 15.0)
            )
            zone_mul = 1.32 if zone == "head" else (0.85 if zone == "legs" else 1.0)
            dmg = base_dmg * zone_mul * getattr(self, "_atk_dmg_mul", 1.0) * (1.20 if blocked else 1.0)
            n["hp"] = max(0.0, n["hp"] - dmg)
            self._update_face_damage(n["rig"], n["hp"] / max(1.0, n["max_hp"]), n["broken_nose"])
            n["flinch_t"] = 0.42 if heavy_strike else 0.28
            n["flinch_kind"] = "gut" if zone == "torso" else ("side" if sweep else "head")

            # تجميد موضعي للمتقاتلَين فقط عند لحظة الارتطام (دون تجميد السيارات/العالم)
            freeze = 0.062 if heavy_strike else 0.036
            n["freeze_t"] = freeze
            self._melee_freeze_t = freeze
            self.cam_ctl.impact(0.42 if (p_kind == "uppercut" or k_kind == "push") else (0.26 if heavy_strike else 0.14))
            hit_z = n["z"] + (0.25 if n["down_t"] > 0.0 else max(0.35, min(1.62, z_rel)))
            self._spawn_blood(cx, cy, hit_z)

            if is_kick:
                self._play_sfx_var(("hit_kick.wav", "punch_hit.mp3"), 0.88)
            elif heavy_strike:
                self._play_sfx_var(("hit_flesh_heavy.wav", "punch_hit.mp3"), 0.90)
            else:
                self._play_sfx_var(("hit_flesh_light.wav", "punch_hit.mp3"), 0.74)

            if zone == "head" and not is_kick:
                n["head_hits"] += 1
                if n["head_hits"] >= 2 and not n["broken_nose"]:
                    n["broken_nose"] = True
                    ns = n["rig"].get("nose")
                    if ns is not None:
                        ns.setColorScale(0.75, 0.14, 0.14, 1.0)
                        ns.setR(18.0)
                        ns.show()

            # حفظ كمية الحركة وتفاعل التوازن
            mass_ratio = 1.0 / max(0.78, n["weight"])
            self.kb_x *= 0.25; self.kb_y *= 0.25
            if is_kick:
                push = {"low": 2.4, "roundhouse": 5.4, "push": 9.2, "stomp": 1.0}.get(k_kind, 5.0) * mass_ratio
                n["vx"] = fx * push + (rx * 2.0 * mass_ratio if k_kind == "roundhouse" else 0.0)
                n["vy"] = fy * push + (ry * 2.0 * mass_ratio if k_kind == "roundhouse" else 0.0)
                if k_kind == "push":
                    n["vz"] = max(n.get("vz", 0.0), 2.8 * mass_ratio)
                if zone == "legs":
                    n["balance"] = max(0.0, n.get("balance", 100.0) - 55.0)
            else:
                push = {"jab": 1.8, "cross": 3.2, "hook": 4.4, "uppercut": 5.6}.get(p_kind, 3.0) * mass_ratio
                n["vx"] = fx * push + (rx * 1.6 * mass_ratio if p_kind == "hook" else 0.0)
                n["vy"] = fy * push + (ry * 1.6 * mass_ratio if p_kind == "hook" else 0.0)
                if p_kind == "uppercut":
                    n["vz"] = max(n.get("vz", 0.0), 4.4 * mass_ratio)

            if n["hp"] <= 0.0:
                self._grab_target = None
                self._play_sfx_var("ko_groan.wav", 0.92)
                self.add_money(random.randint(8, 24), "KNOCKOUT!")
                self.add_rep(3)
                fmode = "side" if sweep else ("sweep" if zone == "legs" else "auto")
                self._trigger_npc_fall(n, n["vx"], n["vy"], vz=2.6 * mass_ratio, mode=fmode, down_t=16.0)
            else:
                self._play_sfx_var(("pain_1.wav", "pain_2.wav", "pain_3.wav"), 0.82 if heavy_strike else 0.60)
                if n.get("balance", 100.0) <= 0.0 or k_kind in ("push", "stomp") or p_kind == "uppercut" or (p_kind == "hook" and n["hp"] < n["max_hp"] * 0.40) or n is self._grab_target:
                    fmode = "sweep" if zone == "legs" else ("side" if sweep else "auto")
                    n["balance"] = 100.0
                    self._grab_target = None
                    self._trigger_npc_fall(n, n["vx"], n["vy"], mode=fmode, down_t=2.5)
                else:
                    if n.get("balance", 100.0) < 55.0:
                        n["stagger_t"] = 0.55
                        n["flinch_kind"] = "leg" if zone == "legs" else n["flinch_kind"]
                    if n["team"] != "leo_gang" and n["bravery"] > 0.50 and random.random() < 0.42:
                        n["block_t"] = random.uniform(0.40, 0.75)

            if n["team"] != "leo_gang":
                n["state"] = "fight" if random.random() < n["bravery"] else "flee"
                for ally in self.npcs:
                    if ally is not n and ally["team"] == n["team"] and ally["team"] != "civ" and math.hypot(ally["x"] - n["x"], ally["y"] - n["y"]) < 25.0:
                        ally["state"] = "fight"
            if not sweep:
                break

    def _animate_npc(self, n, dt, spd):
        rig = n["rig"]
        body, torso, head = rig["body"], rig["torso"], rig["head"]
        armL, armR = rig["arms"]["L"], rig["arms"]["R"]
        legL, legR = rig["legs"]["L"], rig["legs"]["R"]
        if n["down_t"] > 0.0:
            fp = n.get("fall_p", 0.0)
            fr = n.get("fall_r", 0.0)
            fy = n.get("fall_yaw", 0.0)
            getting_up = (n["hp"] > 0.0 and n["down_t"] < 0.80)
            if getting_up:
                u_get = 1.0 - (n["down_t"] / 0.80)
                if u_get < 0.55:
                    w = u_get / 0.55
                    p_cur = fp * (1.0 - w) + 28.0 * w
                    r_cur = fr * (1.0 - w)
                    y_cur = fy * (1.0 - w)
                    bz_d = 0.16 + 0.42 * w
                    leg_p, shin_p = -65.0 * w, 88.0 * w
                    arm_p, f_p = -62.0 * w, -24.0 * w
                else:
                    w = (u_get - 0.55) / 0.45
                    p_cur, r_cur, y_cur = 28.0 * (1.0 - w), 0.0, 0.0
                    bz_d = 0.58 + 0.335 * w
                    leg_p, shin_p = -65.0 * (1.0 - w), 88.0 * (1.0 - w)
                    arm_p, f_p = -62.0 * (1.0 - w), -24.0 * (1.0 - w)
                body.setPos(0, 0, bz_d); body.setHpr(y_cur, p_cur, r_cur)
                torso.setHpr(0, 12.0 * (1.0 - abs(p_cur) / 90.0), 0); head.setHpr(0, -10.0 * (1.0 - u_get), 0)
                armL["arm"].setHpr(0, arm_p, -14); armR["arm"].setHpr(0, arm_p, 14)
                armL["forearm"].setP(f_p); armR["forearm"].setP(f_p)
                legL["leg"].setP(leg_p); legR["leg"].setP(leg_p * 0.7)
                legL["shin"].setP(shin_p); legR["shin"].setP(shin_p * 0.7)
                return

            up_z = max(0.0, math.cos(math.radians(fp)) * math.cos(math.radians(fr)))
            bz_d = 0.135 + 0.780 * up_z
            air_frac = max(0.0, 1.0 - math.hypot(fp, fr) / 86.0)
            body.setPos(0, 0, bz_d)
            body.setHpr(fy, fp, fr)
            if fp < -25.0:
                # مستلقٍ على الظهر: الرأس مرتاح، الذراعان منفرجتان على الأرض، الركبتان بثني طبيعي
                torso.setHpr(0, -6.0 * (1.0 - air_frac), 0)
                head.setHpr(6.0, 12.0 - 28.0 * air_frac, 0)
                armL["arm"].setHpr(-12, 4.0 - 78.0 * air_frac, -44.0 - 18.0 * air_frac)
                armR["arm"].setHpr( 12, 4.0 - 78.0 * air_frac,  44.0 + 18.0 * air_frac)
                armL["forearm"].setP(-28.0); armR["forearm"].setP(-22.0)
                legL["leg"].setP(-16.0 - 24.0 * air_frac); legR["leg"].setP(-10.0 - 18.0 * air_frac)
                legL["shin"].setP(22.0 + 32.0 * air_frac); legR["shin"].setP(14.0 + 22.0 * air_frac)
            elif fp > 25.0:
                # ساقط على الوجه
                torso.setHpr(0, 18.0 * air_frac, 0)
                head.setHpr(28.0 * (1.0 - air_frac), -12.0, 0)
                armL["arm"].setHpr(0, -18.0 - 35.0 * air_frac, -32.0)
                armR["arm"].setHpr(0, -12.0 - 35.0 * air_frac,  38.0)
                armL["forearm"].setP(-48.0); armR["forearm"].setP(-36.0)
                legL["leg"].setP(0.0); legR["leg"].setP(-6.0)
                legL["shin"].setP(8.0); legR["shin"].setP(16.0)
            else:
                # ساقط على الجانب (وضعية KO جانبية)
                sgn_s = 1.0 if fr >= 0 else -1.0
                torso.setHpr(14.0 * sgn_s, 10.0, 0)
                head.setHpr(-16.0 * sgn_s, 6.0, 0)
                armL["arm"].setHpr(0, -34.0, -24.0); armR["arm"].setHpr(0, -22.0, 24.0)
                armL["forearm"].setP(-68.0); armR["forearm"].setP(-52.0)
                legL["leg"].setP(-42.0 if sgn_s > 0 else -12.0); legR["leg"].setP(-12.0 if sgn_s > 0 else -42.0)
                legL["shin"].setP(68.0 if sgn_s > 0 else 20.0); legR["shin"].setP(20.0 if sgn_s > 0 else 68.0)
            return
        if n is self._grab_target:
            body.setPos(0, 0, 0.86); body.setHpr(0, 26.0, 0)
            torso.setHpr(0, 15.0, 0); head.setHpr(0, -20.0, 0)
            armL["arm"].setHpr(0, -55, -20); armR["arm"].setHpr(0, -55, 20)
            return
        if n.get("flinch_t", 0.0) > 0.0:
            u = math.sin(math.pi * min(1.0, n["flinch_t"] / 0.36))
            fk = n.get("flinch_kind", "head")
            if fk == "gut":
                body.setPos(0, 0, 0.85); body.setHpr(0, 14.0 * u, 0)
                torso.setHpr(0, 34.0 * u, 0); head.setHpr(0, 18.0 * u, 0)
                armL["arm"].setHpr(0, -48 * u, 16 * u); armR["arm"].setHpr(0, -48 * u, -16 * u)
                armL["forearm"].setP(-85 * u); armR["forearm"].setP(-85 * u)
            elif fk == "side":
                body.setPos(0, 0, 0.88); body.setHpr(-24.0 * u, -6.0 * u, 10.0 * u)
                torso.setHpr(-18.0 * u, -12.0 * u, 0); head.setHpr(-22.0 * u, -10.0 * u, 0)
                armL["arm"].setHpr(0, -35 * u, -26 * u); armR["arm"].setHpr(0, -35 * u, 26 * u)
            elif fk == "leg":
                body.setPos(0, 0, 0.80); body.setHpr(12.0 * u, 10.0 * u, -12.0 * u)
                torso.setHpr(0, 18.0 * u, 0); head.setHpr(0, -12.0 * u, 0)
                legR["leg"].setP(-32.0 * u); legR["shin"].setP(64.0 * u)
                armL["arm"].setHpr(0, -32 * u, -34 * u); armR["arm"].setHpr(0, -32 * u, 34 * u)
            else:
                body.setPos(0, 0, 0.89); body.setHpr(0, -10.0 * u, 0)
                torso.setHpr(-14.0 * u, -24.0 * u, 0); head.setHpr(0, -24.0 * u, 0)
                armL["arm"].setHpr(0, -40 * u, -24 * u); armR["arm"].setHpr(0, -40 * u, 24 * u)
                armL["forearm"].setP(-65 * u); armR["forearm"].setP(-65 * u)
            return
        if n["punch_t"] > 0.0:
            ak = n.get("atk_kind", "jab")
            dur_n = 0.42 if ak == "jab" else 0.50
            sn = math.sin(math.pi * min(1.0, n["punch_t"] / dur_n))
            if ak == "kick":
                body.setPos(0, 0, 0.89); body.setHpr(20 * sn, -12 * sn, 0)
                torso.setHpr(-12 * sn, -12 * sn, 0); head.setHpr(-8 * sn, 10 * sn, 0)
                legR["leg"].setP(-86 * sn); legR["shin"].setP(18 * sn); legL["leg"].setP(0)
                armL["arm"].setHpr(0, -56, -12); armR["arm"].setHpr(0, -24, 18)
            else:
                body.setPos(0, 0, 0.89); body.setHpr(22 * sn, 6 * sn, 0); torso.setHpr(34 * sn, 14 * sn, 0); head.setHpr(-26 * sn, -6 * sn, 0)
                armR["arm"].setHpr(18 * sn if ak == "hook" else 8 * sn, -92 * sn, 12 if ak == "hook" else 4); armR["forearm"].setP(-72 if ak == "hook" else -16)
                armL["arm"].setHpr(-14, -58, -8); armL["forearm"].setP(-105)
                legL["leg"].setP(-16 * sn); legR["leg"].setP(16 * sn)
            return
        if n.get("block_t", 0.0) > 0.0:
            body.setPos(0, 0, 0.87); body.setHpr(-14, 4, 0); torso.setHpr(-8, 12, 0); head.setHpr(20, -10, 0)
            armL["arm"].setHpr(-22, -78, -6); armR["arm"].setHpr(22, -78, 6)
            armL["forearm"].setP(-118); armR["forearm"].setP(-122)
            legL["leg"].setP(-18); legR["leg"].setP(16); legL["shin"].setP(24); legR["shin"].setP(20)
            return
        if n.get("stagger_t", 0.0) > 0.0:
            w_st = math.sin(n["stagger_t"] * 18.0)
            body.setPos(0, 0, 0.87); body.setHpr(14 * w_st, 6.0, 10 * w_st)
            torso.setHpr(-12 * w_st, 10.0, 0)
            armL["arm"].setHpr(0, -24 + 18 * w_st, -28); armR["arm"].setHpr(0, -24 - 18 * w_st, 28)
            legL["leg"].setP(-14 + 12 * w_st); legR["leg"].setP(14 - 12 * w_st)
            return
        if spd > 0.4:
            n["gait"] = (n["gait"] + dt * spd * 2.2) % (2.0 * math.pi)
            sn, cs = math.sin(n["gait"]), math.cos(n["gait"])
            body.setPos(0, 0, 0.90 + 0.03 * abs(sn)); body.setHpr(0, 10.0 if spd > 4.0 else 3.0, 0)
            torso.setHpr(8 * sn, 0, 0); head.setHpr(-6 * sn, 0, 0)
            legL["leg"].setP(-34 * sn); legR["leg"].setP(34 * sn)
            legL["shin"].setP(10 + 40 * max(0, cs)); legR["shin"].setP(10 + 40 * max(0, -cs))
            if n["state"] == "flee" and spd > 4.5:
                armL["arm"].setHpr(0, -110 + 18 * sn, -18); armR["arm"].setHpr(0, -110 - 18 * sn, 18)
                armL["forearm"].setP(-50); armR["forearm"].setP(-50)
            else:
                armL["arm"].setHpr(0, 30 * sn, -4); armR["arm"].setHpr(0, -30 * sn, 4)
                armL["forearm"].setP(-45 if spd > 4.0 else -15); armR["forearm"].setP(-45 if spd > 4.0 else -15)
        else:
            body.setPos(0, 0, 0.915); body.setHpr(0, 0, 0); torso.setHpr(0, 0, 0); head.setHpr(0, 0, 0)
            legL["leg"].setP(0); legR["leg"].setP(0); legL["shin"].setP(0); legR["shin"].setP(0)
            armL["arm"].setHpr(0, 0, -4); armR["arm"].setHpr(0, 0, 4)
            armL["forearm"].setP(-12); armR["forearm"].setP(-12)

    def _relocate_npc_near_player(self, n):
        """تدوير المارة تلقائياً ليبقى الشارع حياً حول اللاعب في أي منطقة بالمدينة."""
        if self.x <= BR_X1:
            sx = min(max(self.x + random.choice((-1.0, 1.0)) * random.uniform(35.0, 75.0), -1860.0), -1300.0)
            sy = random.choice((-24.5, 3.5, 149.5, -169.5))
        elif self.x > HX:
            sx = min(max(self.x + random.choice((-1.0, 1.0)) * random.uniform(30.0, 65.0), HX + 10.0), WORLD_MAX_X - 10.0)
            sy = random.choice((-23.0, 10.0))
        else:
            sx = min(max(self.x + random.choice((-1.0, 1.0)) * random.uniform(35.0, 80.0), -HX + 15.0), HX - 15.0)
            sy = random.choice((2.0, -23.0))
        n["x"], n["y"] = sx, sy
        n["home"] = (sx, sy)
        n["z"] = max(0.0, self.ground_z(sy, sx))
        n["state"] = "wander"
        n["hp"] = n["max_hp"]
        n["down_t"] = n["flinch_t"] = 0.0
        n["vx"] = n["vy"] = 0.0

    def _update_npcs(self, dt):
        if self._grab_t > 0.0:
            self._grab_t -= dt
            if self._grab_t <= 0.0 or self._grab_target is None or self.driving is not None:
                self._grab_target = None
            else:
                _hr = math.radians(self.heading)
                tgt = self._grab_target
                tgt["x"] = self.x - math.sin(_hr) * 1.15
                tgt["y"] = self.y + math.cos(_hr) * 1.15
                tgt["h"] = (self.heading + 180.0) % 360.0
                self._npc_collide_world(tgt)

        npcs = getattr(self, "npcs", [])
        for i in range(len(npcs)):
            a = npcs[i]
            if a["down_t"] > 0.0:
                continue
            for j in range(i + 1, len(npcs)):
                b = npcs[j]
                if b["down_t"] > 0.0:
                    continue
                dx, dy = a["x"] - b["x"], a["y"] - b["y"]
                d2 = dx * dx + dy * dy
                if d2 < 0.68 * 0.68:
                    d = math.sqrt(d2) or 0.01
                    push = (0.68 - d) * 0.5
                    nx_, ny_ = dx / d, dy / d
                    a["x"] += nx_ * push; a["y"] += ny_ * push
                    b["x"] -= nx_ * push; b["y"] -= ny_ * push

        for n in npcs:
            dt_n = dt
            if n.get("freeze_t", 0.0) > 0.0:
                n["freeze_t"] = max(0.0, n["freeze_t"] - dt)
                dt_n = dt * 0.08
            n["balance"] = min(100.0, n.get("balance", 100.0) + 18.0 * dt)
            d_pl = math.hypot(n["x"] - self.x, n["y"] - self.y)
            if d_pl > 115.0:
                if n["state"] != "follow" and n["down_t"] <= 0.0 and random.random() < 0.06:
                    self._relocate_npc_near_player(n)
                else:
                    if not n["root"].isHidden():
                        n["root"].hide()
                    continue
            if n["root"].isHidden():
                n["root"].show()
            if d_pl > 42.0 and n["down_t"] <= 0.0 and ((int(self.time * 60) + n["id"]) % 3 != 0):
                continue
            if n["atk_cd"] > 0.0:
                n["atk_cd"] -= dt_n
            if n["punch_t"] > 0.0:
                n["punch_t"] -= dt_n
            if n.get("flinch_t", 0.0) > 0.0:
                n["flinch_t"] = max(0.0, n["flinch_t"] - dt_n)
            if n.get("block_t", 0.0) > 0.0:
                n["block_t"] = max(0.0, n["block_t"] - dt_n)
            if n.get("stagger_t", 0.0) > 0.0:
                n["stagger_t"] = max(0.0, n["stagger_t"] - dt_n)

            if n["down_t"] > 0.0:
                n["down_t"] -= dt_n
                gz_n = max(0.0, self.ground_z(n["y"], n["x"]))
                in_air = (n["z"] > gz_n + 0.04) or (n.get("vz", 0.0) > 0.2)
                n["x"] += n["vx"] * dt_n; n["y"] += n["vy"] * dt_n
                drag = 0.40 if in_air else 5.8
                n["vx"] *= max(0.0, 1.0 - drag * dt_n)
                n["vy"] *= max(0.0, 1.0 - drag * dt_n)

                # غبار انزلاق الجسم على الأرض
                spd_slide = math.hypot(n["vx"], n["vy"])
                if not in_air and spd_slide > 2.6 and random.random() < 0.35:
                    self._emit_vfx(n["x"], n["y"], gz_n + 0.08, 0.0, 0.0, 0.5, 0.30, 1.05, (0.75, 0.72, 0.66, 0.26), life=0.38, smoke=True, glow=False)

                # تأثير الدومينو: جسم مسرع يطرح شخصاً آخر واقفاً في طريقه
                if spd_slide > 3.8:
                    for o in npcs:
                        if o is n or o["down_t"] > 0.0 or o["hp"] <= 0.0:
                            continue
                        if math.hypot(o["x"] - n["x"], o["y"] - n["y"]) < 0.78:
                            o["vx"], o["vy"] = n["vx"] * 0.55, n["vy"] * 0.55
                            o["hp"] = max(0.0, o["hp"] - 10.0)
                            self._trigger_npc_fall(o, o["vx"], o["vy"], vz=1.0, down_t=1.9)
                            self._play_sfx_var(("pain_1.wav", "pain_3.wav"), 0.65)
                            n["vx"] *= 0.45; n["vy"] *= 0.45
                            break

                # الفيزياء الدورانية للسقوط (زاوية الميل والالتفاف + ارتداد الأرض)
                tot_tilt = math.hypot(n["fall_p"], n["fall_r"])
                if tot_tilt < 86.0:
                    sin_t = max(0.22, math.sin(math.radians(min(86.0, max(6.0, tot_tilt)))))
                    if abs(n["fall_p"]) >= abs(n["fall_r"]) * 0.55:
                        n["fall_vp"] += math.copysign(640.0 * sin_t, n["fall_p"] if abs(n["fall_p"]) > 0.5 else n["fall_vp"]) * dt_n
                    else:
                        n["fall_vr"] += math.copysign(600.0 * sin_t, n["fall_r"] if abs(n["fall_r"]) > 0.5 else n["fall_vr"]) * dt_n
                    n["fall_p"] += n["fall_vp"] * dt_n
                    n["fall_r"] += n["fall_vr"] * dt_n
                    n["fall_yaw"] += n["fall_vyaw"] * dt_n
                    n["fall_vp"] *= math.exp(-1.8 * dt_n)
                    n["fall_vr"] *= math.exp(-1.8 * dt_n)
                    n["fall_vyaw"] *= math.exp(-3.2 * dt_n)
                    new_tilt = math.hypot(n["fall_p"], n["fall_r"])
                    if new_tilt >= 86.0:
                        sc = 86.0 / max(1e-4, new_tilt)
                        n["fall_p"] *= sc; n["fall_r"] *= sc
                        if not n["fall_ground_hit"]:
                            n["fall_ground_hit"] = True
                            n["fall_vp"] = -n["fall_vp"] * 0.24
                            n["fall_vr"] = -n["fall_vr"] * 0.24
                            self._play_sfx_var("body_fall.wav", 0.85)
                            self._emit_vfx(n["x"], n["y"], gz_n + 0.10, 0.0, 0.0, 0.7, 0.40, 1.45, (0.76, 0.73, 0.67, 0.36), life=0.48, smoke=True, glow=False)
                            if d_pl < 5.0:
                                self.cam_ctl.impact(0.14)
                else:
                    n["fall_vp"] *= math.exp(-14.0 * dt_n)
                    n["fall_vr"] *= math.exp(-14.0 * dt_n)
                    n["fall_vyaw"] *= math.exp(-14.0 * dt_n)
                    n["fall_p"] += n["fall_vp"] * dt_n
                    n["fall_r"] += n["fall_vr"] * dt_n

                self._npc_collide_world(n)
                if n["down_t"] <= 0.0:
                    if n["hp"] <= 0.0:
                        if d_pl < 65.0:
                            n["down_t"] = 4.0
                        else:
                            n["hp"], n["dead"], n["broken_nose"], n["head_hits"] = n["max_hp"], False, False, 0
                            n["fall_p"] = n["fall_r"] = n["fall_vp"] = n["fall_vr"] = n["fall_yaw"] = n["fall_vyaw"] = 0.0
                            ns = n["rig"].get("nose")
                            if ns is not None:
                                ns.setColorScale(1.0, 1.0, 1.0, 1.0); ns.setR(0.0); ns.hide()
                            self._update_face_damage(n["rig"], 1.0, False)
                            self._relocate_npc_near_player(n)
                    else:
                        n["fall_p"] = n["fall_r"] = n["fall_vp"] = n["fall_vr"] = n["fall_yaw"] = n["fall_vyaw"] = 0.0
                        n["balance"] = 100.0
                gz_n = max(0.0, self.ground_z(n["y"], n["x"]))
                if n.get("vz", 0.0) != 0.0 or n["z"] > gz_n + 0.02:
                    n["vz"] = n.get("vz", 0.0) - 18.0 * dt_n
                    n["z"] += n["vz"] * dt_n
                    if n["z"] <= gz_n:
                        if n["vz"] < -2.4:
                            self._play_sfx_var("body_fall.wav", 0.80)
                            n["vz"] = -n["vz"] * 0.22 if n["vz"] < -3.5 else 0.0
                        else:
                            n["vz"] = 0.0
                        n["z"] = gz_n
                else:
                    n["z"] = gz_n
                n["root"].setPos(n["x"], n["y"], n["z"])
                self._animate_npc(n, dt_n, 0.0)
                continue

            spd = 0.0
            if n is not self._grab_target and n.get("flinch_t", 0.0) <= 0.0:
                if n["state"] == "flee":
                    dx, dy = n["x"] - self.x, n["y"] - self.y
                    dl = math.hypot(dx, dy) or 1.0
                    spd = 6.2
                    n["h"] = math.degrees(math.atan2(-dx / dl, dy / dl))
                    nx_t = n["x"] + (dx / dl) * spd * dt_n
                    ny_t = n["y"] + (dy / dl) * spd * dt_n
                    if self.ground_z(ny_t, nx_t) >= 0.0:
                        n["x"], n["y"] = nx_t, ny_t
                    if d_pl > 65.0:
                        n["state"] = "wander"
                elif n["state"] == "fight" and self.driving is None and self._dead_t <= 0.0:
                    dx, dy = self.x - n["x"], self.y - n["y"]
                    dl = math.hypot(dx, dy) or 1.0
                    n["h"] = math.degrees(math.atan2(-dx / dl, dy / dl))
                    if n["block_t"] > 0.0:
                        spd = 1.0
                    elif dl > 1.55:
                        spd = 5.0 if dl > 2.6 else 3.2
                        nx_t = n["x"] + (dx / dl) * spd * dt_n
                        ny_t = n["y"] + (dy / dl) * spd * dt_n
                        if self.ground_z(ny_t, nx_t) >= 0.0:
                            n["x"], n["y"] = nx_t, ny_t
                        if dl < 3.0:
                            n["strafe_t"] -= dt_n
                            if n["strafe_t"] <= 0.0:
                                n["strafe_dir"] = -n["strafe_dir"]
                                n["strafe_t"] = random.uniform(0.9, 2.0)
                            sx_t = n["x"] + (-dy / dl) * n["strafe_dir"] * 1.4 * dt_n
                            sy_t = n["y"] + (dx / dl) * n["strafe_dir"] * 1.4 * dt_n
                            if self.ground_z(sy_t, sx_t) >= 0.0:
                                n["x"], n["y"] = sx_t, sy_t
                    elif n["atk_cd"] <= 0.0 and n["punch_t"] <= 0.0:
                        n["atk_kind"] = random.choice(("jab", "hook", "kick"))
                        n["punch_t"] = 0.42 if n["atk_kind"] == "jab" else 0.50
                        n["atk_hit_done"] = False
                        n["atk_cd"] = random.uniform(0.85, 1.35)
                        self._play_sfx_var("swing_light.wav", 0.45)

                    # تطبيق ضربة الخصم في ذروة الحركة فقط (مع إمكانية التفادي والصدّ)
                    if n["punch_t"] > 0.0 and not n.get("atk_hit_done"):
                        dur_n = 0.42 if n.get("atk_kind") == "jab" else 0.50
                        prog_n = 1.0 - (n["punch_t"] / dur_n)
                        if prog_n >= 0.42 and dl < 1.80:
                            n["atk_hit_done"] = True
                            if self._roll_t > 0.0:
                                self._flash_money("DODGED!", (0.55, 0.95, 1.0, 1), 0.7)
                            elif getattr(self, "_blocking", False):
                                parry = (self.time - getattr(self, "_block_start_t", 0.0)) < 0.30
                                dmg_in = 0.5 if parry else 2.2
                                self._counter_t = 1.15
                                self.kb_x, self.kb_y = -(dx / dl) * 1.5, -(dy / dl) * 1.5
                                n["vx"] -= (dx / dl) * (3.5 if parry else 1.8)
                                n["vy"] -= (dy / dl) * (3.5 if parry else 1.8)
                                if parry:
                                    n["flinch_t"], n["flinch_kind"] = 0.42, "gut"
                                self._play_sfx_var("hit_block.wav", 0.78)
                                self._flash_money("PARRY! COUNTER!" if parry else "BLOCKED! COUNTER!", (0.55, 0.90, 1.0, 1), 0.8)
                                self.player_hp = max(0.0, self.player_hp - dmg_in)
                            else:
                                heavy_n = n.get("atk_kind") in ("hook", "kick")
                                dmg_in = 12.0 if heavy_n else 7.5
                                self._flinch_t = 0.30
                                self._dmg_flash_t = 0.32
                                self.kb_x, self.kb_y = (dx / dl) * (3.2 if heavy_n else 1.8), (dy / dl) * (3.2 if heavy_n else 1.8)
                                self.cam_ctl.impact(0.32 if heavy_n else 0.20)
                                self._spawn_blood(self.x, self.y, self._feet_z + 1.45)
                                self._play_sfx_var("hit_flesh_heavy.wav" if heavy_n else "hit_flesh_light.wav", 0.80)
                                self._play_sfx_var(("pain_1.wav", "pain_2.wav", "pain_3.wav"), 0.75)
                                self.player_hp = max(0.0, self.player_hp - dmg_in)
                                if self.player_hp <= 0.0 and self._dead_t <= 0.0:
                                    self._dead_t = 1.5
                                    self._was_dead = True
                                    self._play_sfx_var("ko_groan.wav", 0.92)
                                    self._play_sfx_var("body_fall.wav", 0.85)

                elif n["state"] == "follow" and self.driving is None:
                    dx, dy = self.x - n["x"], self.y - n["y"]
                    dl = math.hypot(dx, dy) or 1.0
                    enemy = next((e for e in self.npcs if e["state"] == "fight" and e["hp"] > 0 and e["down_t"] <= 0 and math.hypot(e["x"] - self.x, e["y"] - self.y) < 18.0), None)
                    if enemy is not None:
                        edx, edy = enemy["x"] - n["x"], enemy["y"] - n["y"]
                        edl = math.hypot(edx, edy) or 1.0
                        n["h"] = math.degrees(math.atan2(-edx / edl, edy / edl))
                        if edl > 1.45:
                            spd = 5.4
                            n["x"] += (edx / edl) * spd * dt_n; n["y"] += (edy / edl) * spd * dt_n
                        elif n["atk_cd"] <= 0.0:
                            n["punch_t"], n["atk_cd"] = 0.35, 0.9
                            enemy["hp"] = max(0.0, enemy["hp"] - 16.0)
                            enemy["flinch_t"] = 0.30
                            self._spawn_blood(enemy["x"], enemy["y"], enemy["z"] + 1.45)
                            if enemy["hp"] <= 0.0:
                                enemy["down_t"] = 12.0
                    elif dl > 3.2:
                        spd = 5.5 if dl > 7.0 else 2.2
                        n["h"] = math.degrees(math.atan2(-dx / dl, dy / dl))
                        nx_t = n["x"] + (dx / dl) * spd * dt_n
                        ny_t = n["y"] + (dy / dl) * spd * dt_n
                        if self.ground_z(ny_t, nx_t) >= 0.0:
                            n["x"], n["y"] = nx_t, ny_t
                else:
                    n["w_t"] -= dt_n
                    if n["w_t"] <= 0.0:
                        n["w_t"] = random.uniform(2.5, 5.5)
                        n["h"] = (n["h"] + random.uniform(-90, 90)) % 360.0
                    spd = 1.4
                    hr = math.radians(n["h"])
                    nx_t = n["x"] - math.sin(hr) * spd * dt_n
                    ny_t = n["y"] + math.cos(hr) * spd * dt_n
                    gz_next = self.ground_z(ny_t, nx_t)
                    if gz_next >= 0.05 and math.hypot(nx_t - n["home"][0], ny_t - n["home"][1]) < 26.0:
                        n["x"], n["y"] = nx_t, ny_t
                    else:
                        n["h"] = (n["h"] + 160.0 + random.uniform(-30, 30)) % 360.0

            if n["vx"] != 0.0 or n["vy"] != 0.0:
                n["x"] += n["vx"] * dt_n
                n["y"] += n["vy"] * dt_n
                _fric = 0.4 if n["z"] > max(0.0, self.ground_z(n["y"], n["x"])) + 0.04 else 7.5
                n["vx"] *= max(0.0, 1.0 - _fric * dt_n)
                n["vy"] *= max(0.0, 1.0 - _fric * dt_n)
                if abs(n["vx"]) < 0.05:
                    n["vx"] = 0.0
                if abs(n["vy"]) < 0.05:
                    n["vy"] = 0.0

            self._npc_collide_world(n)
            if self.driving is None and d_pl < 0.65:
                ddx, ddy = n["x"] - self.x, n["y"] - self.y
                ddl = math.hypot(ddx, ddy) or 0.01
                n["x"] += (ddx / ddl) * (0.65 - ddl)
                n["y"] += (ddy / ddl) * (0.65 - ddl)

            gz_n = max(0.0, self.ground_z(n["y"], n["x"]))
            if n.get("vz", 0.0) != 0.0 or n["z"] > gz_n + 0.02:
                n["vz"] = n.get("vz", 0.0) - 18.0 * dt_n
                n["z"] += n["vz"] * dt_n
                if n["z"] <= gz_n:
                    if n["vz"] < -2.4:
                        self._play_sfx_var("body_fall.wav", 0.80)
                        self._emit_vfx(n["x"], n["y"], gz_n + 0.08, 0.0, 0.0, 0.6, 0.35, 1.35, (0.75, 0.72, 0.65, 0.35), life=0.45, smoke=True, glow=False)
                        n["vz"] = -n["vz"] * 0.22 if n["vz"] < -3.5 else 0.0
                    else:
                        n["vz"] = 0.0
                    n["z"] = gz_n
            else:
                n["z"] = gz_n
            n["root"].setPos(n["x"], n["y"], n["z"])
            n["root"].setH(n["h"] + 180.0)
            self._animate_npc(n, dt_n, spd)

    def _hijack_traffic_car(self, c):
        if c.get("lights_np") is not None:
            c["lights_np"].removeNode()
        if c.get("ao_np") is not None:
            c["ao_np"].removeNode()
            c["ao_np"] = None
        self.traffic.remove(c)
        root, node = c["root"], c["node"]
        h_world = root.getH()
        node.setH(180.0)
        root.setH(h_world - 180.0)
        spec = CAR_SPECS.get(c["fname"], CAR_SPECS["proc_roadster.proc"])
        dyn = CarDynamics(c["x"], c["y"], root.getH(), spec=spec)
        dyn.vx = c["dir"] * c["spd"] * 0.5
        v = {"node": node, "root": root, "x": c["x"], "y": c["y"], "z": self.ground_z(c["y"], c["x"]), "hidden": False, "h": h_world, "theta": 180.0,
             "dyn": dyn, "seat": self._default_seat(node, (0.0, -1.0), c["fname"]), "pitch": 0.0, "roll": 0.0, "coast": False,
             "fname": c["fname"], "fwd": (0.0, -1.0), "solid": None, "flyz": 0.85, "flyvs": 0.0, "flyfs": 0.0, "wheels": c["wheels"],
             "spec": spec, "hp": spec["max_hp"], "max_hp": spec["max_hp"],
             "nitro": 100.0, "wrecked": False}
        self.vehicles.append(v)
        tfx, tfy = self._traffic_fwd(c)
        self._spawn_ejected_driver(c["x"] - tfy * 1.9, c["y"] + tfx * 1.9)
        return v

    def toggle_car(self):
        if getattr(self, "driving", None) is not None:
            v = self.driving
            dyn = v["dyn"]
            if dyn is None and v["flyz"] > self._heli_floor(v) + 0.8:
                return
            fx, fy = self._car_forward(v)
            self.x, self.y = v["x"] - fy * 1.8, v["y"] + fx * 1.8
            self.driving = None
            self._phys_set_active(True)
            self.car_speed = 0.0
            self.cam_ctl.look_back = False
            if self.char:
                self.char.reparentTo(self.render)
                self.char.setP(0.0)
                self.char.setR(0.0)
                self.char.show()
            if dyn is not None and (abs(dyn.vf) > 1.0 or abs(dyn.vl) > 1.0):
                v["coast"] = True
            elif dyn is not None:
                self._park_car(v)
            else:
                v["node"].setP(0.0)
                v["node"].setR(0.0)
                v["flyvs"] = v["flyfs"] = 0.0
                try:
                    _mn, _mx = v["node"].getTightBounds(self.render)
                    if _mn is not None and _mx is not None:
                        v["solid"] = (_mn.getX(), _mx.getX(), _mn.getY(), _mx.getY(), _mn.getZ(), _mx.getZ(), (_mn.getX() + _mx.getX()) * 0.5, (_mn.getY() + _mx.getY()) * 0.5)
                        self.solids.append(v["solid"])
                        self._rebuild_solid_bins()
                except Exception:
                    pass
            self._feet_z = max(self.ground_z(self.y, self.x), v["flyz"]) if dyn is None and v["flyz"] > self.ground_z(self.y, self.x) + 0.5 and self.y <= 30.0 else self.ground_z(self.y, self.x)
            self.collide()
            _real_vals = set(_ENG_REAL.values())
            for _sn, _s in list(getattr(self, "sfx", {}).items()):
                if _sn.startswith("eng_") or _sn in _real_vals or _sn in ("car_engine_loop.mp3", "drift_loop.wav", "drift_burnout.mp3", "brake_screech.mp3", "nitro_loop.wav", "nitro_real.wav", "turbo_spool_v2.wav", "heli_loop_v2.wav", "limiter.wav", "peel.wav"):
                    _s.stop()
            self._nitro_on = self._nitro_prev = False
            self._update_speed_fx(0.0, False, None)
            self._drift_vol = self._brake_vol = 0.0
            if getattr(self, "_nfs_panel", None) is not None:
                self._nfs_panel.hide()
                if self.nfs_title is not None:
                    self.nfs_title.setText("")
                if self.drift_text is not None:
                    self.drift_text.setText("")
            return
        if self.is_swimming:
            return
        best, best_t, bd = None, None, 4.5
        for v in getattr(self, "vehicles", []):
            if not v.get("sunk"):
                rr = 4.0 if v.get("fwd") else (4.8 if v["fname"] == "helicopter.bam" else 0.0)
                d = math.hypot(v["x"] - self.x, v["y"] - self.y)
                if rr and d < rr and d < bd:
                    bd, best, best_t = d, v, None
        for c in getattr(self, "traffic", []):
            if c["state"] not in ("parked", "crashed"):
                d = math.hypot(c["x"] - self.x, c.get("lane_y", c["y"]) - self.y)
                if d < 4.2 and d < bd:
                    bd, best, best_t = d, None, c
        if best is None and best_t is None:
            return
        if best_t is not None:
            best = self._hijack_traffic_car(best_t)
        self._enter_vehicle(best)

    def _enter_vehicle(self, best):
        if best.get("solid") is not None:
            try:
                self.solids.remove(best["solid"])
                self._rebuild_solid_bins()
            except ValueError:
                pass
            best["solid"] = None
        best["coast"] = False
        self.driving = best
        self._phys_acc = 0.0
        self._phys_set_active(False)
        self.car_speed = best["dyn"].vf if best.get("dyn") is not None else 0.0
        self.is_swimming = False
        if self.char:
            if best.get("seat"):
                sx, sy, sz = best["seat"]
                self.char.reparentTo(best["root"])
                self.char.setPos(sx, sy, max(-0.45, sz))
                self.char.setHpr(180.0, 0.0, 0.0)
                self.sitting = False
                self._animate_character(0.016, False, False, False, 0.0)
            else:
                self.char.hide()
        if best.get("dyn") is not None:
            self.cam_ctl.yaw = best["dyn"].yaw
            if self.sfx.get("car_engine_start.mp3"):
                self.sfx["car_engine_start.mp3"].setVolume(0.9)
                self.sfx["car_engine_start.mp3"].play()
            self._eng_fam = _ENG_FAM.get(best["fname"], "small")
            _real_vals = set(_ENG_REAL.values())
            for _nm, _s in list(self.sfx.items()):
                if _nm.startswith("eng_") or _nm in _real_vals or _nm == "car_engine_loop.mp3":
                    _s.stop()
            _rk = _ENG_REAL.get(self._eng_fam, "engine_small.mp3")
            _re = self.sfx.get(_rk) or self.sfx.get("car_engine_loop.mp3")
            self._eng_real_key = _rk if self.sfx.get(_rk) else ("car_engine_loop.mp3" if self.sfx.get("car_engine_loop.mp3") else None)
            if _re is not None:
                _re.setLoop(True)
                _re.setVolume(0.0)
                _re.setPlayRate(0.85)
                _re.play()
                self._eng_rate = self._eng_last_rate = 0.85
            else:
                for _s in (self.sfx.get("eng_%s_idle_v3.wav" % self._eng_fam), self.sfx.get("eng_%s_load_v3.wav" % self._eng_fam)):
                    if _s is not None:
                        _s.setLoop(True)
                        _s.setVolume(0.0)
                        _s.setPlayRate(0.95)
                        _s.play()
                self._eng_rate = self._eng_last_rate = 0.95
            self._eng_vol = self._eng_load = self._prev_thr = self._pop_cd = self._drift_vol = self._brake_vol = self._nitro_burst_cd = 0.0
            self._ign_rev_t, self._prev_gear, self._nitro_prev = 0.55, 0, False
            self.cam_ctl.pitch = 7.5
            if getattr(self, "_nfs_panel", None) is not None:
                self._nfs_panel.show()
                if self.nfs_title is not None:
                    self.nfs_title.setText(best.get("spec", CAR_SPECS["proc_roadster.proc"])["name"])
        else:
            self.cam_ctl.yaw = best["h"] + 180.0

    def _update_sounds(self, dt, spd):
        if getattr(self, "_horn_stop_t", 0.0) > 0.0:
            self._horn_stop_t -= dt
            if self._horn_stop_t <= 0.0 and self.sfx.get("car_horn.mp3"):
                self.sfx["car_horn.mp3"].stop()
        _sea = self.sfx.get("sea_waves.mp3")
        if _sea is not None:
            _t = min(max((self.y + 27.5) / 56.5, 0.0), 1.0)
            self._sea_vol += ((0.10 + 0.90 * (_t * _t * (3.0 - 2.0 * _t))) * 0.9 - self._sea_vol) * min(1.0, 3.0 * max(dt, 0.0))
            _sea.setVolume(self._sea_vol)
        _day = 1.0 if 6.5 <= self.hour < 17.5 else 0.0
        if self.sfx.get("seagulls.mp3"):
            self.sfx["seagulls.mp3"].setVolume(0.16 * _day)
        if self.sfx.get("night_crickets.mp3"):
            self.sfx["night_crickets.mp3"].setVolume(0.14 * (1.0 - _day))
        _sir = self.sfx.get("siren_loop.mp3")
        if _sir is not None:
            _psir = (self.driving is not None and "police" in self.driving["fname"] and getattr(self, "_player_siren", False))
            if _psir and not self._siren_on:
                self._siren_on = True
                _sir.setLoop(True)
                _sir.setVolume(0.32)
                _sir.play()
            elif not _psir and self._siren_on:
                self._siren_on = False
                _sir.stop()
        if self._horn_cd > 0.0:
            self._horn_cd -= dt
        _mode = None if (self.driving is not None or self.is_swimming or spd < 0.3) else ("run" if spd > 3.5 else "walk")
        _, _, _, _surf_cur = self._surface_props(self.x, self.y)
        _surf_key = {"sand": "step_sand_v1.wav", "asphalt": "step_asphalt_v1.wav"}.get(_surf_cur, "step_sidewalk_v1.wav")
        if _mode != self._step_mode or _surf_key != getattr(self, "_step_surf", None):
            for _nm in ("footsteps_walking.mp3", "footsteps_running.mp3", "step_asphalt_v1.wav", "step_sand_v1.wav", "step_sidewalk_v1.wav"):
                if self.sfx.get(_nm):
                    self.sfx[_nm].stop()
            if _mode is not None:
                _s = self.sfx.get(_surf_key) or self.sfx.get("footsteps_running.mp3" if _mode == "run" else "footsteps_walking.mp3")
                if _s is not None:
                    _s.setLoop(True)
                    _s.setVolume(0.55 if _mode == "run" else 0.42)
                    _s.play()
            self._step_mode, self._step_surf = _mode, _surf_key
        if self._step_mode is not None:
            _s = self.sfx.get(_surf_key) or self.sfx.get("footsteps_running.mp3" if self._step_mode == "run" else "footsteps_walking.mp3")
            if _s is not None:
                _s.setPlayRate(min(max(spd / max(RUN_SPEED_MPS if self._step_mode == "run" else WALK_SPEED_MPS, 1.0), 0.75), 1.45))
        if self.driving is not None and self.driving.get("dyn") is not None:
            fam = getattr(self, "_eng_fam", "small")
            _rk = getattr(self, "_eng_real_key", None) or _ENG_REAL.get(fam, "engine_small.mp3")
            _re = self.sfx.get(_rk) or self.sfx.get("car_engine_loop.mp3")
            _rpm, _thr = getattr(self, "car_rpm", 0.25), getattr(self, "car_thr", 0.0)
            if getattr(self, "car_drifting", False) and _thr > 0:
                _rpm = max(_rpm, 0.72)
            if getattr(self, "_ign_rev_t", 0.0) > 0.0:
                self._ign_rev_t -= dt
                _ign_u = math.sin(math.pi * max(0.0, self._ign_rev_t / 0.55))
                _rpm, _thr = max(_rpm, 0.25 + 0.58 * _ign_u), max(_thr, 0.85 * _ign_u)
            _shift_dip = 0.55 if getattr(self, "car_shifting", False) else 1.0
            if _re is not None:
                if _re.status() != _re.PLAYING:
                    _re.setLoop(True)
                    _re.play()
                _t_rate = min(1.38, max(0.80, 0.80 + 0.58 * _rpm + (0.06 if getattr(self, "_nitro_on", False) else 0.0)))
                self._eng_rate += (_t_rate - self._eng_rate) * min(1.0, 14.0 * dt)
                self._eng_vol += (((0.34 + 0.36 * _rpm + 0.22 * _thr) * _shift_dip) - self._eng_vol) * min(1.0, 14.0 * dt)
                _re.setVolume(min(1.0, self._eng_vol))
                if abs(self._eng_rate - getattr(self, "_eng_last_rate", -1.0)) > 0.008:
                    _re.setPlayRate(self._eng_rate)
                    self._eng_last_rate = self._eng_rate
            else:
                _si, _sl = self.sfx.get("eng_%s_idle_v3.wav" % fam), self.sfx.get("eng_%s_load_v3.wav" % fam)
                if _si is not None and _sl is not None:
                    for _s in (_si, _sl):
                        if _s.status() != _s.PLAYING:
                            _s.setLoop(True)
                            _s.play()
                    self._eng_rate += ((0.70 + 1.35 * _rpm + (0.12 if getattr(self, "_nitro_on", False) else 0.0)) - self._eng_rate) * min(1.0, 16.0 * dt)
                    self._eng_load += (min(1.0, 0.12 + 0.88 * _thr) * _shift_dip - self._eng_load) * min(1.0, 18.0 * dt)
                    self._eng_vol += ((0.28 + 0.36 * _rpm + 0.20 * _thr) * _shift_dip - self._eng_vol) * min(1.0, 16.0 * dt)
                    _si.setVolume(self._eng_vol * (1.0 - 0.65 * self._eng_load))
                    _sl.setVolume(self._eng_vol * self._eng_load)
                    if abs(self._eng_rate - getattr(self, "_eng_last_rate", -1.0)) > 0.010:
                        _si.setPlayRate(self._eng_rate)
                        _sl.setPlayRate(self._eng_rate)
                        self._eng_last_rate = self._eng_rate

    def _car_dims(self, fname):
        return {"proc_supercar.proc": (4.94, 1.88), "proc_police.proc": (4.92, 1.86), "proc_roadster.proc": (4.68, 1.82),
                "rx7.bam": (4.32, 1.82), "challenger.bam": (5.02, 2.00), "motorcycle.bam": (2.12, 0.72)}.get(fname, CAR_DIMS_EXTRA.get(fname, (4.5, 1.9)))

    def _car_circles(self, x, y, fx, fy, fname):
        L, W = self._car_dims(fname)
        r = W * 0.5 + 0.06
        off = max(0.0, L * 0.5 - r)
        return [(x, y, r)] if off < 0.05 else [(x + fx * off, y + fy * off, r), (x, y, r), (x - fx * off, y - fy * off, r)]

    def _car_perimeter_pts(self, x, y, fx, fy, fname):
        L, W = self._car_dims(fname)
        rx, ry = -fy, fx
        r = min(0.34, W * 0.35)
        hl = max(0.2, L * 0.5 - r)
        hw = max(0.1, W * 0.5 - r)
        pts = [
            (x + fx * hl + rx * hw, y + fy * hl + ry * hw),
            (x + fx * hl,           y + fy * hl),
            (x + fx * hl - rx * hw, y + fy * hl - ry * hw),
            (x + rx * hw,           y + ry * hw),
            (x - rx * hw,           y - ry * hw),
            (x - fx * hl + rx * hw, y - fy * hl + ry * hw),
            (x - fx * hl,           y - fy * hl),
            (x - fx * hl - rx * hw, y - fy * hl - ry * hw),
        ]
        return pts, r

    def _traffic_fwd(self, c):
        h = math.radians(c["root"].getH())
        return (math.sin(h), -math.cos(h))

    def _collide_traffic_circles(self):
        pr = 0.35
        for c in getattr(self, "traffic", []):
            if c["state"] in ("parked", "crashed") or c["root"].isHidden():
                continue
            cy0 = c.get("lane_y", c["y"])
            if abs(c["x"] - self.x) > 6.5 or abs(cy0 - self.y) > 6.5:
                continue
            fx, fy = self._traffic_fwd(c)
            for (cx, cy, cr) in self._car_circles(c["x"], cy0, fx, fy, c["fname"]):
                dx, dy = self.x - cx, self.y - cy
                d2, rr = dx * dx + dy * dy, cr + pr
                if d2 < rr * rr:
                    d = math.sqrt(d2) or 0.01
                    self.x, self.y = cx + dx / d * rr, cy + dy / d * rr

    def _car_hit_npcs(self, v):
        dv_dyn = v.get("dyn")
        if dv_dyn is None:
            return
        spd = math.hypot(dv_dyn.vx, dv_dyn.vy)
        if spd < 1.2:
            return
        fx, fy = self._car_forward(v)
        pts, pr = self._car_perimeter_pts(v["x"], v["y"], fx, fy, v["fname"])
        for n in getattr(self, "npcs", []):
            if n.get("dead") or n["root"].isHidden():
                continue
            if n["down_t"] > 0.0 and n["hp"] > 0.0:
                continue
            if abs(n["x"] - v["x"]) > 4.5 or abs(n["y"] - v["y"]) > 4.5:
                continue
            for (px, py) in pts:
                dx, dy = n["x"] - px, n["y"] - py
                d2, rr = dx * dx + dy * dy, pr + 0.34
                if d2 < rr * rr:
                    d = math.sqrt(d2) or 0.01
                    nx_, ny_ = dx / d, dy / d
                    n["x"] += nx_ * (rr - d + 0.30)
                    n["y"] += ny_ * (rr - d + 0.30)
                    n["vx"] = dv_dyn.vx * 0.75 + nx_ * max(3.5, spd * 0.35)
                    n["vy"] = dv_dyn.vy * 0.75 + ny_ * max(3.5, spd * 0.35)
                    # أي صدمة أسرع من ~20 كم/س تقتل المار فوراً ويبقى جثة لا ينهض!
                    if spd >= 5.6:
                        n["hp"] = 0.0
                        n["dead"] = True
                        n["down_t"] = 28.0
                    else:
                        n["hp"] = max(0.0, n["hp"] - spd * 8.0)
                        n["dead"] = (n["hp"] <= 0.0)
                        n["down_t"] = 28.0 if n["dead"] else 3.2
                    self._trigger_npc_fall(n, n["vx"], n["vy"], vz=min(5.0, spd * 0.35), down_t=28.0 if n["dead"] else 3.2)
                    self._spawn_blood(n["x"], n["y"], n["z"] + 0.85)
                    self._update_face_damage(n["rig"], n["hp"] / max(1.0, n["max_hp"]), n["broken_nose"])
                    if v is self.driving:
                        self.cam_ctl.impact(min(0.40, spd * 0.018))
                        if self.sfx.get("punch_hit.mp3"):
                            self.sfx["punch_hit.mp3"].setVolume(0.75)
                            self.sfx["punch_hit.mp3"].play()
                        if n["dead"]:
                            self.add_money(random.randint(8, 18), "ROADKILL")
                    break

    def _car_collide_traffic(self, v):
        """اصطدام واحد متوازن يعتمد على الكتلة بدون تجميد مبالغ فيه أو تطاير سيارات المرور."""
        fx, fy = self._car_forward(v)
        pts, pr = self._car_perimeter_pts(v["x"], v["y"], fx, fy, v["fname"])
        dv_dyn = v.get("dyn")
        max_imp = 0.0
        for c in getattr(self, "traffic", []):
            if c["state"] == "parked" or c["root"].isHidden():
                continue
            cy0 = c["y"] if c["state"] == "crashed" else c.get("lane_y", c["y"])
            if abs(c["x"] - v["x"]) > 8.5 or abs(cy0 - v["y"]) > 8.5:
                continue
            tfx, tfy = self._traffic_fwd(c)
            circles = self._car_circles(c["x"], cy0, tfx, tfy, c["fname"])
            hit_nx = hit_ny = cnt_h = 0.0
            hit_px, hit_py = c["x"], cy0
            for (px, py) in pts:
                for (cx, cy, cr) in circles:
                    dx, dy = px - cx, py - cy
                    d2, rr = dx * dx + dy * dy, cr + pr
                    if d2 < rr * rr:
                        d_l = math.sqrt(d2) or 0.01
                        ov = rr - d_l
                        nx_, ny_ = dx / d_l, dy / d_l
                        v["x"] += nx_ * ov * 0.45
                        v["y"] += ny_ * ov * 0.45
                        c["x"] -= nx_ * ov * 0.55
                        c["y"] = c["lane_y"] = cy0 - ny_ * ov * 0.55
                        hit_nx += nx_; hit_ny += ny_; cnt_h += 1.0
                        hit_px, hit_py = px, py
            if cnt_h > 0.0 and dv_dyn is not None:
                nlen = math.hypot(hit_nx, hit_ny) or 1.0
                nx_, ny_ = hit_nx / nlen, hit_ny / nlen
                dv_dyn.x, dv_dyn.y = v["x"], v["y"]
                cvx0 = c["cvx"] if c["state"] == "crashed" else c["dir"] * c["spd"]
                cvy0 = c["cvy"] if c["state"] == "crashed" else 0.0
                vrn = (dv_dyn.vx - cvx0) * nx_ + (dv_dyn.vy - cvy0) * ny_
                if vrn < -0.2:
                    rel_v = -vrn
                    max_imp = max(max_imp, rel_v)
                    m1 = self._car_mass(v)
                    m2 = self._car_mass({"spec": CAR_SPECS.get(c["fname"], {})})
                    j = -(1.0 + 0.18) * vrn / (1.0 / m1 + 1.0 / m2)
                    dv_dyn.vx += j * nx_ / m1
                    dv_dyn.vy += j * ny_ / m1
                    dv_dyn.yawrate = max(-2.4, min(2.4, dv_dyn.yawrate + ((hit_px - v["x"]) * ny_ - (hit_py - v["y"]) * nx_) * j / (m1 * 4.5)))
                    if c.get("hit_cd", 0.0) <= 0.0:
                        c["hit_cd"] = 0.40
                        c["hp"] = max(0.0, c["hp"] - max(6.0, rel_v * 2.8))
                        v["hp"] = max(0.0, v["hp"] - max(2.0, rel_v * 1.1))
                        c["state"] = "crashed"
                        c["crash_t"] = max(c.get("crash_t", 0.0), 8.0)
                        c["cz"] = self.ground_z(c["y"], c["x"]) + 0.02
                        c["cvx"] = cvx0 - j * nx_ / m2
                        c["cvy"] = cvy0 - j * ny_ / m2
                        c["yaw"] = c["root"].getH()
                        c["spin"] = max(-110.0, min(110.0, ((hit_px - c["x"]) * ny_ - (hit_py - c["y"]) * nx_) * rel_v * 5.0))
                        c["cvz"] = 0.0
                        c["rvel"] = max(-35.0, min(35.0, random.uniform(-18.0, 18.0)))
                        c["pvel"] = random.uniform(-16.0, 16.0)
                        if v is self.driving and rel_v > 2.5:
                            self.cam_ctl.impact(min(0.85, 0.20 + rel_v * 0.025))
                            for _ in range(5):
                                self._emit_vfx((v["x"] + c["x"]) * 0.5, (v["y"] + c["y"]) * 0.5, c["cz"] + 0.6,
                                               random.uniform(-4, 4), random.uniform(-4, 4), random.uniform(1.5, 4),
                                               0.18, 0.04, (1.0, 0.78, 0.2, 0.90), life=0.30, grav=-14.0)
                            _cr = self.sfx.get("crash_heavy_v1.wav" if rel_v > 12.0 else "crash_light_v1.wav") or self.sfx.get("crash_hit.wav")
                            if _cr is not None:
                                _cr.setVolume(min(0.85, 0.25 + rel_v * 0.03))
                                _cr.play()
        return max_imp

    def _car_collide(self, v, cz):
        fx, fy = self._car_forward(v)
        pts, r = self._car_perimeter_pts(v["x"], v["y"], fx, fy, v["fname"])
        tx = ty = cpx = cpy = cnt = 0.0
        for (px, py) in pts:
            cand = self._solid_bins.get(int(math.floor(px / 25.0)), ()) if self._solid_bins else self.solids
            for (x0, x1, y0, y1, z0, z1, cx, cy) in cand:
                if cz > z1 - 0.25 or cz + 1.6 < z0 or abs(px - cx) > (x1 - x0) * 0.5 + r + 0.05 or abs(py - cy) > (y1 - y0) * 0.5 + r + 0.05:
                    continue
                nx, ny = min(max(px, x0), x1), min(max(py, y0), y1)
                dx, dy = px - nx, py - ny
                d2 = dx * dx + dy * dy
                if d2 > r * r:
                    continue
                if d2 > 1e-9:
                    dl = math.sqrt(d2)
                    mx_, my_ = (nx + dx / dl * r) - px, (ny + dy / dl * r) - py
                else:
                    exits = [(px - x0 + r, 0), (x1 - px + r, 1), (py - y0 + r, 2), (y1 - py + r, 3)]
                    exits.sort()
                    side = exits[0][1]
                    mx_, my_ = ((x0 - r) - px, 0.0) if side == 0 else (((x1 + r) - px, 0.0) if side == 1 else ((0.0, (y0 - r) - py) if side == 2 else (0.0, (y1 + r) - py)))
                v["x"] += mx_
                v["y"] += my_
                tx += mx_
                ty += my_
                cpx += px
                cpy += py
                cnt += 1
                px += mx_
                py += my_
        others = [(ov["x"], ov["y"], self._car_forward(ov), ov["fname"], ov) for ov in getattr(self, "vehicles", []) if ov is not v and ov.get("dyn") is not None and not ov.get("sunk") and not ov["root"].isHidden()]
        for ox, oy, (ofx, ofy), ofn, oref in others:
            if abs(ox - v["x"]) > 7.5 or abs(oy - v["y"]) > 7.5:
                continue
            circles = self._car_circles(ox, oy, ofx, ofy, ofn)
            for (px, py) in pts:
                for (cx, cy, cr) in circles:
                    dx, dy = px - cx, py - cy
                    d2, rr = dx * dx + dy * dy, cr + r
                    if d2 < rr * rr:
                        d = math.sqrt(d2) or 0.01
                        ov = rr - d
                        nx_, ny_ = (px - cx) / d, (py - cy) / d
                        v["x"] += nx_ * ov * 0.52
                        v["y"] += ny_ * ov * 0.52
                        if oref is not None and oref.get("dyn") is not None:
                            oref["x"] -= nx_ * ov * 0.50
                            oref["y"] -= ny_ * ov * 0.50
                            oref["dyn"].x, oref["dyn"].y = oref["x"], oref["y"]
                            oref["root"].setPos(oref["x"], oref["y"], oref["z"])
                        dv_ = v.get("dyn")
                        od_ = oref.get("dyn") if oref is not None else None
                        if dv_ is not None:
                            vrn = (dv_.vx - (od_.vx if od_ is not None else 0.0)) * nx_ + (dv_.vy - (od_.vy if od_ is not None else 0.0)) * ny_
                            if vrn < -0.15:
                                m1 = self._car_mass(v)
                                m2 = self._car_mass(oref) if od_ is not None else 1.0e6
                                j = -(1.0 + 0.24) * vrn / (1.0 / m1 + 1.0 / m2)
                                dv_.vx += j * nx_ / m1
                                dv_.vy += j * ny_ / m1
                                dv_.yawrate = max(-3.5, min(3.5, dv_.yawrate + ((px - v["x"]) * ny_ - (py - v["y"]) * nx_) * j / (m1 * 3.2)))
                                if od_ is not None:
                                    od_.vx -= j * nx_ / m2
                                    od_.vy -= j * ny_ / m2
                                    od_.yawrate = max(-3.5, min(3.5, od_.yawrate - ((cx - oref["x"]) * ny_ - (cy - oref["y"]) * nx_) * j / (m2 * 3.2)))
                                    oref["coast"] = True
                                if -vrn > 2.5:
                                    self._car_hit_fx(v, -vrn, oref if od_ is not None else None)
        m = math.hypot(tx, ty)
        return ((tx / m, ty / m), cpx / cnt, cpy / cnt) if (m > 1e-6 and cnt > 0) else None

    def _car_mass(self, v):
        spec = v.get("spec") if v is not None else None
        m = spec.get("mass") if isinstance(spec, dict) else None
        return float(m) if m else 1450.0

    def _car_hit_fx(self, v, imp, other=None):
        dmg = max(0.0, imp - 2.5) * 2.2
        for w, k in ((v, 1.0), (other, 0.8)):
            if w is not None and w.get("hp") is not None and not w.get("wrecked"):
                w["hp"] = max(0.0, w["hp"] - dmg * k)
        if v is getattr(self, "driving", None):
            self.cam_ctl.impact(min(1.0, 0.25 + imp * 0.04))
            snd = self.sfx.get("crash_heavy_v1.wav" if imp > 11.0 else "crash_light_v1.wav") or self.sfx.get("crash_hit.wav")
            if snd:
                snd.setVolume(min(0.9, 0.3 + imp * 0.035))
                snd.play()

    def _ny_extra_road(self, x, y):
        for (x0, x1, y0, y1) in getattr(self, "_ny_roads", ()):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return True
        return False

    def _surface_props(self, x, y):
        on_bridge_lane = (BR_X1 <= x <= BR_X0) and ((-23.0 <= y <= -12.1) or (-8.9 <= y <= 2.0))
        if on_bridge_lane or -20.0 <= y < -1.0 or (x <= BR_X1 and (131.0 <= y <= 149.0 or -169.0 <= y <= -151.0 or -1319.0 <= x <= -1301.0 or -1591.0 <= x <= -1569.0 or -1859.0 <= x <= -1841.0 or self._ny_extra_road(x, y))):
            return 1.0, 0.0, 0.0, "asphalt"
        if (-1.0 <= y <= 5.0) or (-26.5 <= y < -20.0):
            return 0.90, 0.16, 0.008, "sidewalk"
        if y > 5.0 and -HX <= x <= HX:
            return 0.62, 1.35, 0.025, "sand"
        return 0.72, 0.95, 0.030, "dirt"

    def _car_step_world(self, v, dyn, sdt):
        lo_x, hi_x = WORLD_MIN_X + 2, WORLD_MAX_X - 2
        if dyn.x < lo_x:
            dyn.x, dyn.vx = lo_x, max(dyn.vx, 0.0)
        elif dyn.x > hi_x:
            dyn.x, dyn.vx = hi_x, min(dyn.vx, 0.0)
        if dyn.x <= BR_X1:
            y_lo, y_hi = -248.0, 208.0
        elif dyn.x > HX:
            y_lo, y_hi = -57.5, 19.0
        elif dyn.x < -HX:
            y_lo, y_hi = -25.0, 20.0
        else:
            y_lo, y_hi = -27.5, 28.5
        if dyn.y < y_lo:
            dyn.y, dyn.vy = y_lo, max(dyn.vy, 0.0)
        elif dyn.y > y_hi:
            dyn.y, dyn.vy = y_hi, min(dyn.vy, 0.0)
        v["x"], v["y"], v["h"] = dyn.x, dyn.y, dyn.yaw + v["theta"]
        fx, fy = dyn.fwd()
        zc = self.ground_z(v["y"], v["x"])
        zf = self.ground_z(v["y"] + fy * 1.35, v["x"] + fx * 1.35)
        zr = self.ground_z(v["y"] - fy * 1.35, v["x"] - fx * 1.35)
        zl = self.ground_z(v["y"] + fx * 0.85, v["x"] - fy * 0.85)
        zr_s = self.ground_z(v["y"] - fx * 0.85, v["x"] + fy * 0.85)
        cz = max(zc, 0.5 * (zf + zr), 0.25 * (zf + zr + zl + zr_s)) + 0.015
        v["terr_p"], v["terr_r"] = math.degrees(math.atan2(zf - zr, 2.7)), math.degrees(math.atan2(zl - zr_s, 1.7))
        _, _, bump_amp, surf_name = self._surface_props(v["x"], v["y"])
        v["surf_name"], v["surf_bump"] = surf_name, bump_amp

        # تثبيت الإطارات على المنحدرات بدون ارتداد، والقفز بالجاذبية فقط عند السقوط من حافة حقيقية
        vz_c = v.get("vz_car", 0.0)
        if cz >= v["z"] - 0.14:
            if v["z"] < cz - 0.04:
                dyn.susp_v += (v["z"] - cz) * 18.0
            v["z"] = v["z"] + (cz - v["z"]) * (1.0 - math.exp(-42.0 * sdt))
            vz_c = 0.0
        else:
            vz_c -= 18.0 * sdt
            v["z"] += vz_c * sdt
            if v["z"] <= cz:
                dyn.susp_v += vz_c * 0.65
                v["z"] = cz
                vz_c = 0.0
        v["vz_car"] = vz_c

        bump_kick = math.sin(v["x"] * 2.1 + v["y"] * 1.7) * bump_amp * min(1.0, abs(dyn.vf) / 14.0)
        dyn.susp_v += (-130.0 * dyn.susp_z - 16.0 * dyn.susp_v + bump_kick * 10.0) * sdt
        dyn.susp_z = max(-0.04, min(0.06, dyn.susp_z + dyn.susp_v * sdt))

        hit = self._car_collide(v, cz)
        tr_imp = self._car_collide_traffic(v)
        self._car_hit_npcs(v)
        impact = tr_imp
        if hit is not None:
            n, cpx, cpy = hit
            dyn.x, dyn.y = v["x"], v["y"]
            vn = dyn.vx * n[0] + dyn.vy * n[1]
            if vn < 0.0:
                impact = max(impact, -vn)
                tx_n, ty_n = -n[1], n[0]
                vt = (dyn.vx * tx_n + dyn.vy * ty_n) * 0.95
                vn_out = 0.14 * (-vn)
                dyn.vx = vn_out * n[0] + vt * tx_n
                dyn.vy = vn_out * n[1] + vt * ty_n
                torque = ((cpx - v["x"]) * n[1] - (cpy - v["y"]) * n[0]) * min((-vn) * 0.075, 1.4)
                dyn.yawrate = max(-2.6, min(2.6, dyn.yawrate * 0.78 + torque))
        return impact

    def _steer_wheels(self, v, steer_rad):
        if not CAR_VISUAL_STEER:
            return
        deg = math.degrees(steer_rad)
        for w in v.get("wheels") or ():
            if w.get("front") and w.get("steerable"):
                w["np"].setH(w.get("base_h", 0.0) + deg)

    def _car_visuals(self, v, dyn, dt):
        kk = 1.0 - math.exp(-8.0 * max(dt, 0.0))
        v["pitch"] += (max(-9.0, min(9.0, dyn.ax * 0.26 + v.get("terr_p", 0.0))) - v["pitch"]) * kk
        v["roll"] += (max(-13.0, min(13.0, dyn.al * 0.56 * CAR_ROLL_SIGN + v.get("terr_r", 0.0))) - v["roll"]) * kk
        v["root"].setPos(v["x"], v["y"], v["z"] + getattr(dyn, "susp_z", 0.0) * 0.45)
        v["root"].setHpr(dyn.yaw, v["pitch"], v["roll"])
        hp_r = max(0.0, min(1.0, v["hp"] / max(v.get("max_hp", 100.0), 1.0)))
        if abs(v.get("_vis_hp_r", 1.0) - hp_r) > 0.07 and v.get("node") is not None:
            v["_vis_hp_r"] = hp_r
            base_sc = 0.86 if v["fname"].endswith(".bam") else 0.92
            sc = base_sc * (0.55 + 0.45 * (hp_r / 0.65) if hp_r < 0.65 else 1.0)
            v["node"].setColorScale(sc, sc * (0.94 if hp_r < 0.65 else 1.0), sc * (0.90 if hp_r < 0.65 else 1.0), 1.0)
        self._steer_wheels(v, dyn.steer_angle())
        self._spin_wheels(v, getattr(dyn, "wheel_spin_v", dyn.vf), dt)

    def _park_car(self, v):
        dyn = v["dyn"]
        dyn.stop()
        dyn.steer = dyn.throttle = 0.0
        v["coast"] = False
        v["pitch"] = v["roll"] = 0.0
        v["root"].setPos(v["x"], v["y"], v["z"])
        v["root"].setHpr(dyn.yaw, 0.0, 0.0)
        self._steer_wheels(v, 0.0)
        try:
            _mn, _mx = v["node"].getTightBounds(self.render)
            if _mn is not None and _mx is not None:
                v["solid"] = (_mn.getX(), _mx.getX(), _mn.getY(), _mx.getY(), _mn.getZ(), _mx.getZ(), (_mn.getX() + _mx.getX()) * 0.5, (_mn.getY() + _mx.getY()) * 0.5)
                self.solids.append(v["solid"])
                self._rebuild_solid_bins()
        except Exception:
            pass

    def _coast_car(self, v, dt):
        dyn, sdt = v["dyn"], dt / 2.0
        for _ in range(2):
            dyn.step(0.0, 0.0, False, sdt, park=True)
            self._car_step_world(v, dyn, sdt)
        self._car_visuals(v, dyn, dt)
        if abs(dyn.vf) < 0.15 and abs(dyn.vl) < 0.15:
            self._park_car(v)

    def _drive(self, dt):
        v = self.driving
        dyn, spec = v["dyn"], v.get("spec", CAR_SPECS["proc_roadster.proc"])
        thr, steer, hand = self.keys["up"] - self.keys["down"], self.keys["left"] - self.keys["right"], bool(self.keys["handbrake"])
        if self._crash_cd > 0.0:
            self._crash_cd -= dt
        nitro = bool(self.keys["run"] and thr > 0 and v["nitro"] > 1.0 and not v.get("wrecked"))
        self._nitro_on = nitro
        if nitro:
            v["nitro"] = max(0.0, v["nitro"] - 22.0 * dt)
        wrecked = bool(v.get("wrecked", False))
        speed_mult = 0.0 if wrecked else (0.76 if v["hp"] < v["max_hp"] * 0.35 else 1.0)
        fixed_dt = 1.0 / getattr(self, "physics_hz", 120)
        self._phys_acc = min(getattr(self, "_phys_acc", 0.0) + dt, fixed_dt * 8.0)
        impact = 0.0
        while self._phys_acc >= fixed_dt:
            g_mult, d_extra, _, _ = self._surface_props(dyn.x, dyn.y)
            dyn.step(0.0 if wrecked else thr, steer, hand, fixed_dt, park=wrecked, nitro=nitro, speed_mult=speed_mult, limp=False, grip_mult=g_mult, drag_extra=d_extra)
            impact = max(impact, self._car_step_world(v, dyn, fixed_dt))
            self._phys_acc -= fixed_dt
        self._emit_skid(v, dyn)
        if dyn.gear > getattr(self, "_prev_gear", 0) and thr > 0 and self.sfx.get("shift_bov_v2.wav"):
            self.sfx["shift_bov_v2.wav"].setVolume(0.85 if spec["tier"] >= 2 else 0.45)
            self.sfx["shift_bov_v2.wav"].play()
        self._prev_gear = dyn.gear
        if impact > 2.5:
            self.cam_ctl.impact(min(impact / 13.0, 1.0))
            fx_i, fy_i = dyn.fwd()
            for _ in range(6):
                self._emit_vfx(v["x"] + fx_i * 1.6, v["y"] + fy_i * 1.6, v["z"] + 0.55, random.uniform(-6, 6), random.uniform(-6, 6), random.uniform(2.5, 6.5), 0.22, 0.05, (1.0, 0.72, 0.15, 0.95), life=0.35, grav=-14.0)
            if self._crash_cd <= 0.0:
                self._crash_cd = 0.55
                v["hp"] = max(0.0, v["hp"] - (impact - 2.5) * 2.8)
                _cr = self.sfx.get("crash_heavy_v1.wav" if impact > 11.0 else "crash_light_v1.wav") or self.sfx.get("crash_hit.wav")
                if _cr is not None:
                    _cr.setVolume(min(0.90, 0.28 + impact * 0.035))
                    _cr.play()
                if self._drift_pts > 40.0:
                    self._drift_pts, self._drift_cool = 0.0, 1.0
                    if self.drift_text is not None:
                        self.drift_text.setText("DRIFT LOST!")
                if v["hp"] <= 0.0 and not v.get("wrecked"):
                    v["wrecked"] = True
                    dyn.stop()
                    self._flash_money("CAR WRECKED! EXIT & ENTER ANOTHER", (1.0, 0.3, 0.3, 1), 2.5)

        slip = abs(dyn.vl)
        hand_slide = bool(hand and abs(dyn.vf) > 3.5 and (abs(steer) > 0.15 or slip > 0.8))
        drifting_now = (not v.get("wrecked")) and (hand_slide or (slip > 1.45 and abs(dyn.vf) > 5.0))
        if drifting_now:
            self._drift_pts += (max(slip, 1.4) * abs(dyn.vf) * 1.4) * dt
            self._drift_cool = 1.15
            v["nitro"] = min(100.0, v["nitro"] + 7.5 * dt)
            if self.drift_text is not None:
                self.drift_text.setText("DRIFT  +%d" % int(self._drift_pts))
        elif self._drift_cool > 0.0:
            self._drift_cool -= dt
            if self._drift_cool <= 0.0:
                if self._drift_pts >= 80.0:
                    self.add_money(int(self._drift_pts / 35.0), "DRIFT BONUS")
                    self.add_rep(max(1, int(self._drift_pts / 120.0)))
                self._drift_pts = 0.0
                if self.drift_text is not None:
                    self.drift_text.setText("")

        self._car_visuals(v, dyn, dt)
        self.x, self.y = v["x"], v["y"]
        self.car_speed, self.car_rpm, self.car_thr, self.car_shifting, self.car_drifting = dyn.vf, dyn.rpm, abs(thr), (dyn.shift_t > 0.0), drifting_now

        if getattr(self, "_bar_hp", None) is not None:
            hp_r = max(0.02, v["hp"] / v["max_hp"])
            self._bar_hp.setSx(hp_r)
            self._bar_hp.setColor((0.25, 0.88, 0.35, 1) if hp_r > 0.4 else (0.95, 0.25, 0.20, 1))
            self._bar_nitro.setSx(max(0.02, v["nitro"] / 100.0))
            if getattr(self, "_bar_rpm", None) is not None:
                r_r = max(0.05, dyn.rpm)
                self._bar_rpm.setSx(r_r)
                self._bar_rpm.setColor(((1.0, 0.18, 0.15, 1) if int(self.time * 16) % 2 == 0 else (1.0, 0.85, 0.2, 1)) if r_r > 0.86 else ((1.0, 0.80, 0.15, 1) if r_r > 0.65 else (0.25, 0.92, 0.45, 1)))
        if getattr(self, "car_text", None) is not None:
            gear = "R" if dyn.vf < -0.5 else str(dyn.gear + 1)
            self.car_text.setText("%d km/h | G%s | SHIFT Nitro | ENTER Exit" % (int(abs(dyn.vf) * 3.6), gear))
        self._update_speed_fx(dyn.vf, nitro, v)
        self._update_car_vfx(dt, v, thr, hand, drifting_now, getattr(dyn, "burnout", False))

    def _heli_floor(self, v):
        floor = self.ground_z(v["y"], v["x"]) if v["y"] <= 30.0 else 0.0
        cand = self._solid_bins.get(int(math.floor(v["x"] / 25.0)), ()) if self._solid_bins else self.solids
        for (x0, x1, y0, y1, z0, z1, _cx, _cy) in cand:
            if x0 - 0.5 < v["x"] < x1 + 0.5 and y0 - 0.5 < v["y"] < y1 + 0.5 and z1 > floor:
                floor = z1
        return floor

    def _fly(self, dt):
        v = self.driving
        thr, steer = self.keys["up"] - self.keys["down"], self.keys["left"] - self.keys["right"]
        target_vs = 6.5 if self.keys["handbrake"] else (-5.5 if (self.keys["descend"] or self.keys["jump"]) else 0.0)
        if target_vs > 0.0 and v.get("rpm", 1.0) < 0.85:
            target_vs = 0.0
        v["flyvs"] += (target_vs - v["flyvs"]) * min(1.0, 2.6 * dt)
        floor = self._heli_floor(v)
        if v["flyz"] - floor < 1.5 and v["flyvs"] < -2.5:
            v["flyvs"] = -2.5
        v["flyz"] += v["flyvs"] * dt
        v["flyfs"] += ((thr * 27.0 if thr >= 0 else thr * 11.0) - v["flyfs"]) * min(1.0, (1.5 if thr else 0.55) * dt)
        v["h"] = (v["h"] + steer * 52.0 * dt) % 360.0
        fx, fy = self._car_forward(v)
        v["x"], v["y"] = min(max(v["x"] + fx * v["flyfs"] * dt, -HX - 250.0), HX + 250.0), min(max(v["y"] + fy * v["flyfs"] * dt, -27.5), 125.0)
        v["flyz"] = max(floor, min(120.0, v["flyz"]))
        if v["flyz"] <= floor:
            v["flyvs"] = max(v["flyvs"], 0.0)
        landed = v["flyz"] <= floor + 0.02 and v["flyvs"] <= 0.0
        kk = min(1.0, 5.0 * dt)
        v["pitch"] += ((0.0 if landed else min(max(v["flyfs"] * 0.5, -15.0), 11.0)) - v["pitch"]) * kk
        v["roll"] += ((0.0 if landed else min(max(steer * 13.0, -15.0), 15.0)) - v["roll"]) * kk
        v["z"] = v["flyz"]
        v["node"].setPos(v["x"], v["y"], v["flyz"])
        v["node"].setHpr(v["h"], v["pitch"], v["roll"])
        self.x, self.y, self.car_speed = v["x"], v["y"], v["flyfs"]
        if getattr(self, "car_text", None) is not None:
            self.car_text.setText("%d km/h | ALT %d m | SPACE Up | C/CTRL Down | ENTER Exit" % (int(abs(v["flyfs"]) * 3.6), int(v["flyz"] - floor)))

    def _rotor_center(self, rnp, root):
        from panda3d.core import GeomVertexReader as _GVR
        sx = sy = sz = cnt = 0.0
        for gnp in rnp.findAllMatches("**/+GeomNode"):
            mat, gn = gnp.getMat(root), gnp.node()
            for gi in range(gn.getNumGeoms()):
                rdr = _GVR(gn.getGeom(gi).getVertexData(), "vertex")
                while not rdr.isAtEnd():
                    p = mat.xformPoint(rdr.getData3())
                    sx, sy, sz, cnt = sx + p.x, sy + p.y, sz + p.z, cnt + 1
        if cnt > 0:
            return sx / cnt, sy / cnt, sz / cnt
        mn, mx = rnp.getTightBounds(root)
        return (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5, (mn.z + mx.z) * 0.5

    def update_vehicles(self, dt=0.016):
        for v in getattr(self, "vehicles", []):
            if v["fname"] == "helicopter.bam":
                if "rpm" not in v:
                    v["rpm"], v["rang"], rotors, seen = 0.0, 0.0, [], set()
                    for np_r in v["node"].findAllMatches("**"):
                        if any(anc in seen for anc in np_r.getAncestors()):
                            continue
                        if any(k in np_r.getName().lower() for k in ("rotor", "blade", "prop")):
                            seen.add(np_r)
                            mn, mx = np_r.getTightBounds(v["node"])
                            if mn is None or mx is None:
                                continue
                            dx, dy, dz = mx.x - mn.x, mx.y - mn.y, mx.z - mn.z
                            axis = "h" if dz < min(dx, dy) * 0.6 else ("p" if dx < dy else "r")
                            if np_r.getPos(v["node"]).length() > 0.15:
                                rotors.append((np_r, axis, 1.0 if axis == "h" else 3.0, np_r.getH(), np_r.getP(), np_r.getR()))
                            else:
                                cx, cy, cz = self._rotor_center(np_r, v["node"])
                                piv = v["node"].attachNewNode("heli_piv_" + np_r.getName())
                                piv.setPos(cx, cy, cz)
                                np_r.wrtReparentTo(piv)
                                rotors.append((piv, axis, 1.0 if axis == "h" else 3.0, 0.0, 0.0, 0.0))
                    v["rotors"] = rotors
                _tgt = 1.0 if self.driving is v else 0.0
                _rate = 0.45 if _tgt > v["rpm"] else 0.16
                v["rpm"] += min(max(_tgt - v["rpm"], -_rate * dt), _rate * dt)
                v["rang"] = (v["rang"] + v["rpm"] * 1500.0 * dt) % 360.0
                for piv, ax, mult, h0, p0, r0 in v["rotors"]:
                    ang = v["rang"] * mult
                    if ax == "h":
                        piv.setH(h0 + ang)
                    elif ax == "p":
                        piv.setP(p0 + ang)
                    else:
                        piv.setR(r0 + ang)
            if v.get("coast") and v is not self.driving:
                self._coast_car(v, dt)
            far = (v["x"] - self.x) ** 2 + (v["y"] - self.y) ** 2 > 150.0 ** 2
            if far and not v["hidden"]:
                v["hidden"] = True
                v["root"].hide()
            elif not far and v["hidden"]:
                v["hidden"] = False
                v["root"].show()

    def _fix_model_tex(self, np_):
        try:
            for _t in np_.findAllTextures():
                _t.setMinfilter(Texture.FTLinear)
                _t.setMagfilter(Texture.FTLinear)
            for _m in np_.findAllMaterials():
                if hasattr(_m, "setMetallic"):
                    _m.setMetallic(0.0)
                if hasattr(_m, "setRoughness"):
                    _m.setRoughness(0.85)
        except Exception:
            pass

    def build_traffic(self):
        self.traffic, files = [], ["rx7.bam", "challenger.bam", "proc_roadster.proc", "proc_supercar.proc"]
        for i in range(TRAFFIC_COUNT):
            lane, fname, x0 = (0 if i % 2 == 0 else 1), files[i % len(files)], -490.0 + i * (984.0 / TRAFFIC_COUNT)
            try:
                node = self._load_vehicle_model(fname)
                if node is None:
                    continue
                root = NodePath("traffic_" + fname)
                root.reparentTo(self.render)
                node.reparentTo(root)
                d, ly = (-1.0 if lane == 0 else 1.0), (-5.8 if lane == 0 else -15.2)
                root.setH(90.0 if d > 0 else -90.0)
                root.setPos(x0, ly, 0.85)
                L_t, W_t = self._car_dims(fname)
                lnp = root.attachNewNode("t_lights")
                lnp.setLightOff()
                for sx in (-W_t * 0.28, W_t * 0.28):
                    hl_t = make_box(0.20, 0.02, 0.07, (1.0, 0.96, 0.80, 1.0))
                    hl_t.reparentTo(lnp); hl_t.setPos(sx, -(L_t * 0.468), 0.56)
                    tl_t = make_box(0.20, 0.02, 0.06, (0.95, 0.12, 0.10, 1.0))
                    tl_t.reparentTo(lnp); tl_t.setPos(sx, L_t * 0.468, 0.72)
                lnp.hide()
                self.traffic.append({
                    "node": node, "root": root, "x": x0, "y": ly, "dir": d, "lights_np": lnp,
                    "base": random.uniform(7.5, 13.5), "spd": 6.0, "fname": fname,
                    "gap_pref": random.uniform(8.0, 14.0), "bold": random.uniform(0.0, 1.0),
                    "lane": lane, "home_lane": lane, "lane_y": ly, "state": "drive",
                    "ot_cd": random.uniform(2.0, 8.0), "park_t": 0.0, "hp": 100.0, "max_hp": 100.0,
                    "crash_t": 0.0, "cvx": 0.0, "cvy": 0.0, "cvz": 0.0, "cz": 0.85,
                    "yaw": 90.0 if d > 0 else -90.0, "spin": 0.0, "roll": 0.0, "rvel": 0.0,
                    "pitch": 0.0, "pvel": 0.0, "smoke_cd": 0.0,
                    "wheels": self._setup_vehicle_wheels(node, fname, (0.0, -1.0)),
                })
            except Exception:
                pass
        print("traffic built:", len(self.traffic))

    def update_traffic(self, dt):
        LANE_Y, dt0 = {0: -5.8, 1: -15.2}, dt
        for c in getattr(self, "traffic", []):
            dt = dt0
            for k in ("ot_cd", "hit_cd", "nm_cd"):
                if c.get(k, 0.0) > 0.0:
                    c[k] -= dt
            if c["state"] == "crashed":
                c["crash_t"] -= dt
                c["x"], c["y"] = min(max(c["x"] + c["cvx"] * dt, WORLD_MIN_X + 2), WORLD_MAX_X - 2), min(max(c["y"] + c["cvy"] * dt, -26.0), 27.0)
                c["cvx"] *= max(0.0, 1.0 - 1.9 * dt)
                c["cvy"] *= max(0.0, 1.0 - 1.9 * dt)
                c["yaw"] = (c["yaw"] + c["spin"] * dt) % 360.0
                c["spin"] *= max(0.0, 1.0 - 2.4 * dt)
                c["roll"] = max(-22.0, min(22.0, c["roll"] + c["rvel"] * dt))
                c["pitch"] = max(-14.0, min(14.0, c["pitch"] + c["pvel"] * dt))
                c["rvel"] *= max(0.0, 1.0 - 4.0 * dt)
                c["pvel"] *= max(0.0, 1.0 - 4.0 * dt)
                c["cvz"] -= 18.0 * dt
                c["cz"] += c["cvz"] * dt
                gz = self.ground_z(c["y"], c["x"])
                if c["cz"] <= gz:
                    c["cz"] = gz
                    if c["cvz"] < -2.2:
                        c["cvz"], c["rvel"], c["pvel"] = -c["cvz"] * 0.32, c["rvel"] * 0.45, c["pvel"] * 0.45
                    else:
                        c["cvz"] = 0.0
                        c["rvel"] *= max(0.0, 1.0 - 5.0 * dt)
                        c["pvel"] *= max(0.0, 1.0 - 5.0 * dt)
                        c["roll"] += (round(c["roll"] / 90.0) * 90.0 - c["roll"]) * min(1.0, 4.0 * dt)
                        c["pitch"] += (0.0 - c["pitch"]) * min(1.0, 5.0 * dt)
                c["root"].setPos(c["x"], c["y"], c["cz"])
                c["root"].setHpr(c["yaw"], c["pitch"], c["roll"])
                c["smoke_cd"] = c.get("smoke_cd", 0.0) - dt
                if c["smoke_cd"] <= 0.0 and math.hypot(self.x - c["x"], self.y - c["y"]) < 55.0:
                    c["smoke_cd"] = 0.16
                    self._emit_vfx(c["x"], c["y"], c["cz"] + 0.9, random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), 2.2, 0.45, 0.95, (0.18, 0.18, 0.18, 0.55), life=1.0, grav=0.5)
                if c["crash_t"] <= 0.0:
                    c["state"], c["park_t"], c["hp"], c["cz"] = "parked", 2.5, 100.0, 0.85
                    c["roll"] = c["pitch"] = c["rvel"] = c["pvel"] = c["spin"] = c["cvx"] = c["cvy"] = c["cvz"] = 0.0
                    c["root"].setHpr(90.0 if c["dir"] > 0 else -90.0, 0.0, 0.0)
                    c["root"].hide()
                continue
            if c["state"] != "parked" and abs(c["x"] - self.x) > 90.0:
                c["_acc"] = c.get("_acc", 0.0) + dt0
                if c["_acc"] < 0.2 and WORLD_MIN_X < c["x"] < WORLD_MAX_X:
                    c["x"] += c["dir"] * c["spd"] * dt0
                    ly_f = c.get("lane_y", c["y"])
                    gz_f0 = self.ground_z(ly_f, c["x"])
                    sp_f = -math.degrees(math.atan2(self.ground_z(ly_f, c["x"] + c["dir"] * 1.8) - self.ground_z(ly_f, c["x"] - c["dir"] * 1.8), 3.6))
                    c["root"].setPos(c["x"], ly_f, gz_f0 + 0.02)
                    c["root"].setP(sp_f)
                    continue
                dt, c["_acc"] = c["_acc"], 0.0
            d, ly = c["dir"], c.get("lane_y", c["y"])
            if c["state"] == "parked":
                c["park_t"] -= dt
                if c["park_t"] <= 0.0:
                    sx = min(max(self.x - d * random.uniform(85.0, 125.0), -1820.0), 760.0)
                    if not any(o is not c and o["state"] != "parked" and abs(o["x"] - sx) < 34.0 and abs(o.get("lane_y", o["y"]) - LANE_Y[c["home_lane"]]) < 3.0 for o in self.traffic):
                        c["state"], c["lane"], c["x"], c["spd"] = "drive", c["home_lane"], sx, c["base"] * 0.7
                        ny_lane = random.choice(((-5.8, -15.2), (144.5, 135.5), (-155.5, -164.5)))[c["home_lane"]] if self.x <= BR_X1 else LANE_Y[c["home_lane"]]
                        c["lane_y"] = c["y"] = ly = ny_lane
                        c["roll"] = c["pitch"] = c["rvel"] = c["pvel"] = c["spin"] = c["cvx"] = c["cvy"] = c["cvz"] = 0.0
                        c["root"].setHpr(90.0 if d > 0 else -90.0, 0.0, 0.0)
                continue
            obs_gap = obs_spd = obs_x = None
            obs_oncoming = False
            for v in getattr(self, "vehicles", []):
                if not v.get("sunk") and abs(v["y"] - ly) < 2.5:
                    gap = (v["x"] - c["x"]) * d
                    if 0.0 < gap and (obs_gap is None or gap < obs_gap):
                        obs_gap, obs_spd, obs_x, obs_oncoming = gap, (abs(self.car_speed) if v is self.driving else 0.0), v["x"], False
            if self.driving is None and abs(self.y - ly) < 2.2:
                gap = (self.x - c["x"]) * d
                if 0.0 < gap and (obs_gap is None or gap < obs_gap):
                    obs_gap, obs_spd, obs_x, obs_oncoming = gap, 0.0, self.x, False
            for o in self.traffic:
                if o is c or o["state"] == "parked":
                    continue
                oy_o = o["y"] if o["state"] == "crashed" else o.get("lane_y", o["y"])
                if abs(oy_o - ly) < 2.8:
                    gap = (o["x"] - c["x"]) * d
                    if 0.0 < gap and (obs_gap is None or gap < obs_gap):
                        obs_gap, obs_spd, obs_x, obs_oncoming = gap, (0.0 if o["state"] == "crashed" else o["spd"]), o["x"], (False if o["state"] == "crashed" else (o["dir"] != d))
            want, hard_stop = c["base"] * (1.12 if c["state"] == "pass" else 1.0), False
            if obs_oncoming and obs_gap is not None:
                want, hard_stop = (0.0 if obs_gap < 11.0 else min(want, 3.0)), obs_gap < 11.0
            elif obs_gap is not None:
                if obs_gap < 7.2:
                    want, hard_stop = 0.0, True
                elif obs_gap < 38.0:
                    want = min(want, obs_spd + max(0.0, min(1.0, (obs_gap - 7.2) / max(3.0, c["gap_pref"] + c["spd"] * 0.85))) * (want - obs_spd))
            other = 1 - c["home_lane"]
            if c["state"] == "drive" and obs_gap is not None and c["ot_cd"] <= 0.0 and (obs_spd < c["base"] - 2.5 or obs_spd < 1.0) and obs_gap < 24.0 and (c["bold"] > 0.25 or obs_spd < 1.0) and not (-1315.0 <= c["x"] <= -515.0):
                if not any(o is not c and o["state"] != "parked" and abs(o.get("lane_y", o["y"]) - LANE_Y[other]) < 2.6 and -18.0 < (o["x"] - c["x"]) * d < 65.0 for o in self.traffic):
                    c["state"], c["ot_x"], c["lc_from"], c["lc_to"], c["lc_t"] = "out", obs_x, ly, LANE_Y[other], 0.0
            if c["state"] in ("out", "pass"):
                danger = any(o is not c and o["state"] != "parked" and abs(o.get("lane_y", o["y"]) - LANE_Y[other]) < 2.6 and 0.0 < (o["x"] - c["x"]) * d < 38.0 and o["dir"] != d for o in self.traffic)
                passed = c.get("ot_x") is None or (c["ot_x"] - c["x"]) * d < -12.0
                if c["state"] == "out" and abs(ly - LANE_Y[other]) < 0.3:
                    c["state"] = "pass"
                if (danger and not passed) or (c["state"] == "pass" and passed):
                    c["state"], c["lc_from"], c["lc_to"], c["lc_t"] = "back", ly, LANE_Y[c["home_lane"]], 0.0
            if c["state"] == "back" and abs(ly - LANE_Y[c["home_lane"]]) < 0.3:
                c["state"], c["ot_cd"] = "drive", 9.0
            lat_v = 0.0
            if c.get("lc_t") is not None and c["state"] in ("out", "pass", "back"):
                c["lc_t"] += dt
                u = min(1.0, c["lc_t"] / 3.4)
                ly = c["lc_from"] + (c["lc_to"] - c["lc_from"]) * (u * u * (3.0 - 2.0 * u))
                lat_v = (c["lc_to"] - c["lc_from"]) * (6.0 * u * (1.0 - u)) / 3.4
                if u >= 1.0:
                    c["lc_t"], ly = None, c["lc_to"]
            c["lane_y"] = c["y"] = ly
            acc = (16.0 if hard_stop else 4.5) if want < c["spd"] else (2.0 + c["bold"] * 1.4)
            c["spd"] += max(-acc * dt, min(acc * dt, want - c["spd"]))
            if not obs_oncoming and obs_gap is not None and obs_gap < 5.8:
                c["spd"] = 0.0
            c["x"] += d * c["spd"] * dt
            if c["x"] > 780.0 or c["x"] < -1840.0 or (abs(c["x"] - self.x) > 150.0 and self.y > -45.0):
                sx = min(max(self.x - d * random.uniform(95.0, 125.0), -1820.0), 760.0)
                if any(o is not c and o["state"] != "parked" and abs(o["x"] - sx) < 34.0 and abs(o.get("lane_y", o["y"]) - LANE_Y[c["home_lane"]]) < 3.0 for o in self.traffic) or any(abs(ov["x"] - sx) < 10.0 and abs(ov["y"] - LANE_Y[c["home_lane"]]) < 3.5 for ov in self.vehicles):
                    c["state"], c["park_t"] = "parked", 2.0
                    c["root"].hide()
                    continue
                c["x"], c["state"], c["lc_t"], c["spd"] = sx, "drive", None, c["base"] * 0.85
                c["lane_y"] = c["y"] = ly = LANE_Y[c["home_lane"]]
            gz_c = self.ground_z(ly, c["x"])
            gz_f = self.ground_z(ly, c["x"] + d * 1.8)
            gz_b = self.ground_z(ly, c["x"] - d * 1.8)
            slope_p = -math.degrees(math.atan2(gz_f - gz_b, 3.6))
            c["root"].setPos(c["x"], ly, max(gz_c, 0.5 * (gz_f + gz_b)) + 0.02)
            steer_rad = math.atan2(lat_v * d, max(c["spd"], 3.5))
            want_h = (90.0 if d > 0 else -90.0) + max(-26.0, min(26.0, math.degrees(steer_rad)))
            cur_h = c["root"].getH()
            new_h = cur_h + ((want_h - cur_h + 180.0) % 360.0 - 180.0) * min(1.0, 10.0 * dt)
            c["root"].setHpr(new_h, slope_p, 0.0)
            if c["wheels"]:
                self._steer_wheels(c, max(-0.45, min(0.45, steer_rad * 0.65)))
                self._spin_wheels(c, math.hypot(c["spd"], lat_v), dt)
            far = math.hypot(self.x - c["x"], self.y - ly) > 140.0
            c["root"].hide() if far else c["root"].show()
            if c.get("lights_np") is not None and not far:
                c["lights_np"].show() if (self.hour >= 17.2 or self.hour < 6.5) else c["lights_np"].hide()
            if self.driving is not None and self.driving.get("dyn") is not None:
                dv = self.driving
                if abs(dv["x"] - c["x"]) < 4.5 and abs(dv["y"] - ly) < 2.9 and abs(dv["dyn"].vf) > 34.0 and c.get("nm_cd", 0.0) <= 0.0 and c.get("hit_cd", 0.0) <= 0.0:
                    c["nm_cd"] = 4.5
                    self.add_money(20, "NEAR MISS!")
                    self.add_rep(1)
            if self.driving is None and not self.is_swimming and c["spd"] > 3.0 and abs(self.x - c["x"]) < 2.3 and abs(self.y - ly) < 1.7:
                self.kb_x, self.kb_y = d * 8.0, 0.0
                self.cam_ctl.impact(0.65)
                self._flash_money("HIT BY A CAR!", (1.0, 0.4, 0.35, 1), 1.6)
                c["spd"] *= 0.3

    def _push_player_from_traffic(self):
        if self.driving is None and not self.is_swimming:
            self._collide_traffic_circles()

    def _on_e(self):
        self.toggle_car()

    def _update_prompt(self):
        if getattr(self, "prompt_text", None) is not None and self._prompt_cur != "":
            self._prompt_cur = ""
            self.prompt_text.setText("")

    def _face_nearest_enemy(self, max_dist=3.2):
        _hr = math.radians(self.heading)
        fx, fy = -math.sin(_hr), math.cos(_hr)
        best, bd = None, max_dist
        for n in getattr(self, "npcs", ()):
            if n["hp"] <= 0.0 or n["down_t"] > 0.0:
                continue
            dx, dy = n["x"] - self.x, n["y"] - self.y
            d = math.hypot(dx, dy)
            if d < bd and (dx * fx + dy * fy) / max(0.01, d) > -0.25:
                bd, best = d, n
        if best is not None:
            self.heading = math.degrees(math.atan2(-(best["x"] - self.x), best["y"] - self.y))

    def _play_sfx_var(self, names, vol=0.8, rate_jitter=0.08):
        nm = random.choice(names) if isinstance(names, (tuple, list)) else names
        s = self.sfx.get(nm)
        if s is not None:
            s.setVolume(vol)
            if rate_jitter > 0.0:
                s.setPlayRate(1.0 + random.uniform(-rate_jitter, rate_jitter))
            s.play()

    def _start_punch(self):
        self._face_nearest_enemy(3.4)
        heavy_sprint = bool(self.keys.get("run"))
        if getattr(self, "_counter_t", 0.0) > 0.0:
            self._counter_t = 0.0
            self._punch_kind = "hook"
            self._punch_alt = True
            self._atk_dur = 0.34
            self._atk_dmg_mul = 1.65
        elif heavy_sprint:
            self._punch_kind = "hook"
            self._punch_alt = True
            self._atk_dur = 0.36
            self._atk_dmg_mul = 1.35
            self._combo_step = 3
        else:
            step = self._combo_step % 4
            self._combo_step = (step + 1) % 4
            self._punch_alt = (step != 0)
            self._punch_kind = ("jab", "cross", "hook", "uppercut")[step]
            self._atk_dur = (0.24, 0.28, 0.33, 0.38)[step]
            self._atk_dmg_mul = 1.0
        self._punch_t = self._atk_dur
        self._punch_cd = 0.05
        self._kick_t = 0.0
        self._atk_hit_done = False
        self._atk_hit_ids = set()
        self._prev_strike_pos = None
        self._combo_window = 0.95
        self._combat_t = 2.6
        self._queued_atk = None
        _hr = math.radians(self.heading)
        lunge = {"jab": 1.6, "cross": 2.4, "hook": 2.8, "uppercut": 3.2}[self._punch_kind] * (1.2 if heavy_sprint else 1.0)
        self.kb_x, self.kb_y = -math.sin(_hr) * lunge, math.cos(_hr) * lunge
        self._play_sfx_var("swing_heavy.wav" if self._punch_kind in ("hook", "uppercut") else "swing_light.wav", 0.55)
        if self._punch_kind in ("hook", "uppercut") or random.random() < 0.45:
            self._play_sfx_var(("effort_1.wav", "effort_2.wav"), 0.42)

    def _start_kick(self):
        down_tgt = min((n for n in getattr(self, "npcs", ()) if n["down_t"] > 0.15 and n["hp"] > 0.0),
                       key=lambda n: math.hypot(n["x"] - self.x, n["y"] - self.y), default=None)
        if down_tgt is not None and math.hypot(down_tgt["x"] - self.x, down_tgt["y"] - self.y) < 1.85:
            self.heading = math.degrees(math.atan2(-(down_tgt["x"] - self.x), down_tgt["y"] - self.y))
            self._kick_kind = "stomp"
            self._atk_dur = 0.38
        else:
            self._face_nearest_enemy(3.6)
            if self.keys.get("run"):
                self._kick_kind = "push"
                self._atk_dur = 0.42
            else:
                kstep = getattr(self, "_kcombo_step", 0) % 3
                self._kcombo_step = (kstep + 1) % 3
                self._kick_kind = ("low", "roundhouse", "push")[kstep]
                self._atk_dur = (0.34, 0.42, 0.44)[kstep]
        self._kick_alt = not self._kick_alt
        self._kick_t = self._atk_dur
        self._kick_cd = 0.06
        self._punch_t = 0.0
        self._atk_hit_done = False
        self._atk_hit_ids = set()
        self._prev_strike_pos = None
        self._combo_window = 0.95
        self._combat_t = 2.6
        self._queued_atk = None
        _hr = math.radians(self.heading)
        lunge = 3.8 if self._kick_kind == "push" else 2.2
        self.kb_x, self.kb_y = -math.sin(_hr) * lunge, math.cos(_hr) * lunge
        self._play_sfx_var("swing_heavy.wav", 0.65)
        self._play_sfx_var(("effort_1.wav", "effort_2.wav"), 0.48)

    def player_punch(self):
        if not self.char or self.driving is not None or self.is_swimming or self.sitting or self.airborne or self._dead_t > 0.0:
            return
        if self._punch_t > 0.0 or self._kick_t > 0.0:
            dur = max(self._atk_dur, 0.1)
            prog = 1.0 - max(self._punch_t, self._kick_t) / dur
            if prog >= 0.15:
                self._queued_atk = "punch"
            return
        if self._punch_cd > 0.0:
            self._queued_atk = "punch"
            return
        if self._combo_window <= 0.0:
            self._combo_step = 0
        self._start_punch()

    def player_kick(self):
        if not self.char or self.driving is not None or self.is_swimming or self.sitting or self.airborne or self._dead_t > 0.0:
            return
        if self._punch_t > 0.0 or self._kick_t > 0.0:
            dur = max(self._atk_dur, 0.1)
            prog = 1.0 - max(self._punch_t, self._kick_t) / dur
            if prog >= 0.15:
                self._queued_atk = "kick"
            return
        if self._kick_cd > 0.0:
            self._queued_atk = "kick"
            return
        self._start_kick()

    def player_wave(self):
        if self.driving is not None:
            if "police" in self.driving["fname"]:
                self._player_siren = not getattr(self, "_player_siren", False)
                self._flash_money("SIREN ON" if self._player_siren else "SIREN OFF", (0.4, 0.75, 1.0, 1), 1.0)
            elif self._horn_cd <= 0.0 and self.sfx.get("car_horn.mp3"):
                self.sfx["car_horn.mp3"].setVolume(0.75)
                self.sfx["car_horn.mp3"].play()
                self._horn_stop_t, self._horn_cd = 0.85, 0.45
            return
        if self.char and not self.is_swimming and self._dead_t <= 0.0 and self._wave_t <= 0.0:
            self._wave_t = 1.6

    def player_roll(self):
        if not self.char or self.driving is not None or self.is_swimming or self.sitting or self.airborne or self._roll_t > 0.0 or self._dead_t > 0.0:
            return
        self._roll_t = 0.45
        _hr = math.radians(self.heading)
        self._roll_dx, self._roll_dy = -math.sin(_hr), math.cos(_hr)

    def _on_mouse1(self):
        if self.cam_ctl.locked:
            self.player_punch()
        else:
            self.cam_ctl.lock()

    def _set_mouse2(self, held):
        self._mouse2 = bool(held)

    def _set_block(self, held):
        if held and not getattr(self, "_blocking", False):
            self._block_start_t = getattr(self, "time", 0.0)
        self._blocking = bool(held)

    def set_outfit(self, idx):
        rig = getattr(self, "char_rig", None)
        if rig is None:
            return
        presets = (
            ("Leo Outfit", "leo"),
            ("Mafia Suit", {"_folder": "leo", "torso": "suit_torso.png", "legs": "suit_legs.png"}),
            ("Street Hoodie", {"_folder": "leo", "torso": "hoodie_torso.png"}),
        )
        self.outfit_idx = idx % len(presets)
        lbl, tset = presets[self.outfit_idx]
        self.apply_character_parts(rig["tex_parts"], tset)
        if getattr(self, "outfit_text", None) is not None:
            self.outfit_text.setText(lbl)

    def cycle_outfit(self):
        self.set_outfit(getattr(self, "outfit_idx", 0) + 1)

    def set_anim(self, want, rate=1.0):
        self.cur_anim = want

    # ---------- بناء سيارات السيدان والمجسمات الواقعية ----------
    def _weld_normals(self, grp):
        """تنعيم النورمالز على السطوح الملساء فقط مع الحفاظ على الحواف الحادة (أقواس العجلات والمصدات) بلا تموج."""
        from panda3d.core import GeomVertexReader as _GVR
        buckets, items = {}, []
        for gnp in grp.findAllMatches("**/sheet"):
            gn = gnp.node()
            for gi in range(gn.getNumGeoms()):
                vd = gn.modifyGeom(gi).modifyVertexData()
                vr, nr = _GVR(vd, "vertex"), _GVR(vd, "normal")
                v_list = []
                while not vr.isAtEnd():
                    v, n = vr.getData3(), nr.getData3()
                    ln = n.length() or 1.0
                    nu = (n.x / ln, n.y / ln, n.z / ln)
                    k = (int(round(v.x * 500.0)), int(round(v.y * 500.0)), int(round(v.z * 500.0)))
                    v_list.append((k, nu))
                    buckets.setdefault(k, []).append(nu)
                items.append((vd, v_list))
        for vd, v_list in items:
            nw = GeomVertexWriter(vd, "normal")
            for k, nu in v_list:
                ax = ay = az = 0.0
                for n2 in buckets[k]:
                    if nu[0] * n2[0] + nu[1] * n2[1] + nu[2] * n2[2] >= 0.45:
                        ax += n2[0]; ay += n2[1]; az += n2[2]
                ln = math.sqrt(ax * ax + ay * ay + az * az)
                if ln > 1e-8:
                    nw.setData3(ax / ln, ay / ln, az / ln)
                else:
                    nw.setData3(*nu)

    def _make_curved_sheet(self, grid_pts, color_fn, flip=False):
        rows, cols = len(grid_pts), len(grid_pts[0])
        verts, cols_l, tris = [], [], []
        for r in range(rows):
            for c in range(cols):
                p = grid_pts[r][c]
                verts.append(p)
                cols_l.append(color_fn(r, rows, c, cols, p[0], p[1], p[2]))
        for r in range(rows - 1):
            for c in range(cols - 1):
                a, b, ci, d = r * cols + c, r * cols + c + 1, (r + 1) * cols + c, (r + 1) * cols + c + 1
                if flip:
                    tris.extend(((a, b, ci), (b, d, ci)))
                else:
                    tris.extend(((a, ci, b), (b, ci, d)))
        norms = [[0.0, 0.0, 0.0] for _ in range(len(verts))]
        for i0, i1, i2 in tris:
            p0, p1, p2 = verts[i0], verts[i1], verts[i2]
            e1x, e1y, e1z = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            e2x, e2y, e2z = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = e1y * e2z - e1z * e2y, e1z * e2x - e1x * e2z, e1x * e2y - e1y * e2x
            for idx in (i0, i1, i2):
                norms[idx][0] += nx
                norms[idx][1] += ny
                norms[idx][2] += nz
        fmt = GeomVertexFormat.getV3n3c4()
        vd = GeomVertexData("mb_sheet", fmt, Geom.UHStatic)
        vw, nw, cw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color"))
        for p, n, col in zip(verts, norms, cols_l):
            ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
            vw.addData3(*p)
            nw.addData3(*(tuple(v / ln for v in n) if ln > 1e-8 else (0, 0, 1)))
            cw.addData4(*col)
        prim = GeomTriangles(Geom.UHStatic)
        for t in tris:
            prim.addVertices(*t)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        gn = GeomNode("sheet")
        gn.addGeom(geom)
        return NodePath(gn)

    def _make_tire_wheel(self, name, radius, width, rim_col, tire_col=(1.0, 1.0, 1.0, 1.0), spokes=5):
        from panda3d.core import Material
        w_root = NodePath(name)
        outer_s = 1.0 if "L" in name else -1.0
        n_rad, r_in, hw = 24, radius * 0.64, width * 0.5
        prof = [
            (-hw * 0.74, r_in), (-hw * 0.96, r_in + (radius - r_in) * 0.42),
            (-hw * 0.92, radius * 0.96), (-hw * 0.62, radius),
            ( hw * 0.62, radius), ( hw * 0.92, radius * 0.96),
            ( hw * 0.96, r_in + (radius - r_in) * 0.42), ( hw * 0.74, r_in),
        ]
        verts, cols, uvs, tris = [], [], [], []
        n_pr = len(prof)
        for i in range(n_rad + 1):
            ang = 2.0 * math.pi * (i % n_rad) / n_rad
            ca, sa = math.cos(ang), math.sin(ang)
            v_uv = (i / float(n_rad)) * 6.0
            for j, (xo, rr) in enumerate(prof):
                sh = 0.85 if j in (0, 7) else (1.0 if j in (3, 4) else 0.93)
                verts.append((xo, rr * ca, rr * sa))
                cols.append((tire_col[0] * sh, tire_col[1] * sh, tire_col[2] * sh, 1.0))
                uvs.append((j / float(n_pr - 1), v_uv))
        for i in range(n_rad):
            for j in range(n_pr):
                nj = (j + 1) % n_pr
                a, b, c, d = i * n_pr + j, i * n_pr + nj, (i + 1) * n_pr + j, (i + 1) * n_pr + nj
                tris.extend(((a, c, b), (b, c, d)))
        norms = [[0.0, 0.0, 0.0] for _ in range(len(verts))]
        for i0, i1, i2 in tris:
            p0, p1, p2 = verts[i0], verts[i1], verts[i2]
            e1x, e1y, e1z = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            e2x, e2y, e2z = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = e1y * e2z - e1z * e2y, e1z * e2x - e1x * e2z, e1x * e2y - e1y * e2x
            for idx in (i0, i1, i2):
                norms[idx][0] += nx
                norms[idx][1] += ny
                norms[idx][2] += nz
        fmt = GeomVertexFormat.getV3n3c4t2()
        vd = GeomVertexData("tire", fmt, Geom.UHStatic)
        vw, nw, cw, tw = (GeomVertexWriter(vd, k) for k in ("vertex", "normal", "color", "texcoord"))
        for p, n, c, uv in zip(verts, norms, cols, uvs):
            ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
            vw.addData3(*p)
            nw.addData3(*(tuple(v / ln for v in n) if ln > 1e-8 else (1, 0, 0)))
            cw.addData4(*c)
            tw.addData2(*uv)
        prim = GeomTriangles(Geom.UHStatic)
        for t in tris:
            prim.addVertices(*t)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        gn = GeomNode("tire")
        gn.addGeom(geom)
        tire_np = w_root.attachNewNode(gn)
        tire_np.setTexture(self._get_tire_tread_tex())
        t_mat = Material("tire_mat")
        t_mat.setSpecular((0.14, 0.14, 0.16, 1.0))
        t_mat.setShininess(10.0)
        tire_np.setMaterial(t_mat, 1)

        rim_grp = w_root.attachNewNode("rim_grp")
        rim_grid = []
        for i in range(n_rad + 1):
            ang = 2.0 * math.pi * (i % n_rad) / n_rad
            ca, sa = math.cos(ang), math.sin(ang)
            rim_grid.append([
                (outer_s * hw * 0.78, r_in * 1.03 * ca, r_in * 1.03 * sa),
                (outer_s * hw * 0.62, r_in * 0.90 * ca, r_in * 0.90 * sa),
                (outer_s * hw * 0.24, r_in * 0.82 * ca, r_in * 0.82 * sa),
            ])
        self._make_curved_sheet(rim_grid, lambda *a: rim_col, flip=(outer_s < 0)).reparentTo(rim_grp)

        disc = make_cylinder(r_in * 0.74, 0.035, (0.34, 0.36, 0.40, 1.0), 16)
        disc.setR(90.0 * outer_s)
        disc.setX(-0.02 * outer_s)
        disc.reparentTo(rim_grp)

        caliper = make_ellipsoid(0.026, 0.045, 0.068, (0.72, 0.14, 0.12, 1.0), segs=10, rings=6)
        caliper.setPos(0.01 * outer_s, -r_in * 0.56, 0.02)
        caliper.reparentTo(rim_grp)

        hub = make_cylinder(r_in * 0.22, hw * 0.28, rim_col, 12)
        hub.setR(90.0 * outer_s)
        hub.setX(hw * 0.26 * outer_s)
        hub.reparentTo(rim_grp)

        for k in range(spokes):
            ang = 2.0 * math.pi * k / spokes
            ca, sa = math.cos(ang), math.sin(ang)
            sp = self._make_curved_sheet([
                [(outer_s * hw * 0.44, r_in * 0.16 * ca - 0.014 * sa, r_in * 0.16 * sa + 0.014 * ca),
                 (outer_s * hw * 0.44, r_in * 0.16 * ca + 0.014 * sa, r_in * 0.16 * sa - 0.014 * ca)],
                [(outer_s * hw * 0.58, r_in * 0.86 * ca - 0.011 * sa, r_in * 0.86 * sa + 0.011 * ca),
                 (outer_s * hw * 0.58, r_in * 0.86 * ca + 0.011 * sa, r_in * 0.86 * sa - 0.011 * ca)],
            ], lambda *a: rim_col, flip=(outer_s < 0))
            sp.setTwoSided(True)
            sp.reparentTo(rim_grp)

        r_mat = Material("rim_mat")
        r_mat.setSpecular((0.78, 0.80, 0.84, 1.0))
        r_mat.setShininess(70.0)
        rim_grp.setMaterial(r_mat, 1)
        return w_root

    def _build_sedan_model(self, name, L, W, H, WB, wr, ww, body_c, rim_c, is_police=False, is_sport=False):
        from panda3d.core import Material
        root = NodePath(name)
        paint_grp = root.attachNewNode("mb_paint")
        glass_grp = root.attachNewNode("mb_glass")
        trim_grp = root.attachNewNode("mb_trim")
        inter_grp = root.attachNewNode("mb_interior")

        hl, hw = L * 0.5, W * 0.5
        yf, yr = -WB * 0.5, WB * 0.5
        ar = wr + 0.078
        half_tr = hw - ww * 0.52 - 0.02
        dark_c = (0.11, 0.12, 0.14, 1.0)
        glass_c = (0.03, 0.045, 0.07, 0.74)
        chrome_c = (0.88, 0.90, 0.94, 1.0)

        y_hood_end = -0.84 * (L / 4.78)
        y_trunk_st = 1.56 * (L / 4.78)
        arch_f = [(yf - ar * math.cos(math.pi * k / 8.0)) for k in range(9)]
        arch_r = [(yr - ar * math.cos(math.pi * k / 8.0)) for k in range(9)]
        ys_front = [-hl - 0.04, -hl + 0.06, -hl + 0.22] + arch_f + [y_hood_end]
        ys_door = [y_hood_end, -0.32, 0.20, 0.72, yr - ar - 0.14] + [y for y in arch_r if y < y_trunk_st - 0.01] + [y_trunk_st]
        ys_rear = [y_trunk_st] + [y for y in arch_r if y > y_trunk_st + 0.01] + [hl - 0.16, hl + 0.02]

        def _wf(y):
            u = (y + hl) / L
            if u < 0.05:
                return 0.80 + 0.13 * (u / 0.05)
            if u < 0.14:
                return 0.93 + 0.07 * ((u - 0.05) / 0.09)
            if u > 0.95:
                return 0.92 - 0.12 * ((u - 0.95) / 0.05)
            if u > 0.84:
                return 1.00 - 0.08 * ((u - 0.84) / 0.11)
            return 1.0

        def _z_lo(y):
            if abs(y - yf) < ar - 1e-4:
                return wr + math.sqrt(max(0.0, ar * ar - (y - yf) ** 2))
            if abs(y - yr) < ar - 1e-4:
                return wr + math.sqrt(max(0.0, ar * ar - (y - yr) ** 2))
            if y < -hl + 0.26:
                return 0.18 + 0.06 * ((-hl + 0.26 - y) / 0.26)
            if y > hl - 0.24:
                return 0.20 + 0.08 * ((y - (hl - 0.24)) / 0.24)
            return 0.15

        def _z_hi(y):
            if y < y_hood_end:
                t = max(0.0, min(1.0, (y + hl) / (y_hood_end + hl)))
                return 0.63 + 0.28 * math.sin(t * math.pi * 0.5)
            if y < y_trunk_st:
                t = (y - y_hood_end) / (y_trunk_st - y_hood_end)
                return 0.91 + 0.05 * t
            t = max(0.0, min(1.0, (y - y_trunk_st) / (hl - y_trunk_st)))
            return 0.96 - 0.06 * t

        def _paint_col(y, z, sh=1.0):
            if z < 0.19:
                return dark_c
            if is_police:
                c = (0.76, 0.78, 0.81, 1.0) if (y_hood_end + 0.04 < y < y_trunk_st - 0.10) else (0.10, 0.14, 0.26, 1.0)
            else:
                c = body_c
            return (c[0] * sh, c[1] * sh, c[2] * sh, 1.0)

        def _side_pts(s, y):
            wf, zlo, zhi = _wf(y), _z_lo(y), _z_hi(y)
            dz = max(0.07, zhi - zlo)
            flare = 0.024 if (abs(y - yf) <= ar + 0.06 or abs(y - yr) <= ar + 0.06) else 0.0
            return [
                (s * (hw * wf * 0.89 + flare * 0.6), y, zlo),
                (s * (hw * wf * 0.96 + flare),       y, zlo + dz * 0.18),
                (s * (hw * wf * 0.98 + flare * 0.5), y, zlo + dz * 0.48),
                (s * hw * wf * 1.00,                 y, zlo + dz * 0.78),
                (s * hw * wf * 0.96,                 y, zhi - 0.045),
                (s * hw * wf * 0.915,                y, zhi - 0.008),
            ]

        front_shell = []
        for y in ys_front:
            wf, zhi = _wf(y), _z_hi(y)
            xt = hw * wf * 0.88
            dome = 0.028 if y > -hl + 0.10 else 0.012
            front_shell.append(
                _side_pts(1.0, y) + [
                    (xt, y, zhi), (xt * 0.62, y, zhi + dome * 0.50), (xt * 0.30, y, zhi + dome * 0.88),
                    (0.0, y, zhi + dome),
                    (-xt * 0.30, y, zhi + dome * 0.88), (-xt * 0.62, y, zhi + dome * 0.50), (-xt, y, zhi),
                ] + list(reversed(_side_pts(-1.0, y)))
            )
        self._make_curved_sheet(front_shell, lambda r, nr, c, nc, x, y, z: _paint_col(y, z, 0.88 + 0.12 * min(1.0, z / 0.95)), flip=False).reparentTo(paint_grp)

        for side_s, flip in ((1.0, False), (-1.0, True)):
            door_grid = []
            for y in ys_door:
                wf, zhi = _wf(y), _z_hi(y)
                door_grid.append(_side_pts(side_s, y) + [(side_s * hw * wf * 0.88, y, zhi), (side_s * hw * wf * 0.78, y, zhi - 0.01)])
            self._make_curved_sheet(door_grid, lambda r, nr, c, nc, x, y, z: _paint_col(y, z, 0.84 + 0.16 * (c / max(1, nc - 1))), flip=flip).reparentTo(paint_grp)

            for y_seam in (y_hood_end + 0.02, 0.20, 1.24 * (L / 4.78)):
                wf_s, zlo_s, zhi_s = _wf(y_seam), _z_lo(y_seam), _z_hi(y_seam)
                if zlo_s < 0.35:
                    seam = make_contoured_capsule([(0.0, 0.005, 0.005), (1.0, 0.005, 0.005)], zhi_s - zlo_s - 0.05, dark_c, segs=6)
                    seam.setPos(side_s * hw * wf_s * 0.992, y_seam, zhi_s - 0.02)
                    seam.reparentTo(trim_grp)

        rear_shell = []
        for y in ys_rear:
            wf, zhi = _wf(y), _z_hi(y)
            xt = hw * wf * 0.88
            rear_shell.append(
                _side_pts(1.0, y) + [(xt, y, zhi), (xt * 0.5, y, zhi + 0.012), (0.0, y, zhi + 0.018), (-xt * 0.5, y, zhi + 0.012), (-xt, y, zhi)] + list(reversed(_side_pts(-1.0, y)))
            )
        self._make_curved_sheet(rear_shell, lambda r, nr, c, nc, x, y, z: _paint_col(y, z, 0.88 + 0.12 * min(1.0, z / 0.95)), flip=False).reparentTo(paint_grp)

        for y_ax in (yf, yr):
            for side_s, flip in ((1.0, True), (-1.0, False)):
                ag = [[(side_s * hw * 0.91, y_ax - ar * math.cos(math.pi * k / 8.0), wr + ar * math.sin(math.pi * k / 8.0)),
                       (side_s * hw * 0.52, y_ax - ar * math.cos(math.pi * k / 8.0), wr + ar * math.sin(math.pi * k / 8.0))] for k in range(9)]
                self._make_curved_sheet(ag, lambda *a: (0.06, 0.06, 0.07, 1.0), flip=flip).reparentTo(trim_grp)
        ub_grid = [[(hw * 0.72, -hl + 0.10, 0.16), (-hw * 0.72, -hl + 0.10, 0.16)],
                   [(hw * 0.72,  hl - 0.10, 0.18), (-hw * 0.72,  hl - 0.10, 0.18)]]
        self._make_curved_sheet(ub_grid, lambda *a: dark_c, flip=True).reparentTo(trim_grp)

        wf_f = _wf(-hl + 0.04)
        xf_top, xf_mid, xf_bot = hw * wf_f * 0.88, hw * wf_f * 0.93, hw * wf_f * 0.85
        for sx, flip_c in ((-1.0, True), (1.0, True)):
            x0, x1 = (sx * 0.34, sx * xf_mid) if sx > 0 else (-xf_mid, -0.34)
            xt0, xt1 = (sx * 0.34, sx * xf_top) if sx > 0 else (-xf_top, -0.34)
            cheek = [
                [(x0, -hl - 0.02, 0.40), (x1, -hl + 0.02, 0.40)],
                [(xt0, -hl + 0.04, 0.64), (xt1, -hl + 0.05, 0.63)],
            ]
            self._make_curved_sheet(cheek, lambda *a: _paint_col(-hl, 0.52, 0.94), flip=flip_c).reparentTo(paint_grp)

        hood_lip = [
            [(-0.35, -hl + 0.02, 0.625), (0.0, -hl + 0.005, 0.632), (0.35, -hl + 0.02, 0.625)],
            [(-0.35, -hl + 0.04, 0.648), (0.0, -hl + 0.035, 0.654), (0.35, -hl + 0.04, 0.648)],
        ]
        self._make_curved_sheet(hood_lip, lambda *a: _paint_col(-hl, 0.64, 0.96), flip=True).reparentTo(paint_grp)

        f_bump = [
            [(-xf_bot, -hl - 0.04, 0.21), (0.0, -hl - 0.09, 0.21), (xf_bot, -hl - 0.04, 0.21)],
            [(-xf_mid, -hl - 0.05, 0.36), (0.0, -hl - 0.10, 0.36), (xf_mid, -hl - 0.05, 0.36)],
            [(-xf_mid * 0.96, -hl + 0.00, 0.41), (0.0, -hl - 0.05, 0.41), (xf_mid * 0.96, -hl + 0.00, 0.41)],
        ]
        self._make_curved_sheet(f_bump, lambda r, nr, c, nc, x, y, z: dark_c if (z < 0.31 and abs(x) < hw * 0.54) else _paint_col(-hl, z, 0.95), flip=True).reparentTo(paint_grp)

        gr_back = [
            [(-0.34, -hl + 0.04, 0.41), (0.0, -hl + 0.03, 0.41), (0.34, -hl + 0.04, 0.41)],
            [(-0.34, -hl + 0.05, 0.625), (0.0, -hl + 0.04, 0.630), (0.34, -hl + 0.05, 0.625)],
        ]
        self._make_curved_sheet(gr_back, lambda *a: (0.05, 0.05, 0.06, 1.0), flip=True).reparentTo(trim_grp)

        gr_frame = []
        for k in range(17):
            a = 2.0 * math.pi * k / 16.0
            rx, rz = 0.34 * math.cos(a), 0.105 * math.sin(a)
            gr_frame.append([(rx * 0.91, -hl + 0.004, 0.52 + rz * 0.91), (rx * 1.03, -hl + 0.012, 0.52 + rz * 1.03)])
        gf_np = self._make_curved_sheet(gr_frame, lambda *a: chrome_c, flip=True)
        gf_np.setTwoSided(True)
        gf_np.reparentTo(trim_grp)
        for sz_g in (0.48, 0.52, 0.56):
            sl = make_contoured_capsule([(0.0, 0.008, 0.008), (1.0, 0.008, 0.008)], 0.62, chrome_c, segs=6)
            sl.setR(90)
            sl.setPos(0.31, -hl + 0.012, sz_g)
            sl.reparentTo(trim_grp)

        st_ring = []
        for k in range(13):
            a = 2.0 * math.pi * k / 12.0
            st_ring.append([(0.052 * math.cos(a), -hl - 0.006, 0.52 + 0.052 * math.sin(a)),
                            (0.068 * math.cos(a), -hl - 0.002, 0.52 + 0.068 * math.sin(a))])
        st_np = self._make_curved_sheet(st_ring, lambda *a: chrome_c, flip=True)
        st_np.setTwoSided(True)
        st_np.reparentTo(trim_grp)
        for ang_s in (0.0, 120.0, 240.0):
            sp = make_contoured_capsule([(0.0, 0.006, 0.006), (1.0, 0.004, 0.004)], 0.054, chrome_c, segs=6)
            sp.setPos(0.0, -hl - 0.004, 0.52)
            sp.setR(180.0 + ang_s)
            sp.reparentTo(trim_grp)

        # مصابيح أمامية متصلة بالواجهة بدون ثقوب سوداء (تتقدم للأمام قليلاً أمام الخد)
        for sx in (-1.0, 1.0):
            ref_plate = make_box(0.30, 0.025, 0.12, (0.78, 0.82, 0.86, 1.0))
            ref_plate.setPos(sx * 0.55, -hl + 0.018, 0.555)
            ref_plate.reparentTo(trim_grp)
            for lx_p in (0.48, 0.61):
                lens = make_ellipsoid(0.036, 0.024, 0.034, (0.98, 0.99, 1.0, 1.0), segs=10, rings=6)
                lens.setPos(sx * lx_p, -hl + 0.005 + abs(lx_p - 0.45) * 0.14, 0.558)
                lens.reparentTo(trim_grp)
                lens.setLightOff()
            drl = make_box(0.28, 0.012, 0.016, (0.94, 0.97, 1.0, 1.0))
            drl.setPos(sx * 0.55, -hl - 0.002, 0.495)
            drl.reparentTo(trim_grp)
            drl.setLightOff()
            grid = []
            for vj in range(3):
                row = []
                for ui in range(4):
                    u, v = ui / 3.0, vj / 2.0
                    bulge = 0.032 * (1.0 - (2.0 * u - 1.0) ** 2) * (1.0 - (2.0 * v - 1.0) ** 2)
                    row.append((sx * (0.37 + 0.36 * u), -hl - 0.018 + 0.080 * u - bulge, 0.480 + 0.155 * v))
                grid.append(row)
            cover = self._make_curved_sheet(grid, lambda *a: (0.86, 0.94, 1.0, 0.45), flip=(sx > 0))
            cover.setTwoSided(True)
            cover.reparentTo(glass_grp)

        lp_f = make_contoured_capsule([(0.0, 0.010, 0.05), (1.0, 0.010, 0.05)], 0.42, (0.94, 0.95, 0.97, 1.0), segs=6)
        lp_f.setR(90)
        lp_f.setPos(0.21, -hl - 0.098, 0.30)
        lp_f.reparentTo(trim_grp)

        wf_r = _wf(hl - 0.08)
        xr_top, xr_mid, xr_bot = hw * wf_r * 0.88, hw * wf_r * 0.93, hw * wf_r * 0.85
        rear_slope = [
            [(-xr_bot, hl + 0.02, 0.24), (0.0, hl + 0.05, 0.24), (xr_bot, hl + 0.02, 0.24)],
            [(-xr_mid, hl + 0.00, 0.58), (0.0, hl + 0.04, 0.58), (xr_mid, hl + 0.00, 0.58)],
            [(-xr_top, hl - 0.08, 0.90), (0.0, hl - 0.05, 0.915), (xr_top, hl - 0.08, 0.90)],
        ]
        self._make_curved_sheet(rear_slope, lambda r, nr, c, nc, x, y, z: _paint_col(y, z, 0.88), flip=False).reparentTo(paint_grp)

        r_bump = [
            [(-xr_mid * 0.96, hl + 0.03, 0.20), (0.0, hl + 0.08, 0.20), (xr_mid * 0.96, hl + 0.03, 0.20)],
            [(-xr_mid * 0.98, hl + 0.04, 0.42), (0.0, hl + 0.09, 0.42), (xr_mid * 0.98, hl + 0.04, 0.42)],
            [(-xr_mid * 0.95, hl + 0.00, 0.48), (0.0, hl + 0.05, 0.48), (xr_mid * 0.95, hl + 0.00, 0.48)],
        ]
        self._make_curved_sheet(r_bump, lambda r, nr, c, nc, x, y, z: dark_c if z < 0.27 else _paint_col(hl, z, 0.90), flip=False).reparentTo(paint_grp)

        for y_ax in (yf, yr):
            for side_s, flip in ((1.0, True), (-1.0, False)):
                ag = [[(side_s * hw * 0.94, y_ax - ar * math.cos(math.pi * k / 8.0), wr + ar * math.sin(math.pi * k / 8.0)),
                       (side_s * hw * 0.48, y_ax - ar * math.cos(math.pi * k / 8.0), wr + ar * math.sin(math.pi * k / 8.0))] for k in range(9)]
                self._make_curved_sheet(ag, lambda *a: (0.05, 0.05, 0.06, 1.0), flip=flip).reparentTo(trim_grp)
                for ay in (y_ax - ar, y_ax + ar):
                    flange = make_box(hw * 0.44, 0.04, wr + 0.18, (0.05, 0.05, 0.06, 1.0))
                    flange.setPos(side_s * hw * 0.72, ay, 0.18)
                    flange.reparentTo(trim_grp)

        for sx in (-1.0, 1.0):
            tgrid = []
            for vj in range(3):
                row = []
                for ui in range(5):
                    u, v = ui / 4.0, vj / 2.0
                    bulge = 0.015 * (1.0 - (2.0 * u - 1.0) ** 2) * (1.0 - (2.0 * v - 1.0) ** 2)
                    row.append((sx * (0.38 + 0.36 * u), hl + 0.032 - 0.05 * u + bulge - 0.025 * v, 0.72 + 0.12 * v))
                tgrid.append(row)
            tl_np = self._make_curved_sheet(tgrid, lambda r, nr, c, nc, x, y, z: (1.0, 0.22, 0.16, 1.0) if (r == 1 and 0 < c < nc - 1) else (0.72, 0.05, 0.07, 1.0), flip=(sx < 0))
            tl_np.setTwoSided(True)
            tl_np.reparentTo(trim_grp)
            ex = make_cylinder(0.046, 0.78, chrome_c, 12)
            ex.setP(-90)
            ex.setPos(sx * hw * 0.56, hl - 0.66, 0.225)
            ex.reparentTo(trim_grp)
            muf = make_ellipsoid(0.11, 0.30, 0.085, (0.32, 0.33, 0.35, 1.0), segs=10, rings=6)
            muf.setPos(sx * hw * 0.56, hl - 0.95, 0.235)
            muf.reparentTo(trim_grp)
            cutout = make_cylinder(0.072, 0.02, (0.03, 0.03, 0.04, 1.0), 12)
            cutout.setP(-90)
            cutout.setPos(sx * hw * 0.56, hl + 0.085, 0.225)
            cutout.reparentTo(trim_grp)
        lp_r = make_contoured_capsule([(0.0, 0.010, 0.05), (1.0, 0.010, 0.05)], 0.42, (0.94, 0.95, 0.97, 1.0), segs=6)
        lp_r.setR(90)
        lp_r.setPos(0.21, hl + 0.045, 0.62)
        lp_r.reparentTo(trim_grp)

        y_rf, y_rm, y_rr = -0.22 * (L / 4.78), 0.22 * (L / 4.78), 0.92 * (L / 4.78)
        z_r, z_top = H - 0.025, H
        x_wf, x_bp, x_wr = hw * _wf(y_hood_end) * 0.91, hw * _wf(0.20) * 0.91, hw * _wf(y_trunk_st) * 0.91
        z_wf, z_bp, z_wr = _z_hi(y_hood_end), _z_hi(0.20), _z_hi(y_trunk_st)
        x_rf, x_rm, x_rr = hw * 0.71, hw * 0.72, hw * 0.70
        roof_c = (0.76, 0.78, 0.81, 1.0) if is_police else body_c
        seat_c = (0.18, 0.17, 0.16, 1.0)

        cab_floor = self._make_curved_sheet([
            [(-x_wf * 0.80, y_hood_end + 0.02, 0.30), (x_wf * 0.80, y_hood_end + 0.02, 0.30)],
            [(-x_wr * 0.80, y_trunk_st - 0.05, 0.34), (x_wr * 0.80, y_trunk_st - 0.05, 0.34)],
            [(-x_wr * 0.82, y_trunk_st - 0.02, 0.90), (x_wr * 0.82, y_trunk_st - 0.02, 0.90)],
        ], lambda *a: (0.09, 0.09, 0.10, 1.0), flip=True)
        cab_floor.setTwoSided(True)
        cab_floor.reparentTo(inter_grp)

        dash = self._make_curved_sheet([
            [(-x_wf * 0.80, y_hood_end + 0.02, 0.68), (0.0, y_hood_end + 0.02, 0.70), (x_wf * 0.80, y_hood_end + 0.02, 0.68)],
            [(-x_wf * 0.80, y_hood_end + 0.28, 0.84), (0.0, y_hood_end + 0.28, 0.87), (x_wf * 0.80, y_hood_end + 0.28, 0.84)],
        ], lambda *a: dark_c, flip=False)
        dash.setTwoSided(True)
        dash.reparentTo(inter_grp)
        sw_ring = []
        for k in range(13):
            a = 2.0 * math.pi * k / 12.0
            sw_ring.append([(0.15 * math.cos(a), 0.0, 0.15 * math.sin(a)), (0.18 * math.cos(a), 0.0, 0.18 * math.sin(a))])
        sw_np = self._make_curved_sheet(sw_ring, lambda *a: (0.16, 0.16, 0.18, 1.0), flip=False)
        sw_np.setTwoSided(True)
        sw_np.setPos(0.36, y_hood_end + 0.36, 0.86)
        sw_np.setP(-26.0)
        sw_np.reparentTo(inter_grp)
        for sy_pos in (-0.06, 0.74):
            for sx_pos in (-0.36, 0.36):
                cushion = make_ellipsoid(0.21, 0.22, 0.06, seat_c, segs=10, rings=6)
                cushion.setPos(sx_pos, sy_pos, 0.42)
                cushion.reparentTo(inter_grp)
                backrest = make_ellipsoid(0.20, 0.07, 0.27, seat_c, segs=10, rings=6)
                backrest.setPos(sx_pos, sy_pos + 0.18, 0.70)
                backrest.setP(-14.0)
                backrest.reparentTo(inter_grp)
                hr_s = make_ellipsoid(0.10, 0.055, 0.08, seat_c, segs=8, rings=6)
                hr_s.setPos(sx_pos, sy_pos + 0.24, 1.02)
                hr_s.reparentTo(inter_grp)

        roof_grid = []
        for yy, xr, z_e, z_c in ((y_rf, x_rf, z_r, z_r + 0.018), (y_rm, x_rm, z_r + 0.008, z_top), (y_rr, x_rr, z_r, z_r + 0.015)):
            roof_grid.append([(xr, yy, z_e), (xr * 0.5, yy, z_c), (0.0, yy, z_c + 0.006), (-xr * 0.5, yy, z_c), (-xr, yy, z_e)])
        self._make_curved_sheet(roof_grid, lambda *a: roof_c, flip=False).reparentTo(paint_grp)

        ws_grid = [
            [( x_wf * 0.89, y_hood_end + 0.02, z_wf), (0.0, y_hood_end - 0.02, z_wf + 0.015), (-x_wf * 0.89, y_hood_end + 0.02, z_wf)],
            [( x_rf * 0.89, y_rf + 0.01, z_r),        (0.0, y_rf - 0.02, z_r + 0.018),        (-x_rf * 0.89, y_rf + 0.01, z_r)],
        ]
        rw_grid = [
            [( x_rr * 0.96, y_rr - 0.01, z_r),        (0.0, y_rr + 0.02, z_r + 0.015),        (-x_rr * 0.96, y_rr - 0.01, z_r)],
            [( x_wr * 0.92, y_trunk_st - 0.02, z_wr), (0.0, y_trunk_st + 0.02, z_wr + 0.015), (-x_wr * 0.92, y_trunk_st - 0.02, z_wr)],
        ]
        self._make_curved_sheet(ws_grid, lambda *a: glass_c, flip=False).reparentTo(glass_grp)
        self._make_curved_sheet(rw_grid, lambda *a: glass_c, flip=False).reparentTo(glass_grp)

        for wx_w in (-0.36, 0.14):
            wp = make_contoured_capsule([(0.0, 0.008, 0.008), (1.0, 0.006, 0.006)], 0.52, dark_c, segs=6)
            wp.setPos(wx_w, y_hood_end + 0.01, z_wf + 0.02)
            wp.setR(-82.0)
            wp.reparentTo(trim_grp)

        for side_s, flip in ((1.0, False), (-1.0, True)):
            sg = [
                [(side_s * x_wf * 0.94, y_hood_end + 0.05, z_wf), (side_s * x_rf * 0.94, y_rf + 0.03, z_r - 0.01)],
                [(side_s * x_bp * 0.94, 0.20, z_bp),              (side_s * x_rm * 0.94, y_rm, z_r)],
                [(side_s * x_wr * 0.94, y_trunk_st - 0.05, z_wr), (side_s * x_rr * 0.94, y_rr - 0.03, z_r - 0.01)],
            ]
            self._make_curved_sheet(sg, lambda *a: glass_c, flip=flip).reparentTo(glass_grp)

            rub = make_contoured_capsule([(0.0, 0.012, 0.012), (1.0, 0.012, 0.012)], y_trunk_st - y_hood_end - 0.16, dark_c, segs=6)
            rub.setPos(side_s * x_bp * 0.97, y_hood_end + 0.08, z_bp - 0.01)
            rub.setP(90.0)
            rub.reparentTo(trim_grp)

            ap = [
                [(side_s * x_wf * 1.00, y_hood_end + 0.06, z_wf), (side_s * x_wf * 0.89, y_hood_end - 0.01, z_wf)],
                [(side_s * x_rf * 1.00, y_rf + 0.06, z_r),        (side_s * x_rf * 0.89, y_rf - 0.01, z_r)],
            ]
            self._make_curved_sheet(ap, lambda *a: roof_c, flip=flip).reparentTo(paint_grp)

            bp = [
                [(side_s * x_bp * 0.98, 0.25, z_bp), (side_s * x_bp * 0.98, 0.14, z_bp)],
                [(side_s * x_rm * 0.98, 0.26, z_r),  (side_s * x_rm * 0.98, 0.16, z_r)],
            ]
            self._make_curved_sheet(bp, lambda *a: dark_c, flip=flip).reparentTo(trim_grp)

            cp = [
                [(side_s * x_rr * 1.01, y_rr - 0.05, z_r + 0.005),         (side_s * x_rr * 0.92, y_rr + 0.02, z_r + 0.005)],
                [(side_s * x_wr * 1.00, y_trunk_st - 0.06, z_wr),          (side_s * x_wr * 0.89, y_trunk_st + 0.02, z_wr)],
            ]
            self._make_curved_sheet(cp, lambda *a: roof_c, flip=flip).reparentTo(paint_grp)

            ct = [
                [(side_s * x_rf * 0.99, y_rf, z_r - 0.03), (side_s * x_rf * 1.00, y_rf, z_r + 0.005)],
                [(side_s * x_rm * 0.99, y_rm, z_r - 0.02), (side_s * x_rm * 1.00, y_rm, z_r + 0.010)],
                [(side_s * x_rr * 0.99, y_rr, z_r - 0.03), (side_s * x_rr * 1.00, y_rr, z_r + 0.005)],
            ]
            self._make_curved_sheet(ct, lambda *a: roof_c, flip=flip).reparentTo(paint_grp)

            stalk = make_contoured_capsule([(0.0, 0.014, 0.012), (1.0, 0.012, 0.010)], 0.10, dark_c, segs=8)
            stalk.setPos(side_s * x_wf * 0.98, y_hood_end + 0.10, z_wf + 0.03)
            stalk.setR(-65.0 * side_s)
            stalk.reparentTo(trim_grp)
            mir_cap = make_ellipsoid(0.075, 0.055, 0.044, roof_c, segs=12, rings=8)
            mir_cap.setPos(side_s * (hw + 0.07), y_hood_end + 0.16, z_wf + 0.09)
            mir_cap.reparentTo(paint_grp)

            for y_hd in (0.04, 0.92):
                hd = make_contoured_capsule([(0.0, 0.014, 0.014), (1.0, 0.014, 0.014)], 0.16, dark_c if is_sport else chrome_c, segs=6)
                hd.setPos(side_s * hw * 0.99, y_hd, 0.82)
                hd.setP(90.0)
                hd.reparentTo(trim_grp)

        if is_police:
            for sx, lc in ((-0.32, (0.92, 0.12, 0.12, 1.0)), (0.32, (0.12, 0.36, 0.95, 1.0))):
                lb = make_ellipsoid(0.25, 0.11, 0.042, lc, segs=12, rings=8)
                lb.setPos(sx, 0.26, H + 0.04)
                lb.reparentTo(trim_grp)
        if is_sport:
            sp = make_contoured_capsule([(0.0, 0.032, 0.016), (0.5, 0.038, 0.018), (1.0, 0.032, 0.016)], hw * 1.56, dark_c, segs=10)
            sp.setR(90.0)
            sp.setPos(hw * 0.78, hl - 0.10, 0.94)
            sp.reparentTo(trim_grp)

        self._weld_normals(paint_grp)
        paint_mat = Material("car_paint")
        paint_mat.setSpecular((0.36, 0.39, 0.44, 1.0))
        paint_mat.setShininess(62.0)
        paint_grp.setMaterial(paint_mat, 1)
        self._apply_env_refl(paint_grp, glass=False)

        glass_mat = Material("car_glass")
        glass_mat.setSpecular((0.55, 0.60, 0.66, 1.0))
        glass_mat.setShininess(80.0)
        glass_grp.setMaterial(glass_mat, 1)
        glass_grp.setTransparency(TransparencyAttrib.MAlpha)
        glass_grp.setDepthWrite(False)
        glass_grp.setBin("transparent", 10)
        self._apply_env_refl(glass_grp, glass=True)

        for wname, wx, wy in (("wheel_FL", half_tr, yf), ("wheel_FR", -half_tr, yf),
                              ("wheel_RL", half_tr, yr), ("wheel_RR", -half_tr, yr)):
            whl = self._make_tire_wheel(wname, wr, ww, rim_c, spokes=10 if is_sport else 5)
            whl.setPos(wx, wy, wr)
            whl.reparentTo(root)
        return root

    def build_procedural_car(self, fname):
        if fname == "proc_police.proc":
            return self._build_sedan_model("proc_police", L=4.92, W=1.86, H=1.46, WB=2.94, wr=0.34, ww=0.235,
                                           body_c=(0.10, 0.14, 0.26, 1.0), rim_c=(0.76, 0.78, 0.82, 1.0), is_police=True)
        if fname == "proc_supercar.proc":
            return self._build_sedan_model("proc_supercar", L=4.94, W=1.88, H=1.43, WB=2.94, wr=0.345, ww=0.245,
                                           body_c=(0.16, 0.25, 0.38, 1.0), rim_c=(0.82, 0.84, 0.88, 1.0), is_sport=True)
        return self._build_sedan_model("proc_roadster", L=4.68, W=1.82, H=1.44, WB=2.84, wr=0.33, ww=0.225,
                                       body_c=(0.58, 0.62, 0.67, 1.0), rim_c=(0.68, 0.70, 0.74, 1.0))

    def _get_env_maps(self):
        if getattr(self, "_env_cache", None) is not None:
            return self._env_cache
        self._env_stage = TextureStage("env_refl")
        self._env_stage.setMode(TextureStage.MAdd)
        self._env_stage.setSort(10)

        def _make_sphere_env(name, sky_g, horiz_g, sun_g, ground_g):
            S = 128
            img = PNMImage(S, S)
            for y in range(S):
                v = 1.0 - (y / float(S - 1))
                for x in range(S):
                    u = x / float(S - 1)
                    if v >= 0.54:
                        t = min(1.0, (v - 0.54) / 0.46)
                        r, g, b = (0.32 + 0.14 * (1 - t)) * sky_g, (0.48 + 0.18 * (1 - t)) * sky_g, (0.72 + 0.10 * (1 - t)) * sky_g
                    elif v >= 0.47:
                        hf = 1.0 - abs(v - 0.505) / 0.035
                        r = 0.68 * horiz_g * hf + 0.08 * sky_g
                        g = 0.74 * horiz_g * hf + 0.12 * sky_g
                        b = 0.82 * horiz_g * hf + 0.18 * sky_g
                    else:
                        t = max(0.0, v / 0.47)
                        r, g, b = 0.03 * ground_g * t, 0.035 * ground_g * t, 0.045 * ground_g * t
                    sun = math.exp(-((u - 0.64) ** 2 + (v - 0.74) ** 2) * 38.0) * sun_g
                    img.setXel(x, y, min(1.0, r + sun), min(1.0, g + sun * 0.96), min(1.0, b + sun * 0.88))
            tex = Texture(name)
            tex.load(img)
            tex.setWrapU(Texture.WMClamp)
            tex.setWrapV(Texture.WMClamp)
            tex.setMinfilter(Texture.FTLinear)
            tex.setMagfilter(Texture.FTLinear)
            return tex

        self._env_cache = (
            self._env_stage,
            _make_sphere_env("env_paint", 0.14, 0.20, 0.22, 0.10),
            _make_sphere_env("env_glass", 0.15, 0.22, 0.20, 0.08),
            TexGenAttrib.MEyeSphereMap,
        )
        return self._env_cache

    def _apply_env_refl(self, np_, glass=False):
        ts, env_p, env_g, tg_mode = self._get_env_maps()
        np_.setTexGen(ts, tg_mode)
        np_.setTexture(ts, env_g if glass else env_p)

    def _get_tire_tread_tex(self):
        if getattr(self, "_tire_tread_tex", None) is not None:
            return self._tire_tread_tex
        img = PNMImage(64, 64)
        for y in range(64):
            for x in range(64):
                u = x / 63.0
                if 0.24 <= u <= 0.76:
                    groove = -0.055 if (abs(u - 0.38) < 0.025 or abs(u - 0.50) < 0.022 or abs(u - 0.62) < 0.025) else 0.0
                    sipe = -0.035 if ((y + int(abs(u - 0.5) * 38)) % 8 < 2) else 0.015
                    sh = 0.20 + groove + sipe
                else:
                    sh = 0.165 + (0.012 if ((y // 4) % 2 == 0 and 0.14 < u < 0.22 or 0.78 < u < 0.86) else 0.0)
                img.setXel(x, y, sh, sh * 1.01, sh * 1.04)
        tex = Texture("tire_tread")
        tex.load(img)
        tex.setWrapU(Texture.WMClamp)
        tex.setWrapV(Texture.WMRepeat)
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        self._tire_tread_tex = tex
        return tex

    def _get_car_ao_tex(self):
        if getattr(self, "_car_ao_tex", None) is not None:
            return self._car_ao_tex
        S = 128
        img = PNMImage(S, S, 4)
        for y in range(S):
            for x in range(S):
                nx = (x - (S - 1) * 0.5) / (S * 0.46)
                ny = (y - (S - 1) * 0.5) / (S * 0.46)
                d = max(0.0, math.hypot(max(0.0, abs(nx) - 0.22), max(0.0, abs(ny) - 0.32)) / 0.74)
                a = 0.10 * ((1.0 - min(1.0, d)) ** 2.4)
                img.setXelA(x, y, 0.015, 0.015, 0.025, a)
        tex = Texture("car_ao")
        tex.load(img)
        tex.setWrapU(Texture.WMClamp)
        tex.setWrapV(Texture.WMClamp)
        tex.setMinfilter(Texture.FTLinear)
        tex.setMagfilter(Texture.FTLinear)
        self._car_ao_tex = tex
        return tex

    def _load_external_car(self, fname):
        cfg = EXTERNAL_CARS[fname]
        p = find_file(fname)
        if not p:
            return None
        if fname.lower().endswith((".glb", ".gltf")) and not getattr(self, "_gltf_ready", False):
            try:
                import gltf
                gltf.patch_loader(self.loader)
                self._gltf_ready = True
            except Exception:
                pass
        try:
            model = self.loader.loadModel(Filename.fromOsSpecific(p))
        except Exception:
            return None
        outer = NodePath("ext_car_" + fname)
        holder = outer.attachNewNode("ext_holder")
        model.reparentTo(holder)
        holder.setH({"+y": 180.0, "-y": 0.0, "+x": -90.0, "-x": 90.0}.get(cfg.get("forward", "+y"), 180.0))
        mn, mx = outer.getTightBounds()
        if mn is None or mx is None:
            return None
        length = max(0.01, mx.y - mn.y)
        sc = float(cfg.get("length", 4.6)) / length
        holder.setScale(sc)
        mn, mx = outer.getTightBounds()
        holder.setPos(-(mn.x + mx.x) * 0.5, -(mn.y + mx.y) * 0.5, -mn.z)
        outer.flattenLight()
        nwh = 0
        for nd in list(outer.findAllMatches("**")):
            nm = nd.getName().lower()
            if any(k in nm for k in ("wheel", "tire", "tyre", "rim", "roue", "felge")) and not any(k in nm for k in ("arch", "well", "housing", "brake")):
                if nd.getParent().getName().lower().startswith("wheel_") or nm.startswith("wheel_"):
                    continue
                nd.setName("wheel_%d" % nwh)
                nwh += 1
        mn, mx = outer.getTightBounds()
        L, W = mx.y - mn.y, mx.x - mn.x
        CAR_DIMS_EXTRA[fname] = (L, float(cfg.get("width", W)) if cfg.get("width") else W)
        base = cfg.get("spec", "proc_roadster.proc")
        if fname not in CAR_SPECS:
            CAR_SPECS[fname] = dict(CAR_SPECS.get(base, CAR_SPECS["proc_roadster.proc"]), name=cfg.get("name", fname))
        self._fix_model_tex(outer)
        outer.setColorScale(0.9, 0.9, 0.92, 1.0)
        self._apply_env_refl(outer, glass=False)
        return outer

    def _load_vehicle_model(self, fname):
        if fname in EXTERNAL_CARS:
            return self._load_external_car(fname)
        if fname in ("proc_roadster.proc", "proc_police.proc", "proc_supercar.proc"):
            return self.build_procedural_car(fname)
        p = find_file(fname)
        if not p:
            return None
        raw = self.loader.loadModel(Filename.fromOsSpecific(p))
        self._fix_model_tex(raw)
        if fname == "helicopter.bam":
            return raw

        # توحيد ارتفاع الإطارات على z=0 ومطابقة الطول الحقيقي لسيارات .bam (علاج غرق الإطارات ومقعد RX-7!)
        outer = NodePath("bam_norm_" + fname)
        holder = outer.attachNewNode("bam_holder")
        raw.reparentTo(holder)
        mn, mx = outer.getTightBounds()
        if mn is not None and mx is not None:
            cur_len = max(0.01, mx.y - mn.y)
            target_len = {"rx7.bam": 4.32, "challenger.bam": 5.02, "motorcycle.bam": 2.12}.get(fname)
            if target_len and abs(cur_len - target_len) / target_len > 0.08:
                holder.setScale(target_len / cur_len)
                mn, mx = outer.getTightBounds()
            holder.setPos(-(mn.x + mx.x) * 0.5, -(mn.y + mx.y) * 0.5, -mn.z)
        outer.setColorScale(0.84, 0.85, 0.87, 1.0)
        self._apply_env_refl(outer, glass=False)
        return outer

    def build_vehicles(self):
        self.vehicles = []
        if not FEATURES.get("vehicles"):
            return
        spots = [
            ("proc_supercar.proc", 430.0, -17.6, 0.85, 90.0),
            ("proc_police.proc",  -110.0,  -3.4, 0.85, 270.0),
            ("helicopter.bam",      30.0,  17.0, 0.0,  30.0),
            ("rx7.bam",           -260.0, -17.6, 0.85, 90.0),
            ("challenger.bam",    -350.0,  -3.4, 0.85, 270.0),
            ("proc_roadster.proc", 240.0,  -3.4, 0.85, 270.0),
            ("proc_roadster.proc", 482.0,  -3.4, 0.85, 270.0),
            ("motorcycle.bam",    -200.0, -17.6, 0.85, 270.0),
        ]
        _fwd = {
            "proc_supercar.proc": (0.0, -1.0), "proc_police.proc": (0.0, -1.0),
            "proc_roadster.proc": (0.0, -1.0), "rx7.bam": (0.0, -1.0),
            "challenger.bam": (0.0, -1.0), "motorcycle.bam": (0.0, 1.0),
        }
        spots = list(spots) + list(EXTERNAL_CAR_SPAWNS)
        for fname, vx, vy, vz, vh in spots:
            try:
                node = self._load_vehicle_model(fname)
            except Exception:
                node = None
            if node is None:
                continue
            fwd, root, theta, dyn, seat, _solid = (_fwd.get(fname) or ((0.0, -1.0) if fname in EXTERNAL_CARS else None)), node, 0.0, None, None, None
            spec = CAR_SPECS.get(fname, CAR_SPECS["proc_roadster.proc"])
            if fwd:
                theta = 90.0 - math.degrees(math.atan2(fwd[1], fwd[0]))
                root = self.render.attachNewNode("car_root_" + fname)
                node.reparentTo(root)
                root.setPos(vx, vy, vz)
                root.setH(vh - theta)
                node.setH(theta)
                dyn = CarDynamics(vx, vy, vh - theta, spec=spec)
                seat = self._default_seat(node, fwd, fname)
            else:
                node.reparentTo(self.render)
                node.setPos(vx, vy, vz)
                node.setH(vh)
                try:
                    _mn, _mx = node.getTightBounds(self.render)
                    if _mn is not None and _mx is not None:
                        self.solids = getattr(self, "solids", [])
                        _solid = (vx - 1.8, vx + 1.8, vy - 1.4, vy + 1.4, _mn.getZ(), _mn.getZ() + 2.6, vx, vy)
                        self.solids.append(_solid)
                        self._rebuild_solid_bins()
                except Exception:
                    pass
            self.vehicles.append({
                "node": node, "root": root, "x": vx, "y": vy, "z": vz, "hidden": False, "h": vh, "theta": theta,
                "dyn": dyn, "seat": seat, "pitch": 0.0, "roll": 0.0, "coast": False, "fname": fname, "fwd": fwd,
                "solid": _solid, "spec": spec, "hp": spec["max_hp"], "max_hp": spec["max_hp"],
                "nitro": 100.0, "wrecked": False,
                "flyz": vz, "flyvs": 0.0, "flyfs": 0.0, "wheels": self._setup_vehicle_wheels(node, fname, fwd),
            })

    def _default_seat(self, node, fwd, fname):
        if fname in SEAT_OVERRIDE:
            return list(SEAT_OVERRIDE[fname])
        try:
            mn, mx = node.getTightBounds(node)
        except Exception:
            mn = mx = None
        if mn is None or mx is None:
            return [-0.36, -0.10, -0.20]
        cx, cy = (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5
        cf, cl = cx * fwd[0] + cy * fwd[1], cx * (-fwd[1]) + cy * fwd[0]
        L = abs((mx.x - mn.x) * fwd[0]) + abs((mx.y - mn.y) * fwd[1])
        W = (mx.x - mn.x) + (mx.y - mn.y) - L
        return [-(cl + 0.22 * W), cf - 0.04 * L, max(-0.42, min(-0.08, (mx.z - 0.14) - 1.32))]

    def _nudge_seat(self, axis, delta):
        v = self.driving
        if v is not None and v.get("seat") and self.char:
            v["seat"][axis] += delta
            self.char.setPos(v["seat"][0], v["seat"][1], max(-0.65, v["seat"][2]))

    def _print_seat(self):
        for v in getattr(self, "vehicles", []):
            if v.get("seat"):
                print('SEAT_OVERRIDE["%s"] = (%.2f, %.2f, %.2f)' % ((v["fname"],) + tuple(v["seat"])))

    def _phys_add_car(self, fname, root):
        pass

    def build_physics(self):
        self.phys_world = self.phys_body = None
        self._phys_cars, self._phys_grounded, self._phys_in_world = [], True, False

    def _phys_sync_cars(self):
        pass

    def _phys_set_active(self, on):
        pass

    def _phys_player(self, dt, want_vx, want_vy, want_jump):
        pass

    # ---------- حلقة التحديث الرئيسية ----------
    def update(self, task):
        dt_world = min(self.clock.getDt(), 0.05)
        if getattr(self, "_melee_freeze_t", 0.0) > 0.0:
            self._melee_freeze_t = max(0.0, self._melee_freeze_t - dt_world)
            dt_melee = dt_world * 0.08
        else:
            dt_melee = dt_world
        dt = dt_world
        self.time += dt
        self.hour = (self.hour + dt / 60.0) % 24.0
        self._apply_sky()
        self._update_clock_hud()
        self._update_shadows()
        if self.sky is not None:
            self.sky.setPos(self.x, self.y, 0)
            if getattr(self, "_cloud_dome", None) is not None:
                self._cloud_dome.setH((self.time * 0.45) % 360.0)
        self.anim_sea()
        self._update_chunks()
        self.update_traffic(dt)
        self._push_player_from_traffic()
        if getattr(self, "_sea_tick", 0) % 5 == 0:
            self._update_prompt()
        self.update_vehicles(dt)
        self._update_npcs(dt)
        self._update_hud_status()
        self._check_player_melee()
        self._update_ripples(dt)
        self._update_weather(dt)
        self.cam_ctl.read_mouse()

        if self.driving is not None:
            if self.driving.get("dyn") is not None:
                self._drive(dt)
            else:
                self._fly(dt)
        elif self.car_text is not None:
            _near = (any(v.get("fwd") and math.hypot(v["x"] - self.x, v["y"] - self.y) < 4.0 for v in getattr(self, "vehicles", []))
                     or any(c["state"] not in ("parked", "crashed") and math.hypot(c["x"] - self.x, c.get("lane_y", c["y"]) - self.y) < 4.2 for c in getattr(self, "traffic", [])))
            _near_h = any(v["fname"] == "helicopter.bam" and math.hypot(v["x"] - self.x, v["y"] - self.y) < 4.8 for v in getattr(self, "vehicles", []))
            _ct = "ENTER - Enter / Steal car" if _near else ("ENTER - Enter helicopter" if _near_h else "")
            if _ct != getattr(self, "_car_txt_last", None):
                self._car_txt_last = _ct
                self.car_text.setText(_ct)

        surface = SEA_Z + self.wave_z(self.x, self.y)
        in_ext = (self.x < -HX) or (self.x > HX)
        floor_z = self.ground_z(self.y, self.x) if (self.y <= 30.0 or in_ext) else self.seabed_z(self.y)
        depth_m = max(surface - floor_z, 0.0) if (in_ext or self.y > 27.5) else 0.0
        if not self.is_swimming and depth_m >= SWIM_MIN_DEPTH_M:
            self.is_swimming = True
            self._phys_set_active(False)
            self.swim_z = surface - 1.05
            self.vz = 0.0
            self.vx *= 0.4
            self.vy *= 0.4
        elif self.is_swimming and depth_m < WADE_MAX_DEPTH_M:
            self.is_swimming = False
            self._phys_set_active(True)
            self._feet_z = floor_z
        swimming = self.is_swimming
        wading = (not swimming) and depth_m > 0.05
        state = "SWIMMING" if swimming else ("WADING" if wading else "LAND")
        if state != self.water_state:
            self.water_state = state
            if self.hud is not None:
                self.hud.setText("~ %s ~" % state if state != "LAND" else "")

        dvx = dvy = target_vx = target_vy = 0.0
        fwd_in = self.keys["up"] - self.keys["down"]
        str_in = self.keys["right"] - self.keys["left"]
        moving = 0
        if (fwd_in or str_in) and self.driving is None and not self.sitting and self._beg_t <= 0 and self._dead_t <= 0:
            yaw = math.radians(self.cam_ctl.yaw)
            fx, fy, rx, ry = -math.sin(yaw), math.cos(yaw), math.cos(yaw), math.sin(yaw)
            mx, my = fx * fwd_in + rx * str_in, fy * fwd_in + ry * str_in
            ln = math.hypot(mx, my) or 1.0
            mx, my = mx / ln, my / ln
            speed = SPRINT_SPEED_MPS if self.keys["run"] else WALK_SPEED_MPS
            if self.keys.get("descend") and not swimming:
                speed = 2.1
            if self._punch_t > 0 or self._kick_t > 0:
                speed *= 0.30
            if swimming:
                speed = 3.2 if self.keys["run"] else SWIM_SPEED_MPS
            if wading:
                speed *= 1.0 - 0.38 * min(depth_m / WADE_MAX_DEPTH_M, 1.0)
            if swimming:
                dvx, dvy = mx * speed, my * speed
            else:
                target_vx, target_vy = mx * speed, my * speed
            self.heading = turn_towards(self.heading, math.degrees(math.atan2(-mx, my)), 540.0 * dt)
            moving = 1

        if not swimming and self.driving is None:
            blend = min(1.0, (14.0 if (target_vx or target_vy) else 18.0) * dt)
            self._move_vx += (target_vx - self._move_vx) * blend
            self._move_vy += (target_vy - self._move_vy) * blend

        if swimming:
            wave_vx = math.cos(self.time * 0.8 + self.x * 0.05) * 0.14
            wave_vy = -0.22 + math.sin(self.time * 1.1) * 0.10
            kk = min(1.0, 3.2 * dt)
            self.vx += (dvx + wave_vx - self.vx) * kk
            self.vy += (dvy + wave_vy - self.vy) * kk
            self.x = min(max(self.x + self.vx * dt, WORLD_MIN_X + 2), WORLD_MAX_X - 2)
            self.y = min(max(self.y + self.vy * dt, -27.5), 115.0)
            self._rip_cd -= dt
            if self._rip_cd <= 0.0:
                self._rip_cd = 0.45 if moving else 0.9
                self._emit_ripple(self.x, self.y, surface)

        if self.driving is None and (self.kb_x != 0.0 or self.kb_y != 0.0):
            self.x = min(max(self.x + self.kb_x * dt, WORLD_MIN_X + 2), WORLD_MAX_X - 2)
            self.y = min(max(self.y + self.kb_y * dt, -166.0), 66.0)
            _kd = max(0.0, 1.0 - 6.0 * dt)
            self.kb_x *= _kd
            self.kb_y *= _kd
            if abs(self.kb_x) < 0.05:
                self.kb_x = 0.0
            if abs(self.kb_y) < 0.05:
                self.kb_y = 0.0

        for attr in ("_punch_cd", "_kick_cd", "_wave_t", "_roll_t", "_flinch_t", "_dead_t", "_combo_window", "_combat_t", "_land_t", "_dmg_flash_t"):
            val = getattr(self, attr, 0.0)
            if val > 0.0:
                setattr(self, attr, max(0.0, val - dt))
        if self._punch_t > 0.0:
            self._punch_t = max(0.0, self._punch_t - dt_melee)
        if self._kick_t > 0.0:
            self._kick_t = max(0.0, self._kick_t - dt_melee)

        if getattr(self, "_dmg_vignette", None) is not None:
            if self._dmg_flash_t > 0.0:
                self._dmg_vignette.show()
                self._dmg_vignette.setColor(0.75, 0.04, 0.04, min(0.38, self._dmg_flash_t * 0.9))
            else:
                self._dmg_vignette.hide()

        if getattr(self, "_was_dead", False) and self._dead_t <= 0.0:
            self._was_dead = False
            self.player_hp = 100.0
            self.lose_money(15, "HOSPITAL BILL")
            for _n in self.npcs:
                if _n["state"] == "fight":
                    _n["state"] = "wander"

        if self._queued_atk is not None and self.driving is None and not self.is_swimming and not self.airborne and self._dead_t <= 0.0:
            _act_t = max(self._punch_t, self._kick_t)
            _dur = max(self._atk_dur, 0.1)
            if _act_t <= _dur * 0.36:
                nxt, self._queued_atk = self._queued_atk, None
                if nxt == "punch":
                    self._start_punch()
                elif nxt == "kick":
                    self._start_kick()

        if self.driving is None and not swimming and not self.sitting:
            vx_use = self._roll_dx * 6.0 if self._roll_t > 0.0 else self._move_vx
            vy_use = self._roll_dy * 6.0 if self._roll_t > 0.0 else self._move_vy
            self.x = min(max(self.x + vx_use * dt, WORLD_MIN_X + 2), WORLD_MAX_X - 2)
            _ymin = -248.0 if self.x <= BR_X1 else -166.0
            _ymax = 208.0 if self.x <= BR_X1 else 115.0
            self.y = min(max(self.y + vy_use * dt, _ymin), _ymax)
            self.collide()
            self._collide_traffic_circles()
            floor_z = self.ground_z(self.y, self.x) if (self.y <= 30.0 or self.x < -HX or self.x > HX) else self.seabed_z(self.y)
            on_stair = ((4.3 <= self.y <= 7.56 and any(abs(self.x - sx) <= STAIR_HALF for sx in STAIR_X))
                        or (self.y < -36.34 and any(abs(self.x - cx) <= FAV_STAIR_HALF + 0.05 for cx in self.FAV_STAIR_X)))
            step_lim = 0.68 if on_stair else 0.42
            if self.keys["jump"] and not self._space_prev and not self.airborne:
                self.airborne, self.jump_v = True, 6.2
            if self.airborne:
                self.jump_v -= 18.0 * dt
                self._feet_z += self.jump_v * dt
                if self._feet_z <= floor_z:
                    if self.jump_v < -4.5:
                        self._land_t = 0.18
                    self._feet_z, self.airborne, self.jump_v = floor_z, False, 0.0
            elif floor_z < self._feet_z - step_lim:
                self.airborne, self.jump_v = True, 0.0
            elif floor_z <= self._feet_z + step_lim:
                self._feet_z += (floor_z - self._feet_z) * min(1.0, 22.0 * dt)
        self._space_prev = self.keys["jump"]
        if swimming and self.driving is None:
            self.collide()
            self._collide_traffic_circles()

        is_air = bool(getattr(self, "airborne", False) and not swimming and self.driving is None)
        _move_spd = math.hypot(self._move_vx, self._move_vy)
        self._animate_character(dt_melee, bool(moving), is_air, bool(swimming and self.driving is None), _move_spd)

        if swimming:
            target = surface - (1.02 if moving else 1.25)
            if self.keys["jump"]:
                target = surface - (0.90 if moving else 1.10)
            if self.keys["descend"]:
                target = surface - 1.55
            target = max(min(target, surface - 0.85), floor_z + 0.1)
            self.vz += ((target - self.swim_z) * 7.0 - self.vz * 4.5) * dt
            self.swim_z += self.vz * dt
            char_z = self.swim_z
        else:
            char_z = getattr(self, "_feet_z", floor_z)
            if self.sitting:
                char_z -= 0.47

        if self.char and self.driving is None:
            self.char.setPos(self.x, self.y, char_z)
            self.char.setH(self.heading + 180.0)
            self.char.setP(0.0)
            self.char.setR(math.sin(self.time * 4.2) * 5.0 if (swimming and moving) else 0.0)

        _spd = math.hypot(self.x - getattr(self, "_snd_px", self.x), self.y - getattr(self, "_snd_py", self.y)) / dt if dt > 0 else 0.0
        self._snd_px, self._snd_py = self.x, self.y
        self._tick_money(dt)
        self._update_minimap()
        if self.driving is None:
            self._update_car_vfx(dt, None, 0, False, False, False)
        self._update_sounds(dt, _spd)
        self.cam_ctl.look_back = self._mouse2 or (bool(self.keys["back"]) and self.driving is not None)
        if self.driving is not None:
            _cfx, _cfy = self._car_forward(self.driving)
            self.cam_ctl.heli_mode = self.driving.get("dyn") is None
            _pz = self.driving["flyz"] if self.driving.get("dyn") is None else self.driving["z"]
            self.cam_ctl.update(dt, self.x, self.y, _pz, vehicle=True, speed=self.car_speed, fwd=(_cfx, _cfy))
        else:
            self.cam_ctl.update(dt, self.x, self.y, char_z)
        return Task.cont


if __name__ == "__main__":
    Game().run()
