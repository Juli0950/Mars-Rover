"""Look-development stills: one key frame per important scene, to judge style before animating.

Cloud:  python3 blender/lookdev.py --shot hook [--pct 50 --samples 24] [--save-blend]
Home:   blender -b -P blender/lookdev.py -- --shot all --pct 100 --gpu
"""
import argparse
import math
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib as L  # noqa: E402
from lib import D  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "renders" / "lookdev"

HERO = dict(skin=1, shirt=(0.08, 0.5, 0.52), pants=(0.1, 0.12, 0.25), hat="beanie",
            hat_color=(0.95, 0.45, 0.15), hair=(0.06, 0.04, 0.03), brows=-8)


def crowd(prefix, n, area_xy, facing, rnd, hats=("party", None, None, "beanie"), scale=1.0):
    (x0, x1), (y0, y1) = area_xy
    for k in range(n):
        L.character(f"{prefix}{k}", skin=rnd.randrange(5),
                    shirt=rnd.choice([(0.85, 0.2, 0.3), (0.2, 0.4, 0.85), (0.95, 0.75, 0.15),
                                      (0.3, 0.7, 0.35), (0.9, 0.9, 0.92), (0.55, 0.3, 0.75)]),
                    pants=rnd.choice([(0.1, 0.12, 0.25), (0.2, 0.2, 0.22), (0.35, 0.25, 0.15)]),
                    hair=rnd.choice([(0.06, 0.04, 0.03), (0.35, 0.2, 0.08), (0.8, 0.6, 0.3)]),
                    hair_style=rnd.choice(["short", "puffy", "long"]),
                    hat=rnd.choice(hats), hat_color=rnd.choice([(0.95, 0.4, 0.6), (0.3, 0.8, 0.95)]),
                    loc=(rnd.uniform(x0, x1), rnd.uniform(y0, y1), 0),
                    rot_z=facing + rnd.uniform(-0.4, 0.4),
                    pose=rnd.choice(["idle", "idle", "cheer", "walk"]), scale=scale)


# --------------------------------------------------------------------------- shots
def shot_hook(a):
    """0-4 s: drone view over the town, text ribbons flow through the streets like rivers."""
    L.night_sky(1.0)
    L.moonlight(0.6)
    L.town(length=120)
    L.moon((-60, 330, 70), r=22)
    rnd = random.Random(1)
    crowd("walker", 14, ((-6.5, 6.5), (5, 70)), 0.0, rnd, hats=(None, None, "beanie"))
    L.camera((3, -16, 24), (0, 38, 2), lens=22, name="cam_hook")


def shot_zack(a):
    """4-6 s: 'Zack. Zeilenbruch.' - the hero chops the endless ribbon into lines."""
    L.night_sky(1.0)
    L.moonlight(0.4)
    L.town(length=90, ribbons=False)
    L.character("ich", loc=(-1.0, 6, 0.0), pose="chop", mouth="open", extras=("notebook",), **HERO)
    # endless ribbon flows in from the left ... and after the chop it is stacked as verse lines
    tile = 0.42 * 4096 / 192
    L.ribbon("flow_in", [(-13 + i * 0.35, 4.9 + 0.02 * i, 2.05 + math.sin(i * 0.35) * 0.08)
                         for i in range(31)], width=0.42, tile=tile, emit=0.7, upright=True)
    for k, (z, tilt) in enumerate(((2.75, 0.04), (2.15, -0.05), (1.55, 0.03))):
        pts = [(0.3 + i * 0.3, 4.75, z + tilt * i) for i in range(6)]   # text continues line to line
        L.ribbon(f"verse{k}", pts, width=0.42, tile=tile, emit=0.7, upright=True, u0=k * 1.5 / tile)
    L.area("key", (2.5, 0.5, 4.5), (0, 6, 2.3), 450, (1.0, 0.85, 0.75), 2.5)
    L.area("rim_pink", (-3.5, 9, 4), (0, 6, 2.3), 600, (1.0, 0.3, 0.7), 2)
    L.area("rim_cyan", (3.5, 9, 3.5), (0, 6, 2.3), 500, (0.3, 0.8, 1.0), 2)
    L.camera((0.2, -1.4, 1.6), (-0.3, 6, 2.15), lens=38, fstop=2.2, name="cam_zack")


def shot_dach(a):
    """20-25 s: every night on the roof. One moon, one pen."""
    L.night_sky(1.2)
    L.moonlight(0.35, rot=(70, 0, 200))
    L.town(length=110, posters=False)
    tower = (-22, 30)
    L.box("tower", (8, 8, 13), (tower[0], tower[1], 6.5), L.mat((0.55, 0.5, 0.68), 0.85), 0.08)
    L.box("tower_rim", (8.3, 8.3, 0.35), (tower[0], tower[1], 13.15), L.mat((0.35, 0.3, 0.45), 0.8),
          0.05)
    hero = (-18.45, 30, 13.3 - 0.95)
    L.character("ich", loc=hero, rot_z=math.pi / 2, pose="write_sit",
                extras=("notebook", "pen"), mouth="flat", **HERO)
    L.moon((300, 130, 110), r=30, strength=7)
    L.area("moon_rim", (-8, 34, 20), (-18.4, 30, 14), 500, (0.75, 0.82, 1.0), 6)
    L.point("lamp_roof", (-21, 27.5, 14.4), 80, (1.0, 0.75, 0.5), 0.2)
    cam = (-23, 27.5, 15.4)
    L.camera(cam, (-10, 33, 13), lens=30, fstop=2.8,
             focus=(L.Vector((hero[0], hero[1], 14.2)) - L.Vector(cam)).length, name="cam_dach")


def shot_buehne(a):
    """57-70 s: the poetry contest, the poem appears on the screen."""
    L.night_sky(0.8)
    L.moonlight(0.25)
    sx = 0
    L.box("ground", (200, 200, 0.2), (0, 0, -0.1), L.mat((0.05, 0.12, 0.06), 0.9), 0)
    L.box("stage", (14, 7, 1.2), (sx, 0, 0.6), L.mat((0.12, 0.1, 0.16), 0.5), 0.05)
    L.box("stage_edge", (14.1, 0.25, 0.25), (sx, -3.5, 1.2), L.mat((1.0, 0.75, 0.3), 0.3, emit=4), 0.03)
    L.plane("screen", 10.2, 5.74, (sx, 3.2, 6.5), L.image_mat("poem_screen.png", emit=1.6, repeat=False))
    L.box("screen_frame", (10.6, 0.3, 6.1), (sx, 3.4, 6.5), L.mat((0.03, 0.03, 0.04), 0.4), 0.05)
    L.plane("banner", 7.0, 1.75, (sx, 3.1, 10.3), L.image_mat("sign_wettstreit.png", emit=1.2,
                                                                repeat=False))
    for side in (-1, 1):
        L.box(f"truss{side}", (0.35, 0.35, 11.6), (sx + side * 6.6, 3.0, 5.8), L.mat((0.2, 0.2, 0.22), 0.3,
                                                                                 metal=0.8), 0.02)
    L.box("truss_top", (13.6, 0.35, 0.35), (sx, 3.0, 11.5), L.mat((0.2, 0.2, 0.22), 0.3, metal=0.8), 0.02)
    L.character("ich", loc=(sx, -1.2, 1.2), pose="mic", extras=("mic",), mouth="open", **HERO)
    # jury from Reimhausen (purple), at a desk left of the stage
    L.box("jury_desk", (6, 1.2, 1.3), (sx - 10.5, -2, 0.65), L.mat((0.35, 0.18, 0.55), 0.5), 0.05)
    L.plane("jury_sign", 3.6, 0.9, (sx - 10.5, -2.65, 0.75), L.image_mat("sign_reimhausen.png", emit=0.8,
                                                                          repeat=False))
    for k in range(3):
        L.character(f"jury{k}", skin=[0, 2, 4][k], shirt=(0.5, 0.25, 0.75), pants=(0.25, 0.15, 0.4),
                    hat="beret", hat_color=(0.4, 0.15, 0.6), brows=10, mouth="flat",
                    loc=(sx - 12.3 + k * 1.8, -1.0, 0), rot_z=D(-35), scale=0.95)
    rnd = random.Random(7)
    crowd("fan", 26, ((-7, 7), (-14, -6.5)), math.pi, rnd)
    L.string_lights("lights_a", (-9, -16, 7), (9, -14, 7.5), n=22)
    L.string_lights("lights_b", (-9, -10, 7.5), (9, -8, 7.2), n=22)
    L.spot("spot_pink", (-7, -9, 9), (sx, -1.2, 2.4), 3500, (1.0, 0.35, 0.7), 22)
    L.spot("spot_cyan", (7, -9, 9), (sx, -1.2, 2.4), 3000, (0.35, 0.8, 1.0), 22)
    L.spot("spot_key", (0, -12, 6), (sx, -1.2, 2.6), 2200, (1.0, 0.9, 0.8), 14)
    L.camera((1.2, -17.5, 2.9), (sx, 0, 5.2), lens=30, fstop=4, focus=16.5, name="cam_buehne")


def shot_baecker(a):
    """11-15 s: the baker thinks rhyming is poetry. 'Brot - rot - Not.'"""
    L.night_sky(1.0)
    L.moonlight(0.4)
    L.town(length=60, ribbons=False, posters=False)
    L.box("shop", (6, 0.4, 3.4), (0, 9.2, 1.7), L.mat((0.95, 0.88, 0.7), 0.8), 0.05)
    L.box("shopwin", (4.4, 0.45, 1.6), (0, 9.15, 1.6), L.mat((1.0, 0.8, 0.5), 0.4, emit=1.2), 0.02)
    L.plane("shopsign", 4.2, 1.08, (0, 8.9, 3.9), L.image_mat("sign_baecker.png", emit=0.9, repeat=False))
    L.plane("rhyme", 4.4, 0.99, (0, 7.2, 5.3), L.image_mat("sign_brot.png", emit=1.2, repeat=False))
    L.character("baecker", skin=4, shirt=(0.95, 0.95, 0.95), pants=(0.25, 0.25, 0.3), hat="chef",
                extras=("apron", "bread"), pose="present", mouth="smile", brows=12,
                hair=(0.55, 0.35, 0.15), loc=(0, 7.4, 0))
    L.area("key", (2.5, 2, 5), (0, 7.4, 2.3), 500, (1.0, 0.88, 0.75), 3)
    L.area("rim", (-3, 10, 4), (0, 7.4, 2.3), 500, (1.0, 0.4, 0.7), 2)
    L.camera((0.4, 0.2, 2.2), (0, 7.4, 3.0), lens=30, fstop=2.8, name="cam_baecker")


SHOTS = {"hook": shot_hook, "zack": shot_zack, "baecker": shot_baecker, "dach": shot_dach,
         "buehne": shot_buehne}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", default="all", help=f"one of {list(SHOTS)} or all")
    ap.add_argument("--pct", type=int, default=50, help="resolution percent of 1080x1920")
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--gpu", action="store_true", help="use the graphics card if available (home)")
    ap.add_argument("--save-blend", action="store_true", help="also save a .blend to open in Blender")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name in (SHOTS if a.shot == "all" else [a.shot]):
        t = time.time()
        L.reset()
        SHOTS[name](a)
        L.render_settings(pct=a.pct, samples=a.samples)
        dev = L.gpu_if_available() if a.gpu else "CPU"
        if a.save_blend:
            import bpy
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
        L.render_still(out / f"{name}.png")
        print(f"[lookdev] {name}: {time.time() - t:.1f}s on {dev} -> {out / name}.png", flush=True)


if __name__ == "__main__":
    main()
