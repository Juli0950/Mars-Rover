"""The whole explainer video: 7 sets, 26 shots, captions, term labels, voice + sound effects.

Everything is timed from the voiceover (blender/timing.py). One .blend file holds one scene per
set plus an EDIT scene whose sequencer cuts the shots together and adds the captions.

At home (fast, graphics card):
    blender -b -P blender/video.py -- --render --gpu            # 1) frames  -> renders/frames/
    blender -b -P blender/video.py -- --encode                  # 2) video   -> renders/erklaervideo.mp4
Pass 1 can be stopped and restarted: finished frames are skipped.

Cloud check (low quality, every 12th frame):
    python3 blender/video.py --render --preview
"""
from __future__ import annotations

import argparse
import math
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib as L  # noqa: E402
from lib import D  # noqa: E402
from timing import FPS, Timing  # noqa: E402

import bpy  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(__file__).resolve().parent / "assets" / "fonts"
AUDIO = ROOT / "audio"
OUT = ROOT / "renders"

T = Timing()
N = T.frames

HERO = dict(skin=1, shirt=(0.08, 0.5, 0.52), pants=(0.1, 0.12, 0.25), hat="beanie",
            hat_color=(0.95, 0.45, 0.15), hair=(0.06, 0.04, 0.03), brows=-8)
MAYOR = dict(skin=3, shirt=(0.2, 0.4, 0.85), pants=(0.15, 0.15, 0.2), hat="tophat",
             extras=("sash",), mouth="open", brows=6)
SIT = {"legL": (-90, 0, 4), "legR": (-90, 0, -4)}


def pose(*parts, **kw):
    out = {}
    for p in parts:
        out.update(L.POSES[p] if isinstance(p, str) else p)
    out.update(kw)
    return out


# --------------------------------------------------------------------------- shot list
@dataclass
class Shot:
    id: str
    set: str
    phrase: str
    nth: int = 1
    f0: int = 0
    f1: int = 0


SHOTS = [
    Shot("s01_hook", "town", "In dieser Stadt"),
    Shot("s02_zack", "zack", "Außer mir"),
    Shot("s03_strasse", "town", "Hier gibt's keine Zeilen"),
    Shot("s04_buergermeister", "mayor", "Der Bürgermeister redet"),
    Shot("s05_zettel", "town", "Einkaufszettel"),
    Shot("s06_baecker", "baker", "Und der Bäcker glaubt"),
    Shot("s07_vers", "zack", "Falsch"),
    Shot("s08_dach_totale", "roof", "Ich Ich sitze"),
    Shot("s09_dach_schreiben", "roof", "Ein Mond ein Stift"),
    Shot("s10_motive", "roof", "Mond Nacht Einsamkeit"),
    Shot("s11_thema", "town", "Mein Thema"),
    Shot("s12_stoff", "roof", "Und ein Stoff"),
    Shot("s12b_buecher", "roof", "Den haben meist nur"),
    Shot("s13_ich", "roof", "In meinem Gedicht sagt"),
    Shot("s13b_rolle", "roof", "Das ist das lyrische Ich"),
    Shot("s14_du", "town", "Und wen es mit"),
    Shot("s15_wettstreit", "stage", "Dann kam der große"),
    Shot("s16_roman", "stage", "Unsere Stadt reichte"),
    Shot("s17_vortreten", "stage", "Ich trat vor"),
    Shot("s18_gedicht", "stage", "Der Mond hängt tief"),
    Shot("s18b_lesen", "stage", "dir Verse die du"),
    Shot("s18c_zeile", "stage", "Allein Doch jede"),
    Shot("s19_erklaerung", "stage", "Satz und Zeile enden"),
    Shot("s19b_formen", "stage", "Die kann frei sein"),
    Shot("s20_stille", "stage", "Stille"),
    Shot("s20b_jury", "stage", "Dann stand ganz"),
    Shot("s21_frage", "stage", "Der Bürgermeister fragte"),
    Shot("s22_antwort", "stage", "Ich sagte"),
    Shot("s23_morgen", "morning", "Am nächsten Morgen"),
]
for i, s in enumerate(SHOTS):
    s.f0 = 1 if i == 0 else T.f(s.phrase, s.nth, offset=-0.06)
for a, b in zip(SHOTS, SHOTS[1:]):
    a.f1 = b.f0 - 1
SHOTS[-1].f1 = N
SH = {s.id: s for s in SHOTS}

TERMS = [  # (label, definition, phrase, box colour)
    ("VERS", "Zeile im Gedicht – sie macht das Gedicht zum Gedicht", "der Vers", (0.95, 0.27, 0.55)),
    ("MOTIV", "typischer Baustein, noch ohne Ort, Zeit, Person", "Motive", (0.13, 0.62, 0.64)),
    ("THEMA", "Grundgedanke des Textes", "Mein Thema", (0.98, 0.55, 0.12)),
    ("STOFF", "erzählbare Handlung mit Personen, Orten, Zeiten", "Und ein Stoff", (0.45, 0.3, 0.85)),
    ("LYRISCHES ICH", "spricht im Gedicht – ist nicht der Autor", "lyrische Ich", (0.13, 0.62, 0.64)),
    ("LYRISCHES DU", "das Gegenüber, das angesprochen wird", "lyrische Du", (0.95, 0.27, 0.55)),
    ("ZEILENSTIL", "Satzende = Versende", "Zeilenstil", (0.98, 0.72, 0.1)),
    ("ENJAMBEMENT", "der Satz springt in den nächsten Vers", "Enjambement", (0.95, 0.27, 0.55)),
    ("STROPHE", "mehrere Verse als Einheit", "Eine Strophe", (0.13, 0.62, 0.64)),
]


def cam_for(shot, lens=35, fstop=None, focus=None):
    c = L.camera((0, 0, 0), (0, 1, 0), lens=lens, fstop=fstop, focus=focus, name=f"cam_{shot.id}")
    return c


def cam_move(shot, a, b, lens=(35, 35), fstop=None, focus=None):
    """Camera from a=(loc, target) to b=(loc, target) over the shot (eased)."""
    c = cam_for(shot, lens[0], fstop, focus)
    L.key_cam(c, shot.f0, a[0], a[1], lens[0])
    L.key_cam(c, shot.f1, b[0], b[1], lens[1])
    return c


def person(name, rnd, **kw):
    base = dict(skin=rnd.randrange(5),
                shirt=rnd.choice([(0.85, 0.2, 0.3), (0.2, 0.4, 0.85), (0.95, 0.75, 0.15),
                                  (0.3, 0.7, 0.35), (0.9, 0.9, 0.92), (0.55, 0.3, 0.75)]),
                pants=rnd.choice([(0.1, 0.12, 0.25), (0.2, 0.2, 0.22), (0.35, 0.25, 0.15)]),
                hair=rnd.choice([(0.06, 0.04, 0.03), (0.35, 0.2, 0.08), (0.8, 0.6, 0.3)]),
                hair_style=rnd.choice(["short", "puffy", "long"]),
                hat=rnd.choice([None, None, "beanie", "party"]),
                hat_color=rnd.choice([(0.95, 0.4, 0.6), (0.3, 0.8, 0.95), (0.95, 0.8, 0.2)]))
    base.update(kw)
    return L.character(name, **base)


def gesture(name, f0, f1, poses, every=14):
    f, k = f0, 0
    while f <= f1:
        L.apply_pose(name, poses[k % len(poses)], frame=f)
        f += every
        k += 1


# --------------------------------------------------------------------------- sets
def set_town():
    L.new_set("set_town", N)
    L.night_sky(1.0)
    L.moonlight(0.6)
    L.town(length=130, ribbon_flow=0.0016)
    L.moon((-60, 330, 70), r=22)
    rnd = random.Random(1)
    for k in range(12):
        side = rnd.choice((-1, 1))
        x, y0 = side * rnd.uniform(5.2, 6.2), rnd.uniform(-2, 70)
        y1 = y0 + rnd.choice((-1, 1)) * 45
        nm = f"town_walker{k}"
        person(nm, rnd, loc=(x, y0, 0.16))
        L.walk(nm, 1, N, (x, y0, 0.16), (x, y1, 0.16), step_frames=9)
    cams = {}
    s = SH["s01_hook"]
    cams[s.id] = cam_move(s, ((3, -16, 24), (0, 38, 2)), ((1.5, 2, 15), (0, 48, 2)), lens=(22, 24))
    s = SH["s03_strasse"]
    cams[s.id] = cam_move(s, ((2.0, 4, 1.7), (0, 40, 1.2)), ((1.4, 13, 1.5), (-0.5, 48, 1.2)), lens=(28, 28))
    # shopping list two metres long
    person("town_kunde", random.Random(5), loc=(3.2, 22, 0.03), pose="present", mouth="open",
           hat=None, hair_style="long")
    paper = L.image_mat("ribbon.png", emit=0.6)
    L.ribbon("einkaufszettel", [(3.2, 21.15, 1.85), (3.2, 21.0, 1.1), (3.2, 20.85, 0.25), (3.2, 20.5, 0.06),
                                (3.2, 19.6, 0.05), (3.25, 18.7, 0.05), (3.15, 18.2, 0.05)],
             width=0.45, tile=0.45 * 4096 / 192, material=paper)
    s = SH["s05_zettel"]
    cams[s.id] = cam_move(s, ((2.4, 15.0, 2.5), (3.2, 21.5, 1.3)), ((2.9, 17.0, 2.0), (3.2, 21.5, 1.6)),
                          lens=(32, 34), fstop=2.8, focus=6.0)
    # the person who leaves (Thema, lyrisches Du)
    person("town_geher", random.Random(9), loc=(-1.0, 14, 0.03), extras=("suitcase",), hat="beanie",
           hat_color=(0.3, 0.8, 0.95), shirt=(0.85, 0.2, 0.3))
    s11, s14 = SH["s11_thema"], SH["s14_du"]
    L.walk("town_geher", s11.f0, s11.f1, (-1.0, 14, 0.03), (-1.0, 21, 0.03))
    stop = T.f("hier den Menschen")
    L.walk("town_geher", s11.f1 + 1, stop, (-1.0, 21, 0.03), (-1.0, 37, 0.03))
    root = bpy.data.objects["town_geher"]
    L.key_loc(root, stop + 2, rot_z=math.pi)
    L.key_loc(root, stop + 12, rot_z=0.0)               # turns around: "du"
    cams[s11.id] = cam_move(s11, ((0.6, 6.5, 2.0), (-1, 30, 2.2)), ((0.5, 8.5, 2.0), (-1, 30, 2.2)), lens=(35, 35))
    cams[s14.id] = cam_move(s14, ((1.2, 7.0, 1.4), (-3, 60, 9)), ((1.0, 10.0, 1.45), (-3, 60, 9)),
                            lens=(50, 55))
    return cams


def set_zack():
    L.new_set("set_zack", N)
    L.night_sky(1.0)
    L.moonlight(0.4)
    L.town(length=90, ribbons=False, trees=25)
    L.character("zack_ich", loc=(-1.0, 6, 0.03), pose="idle", mouth="open", extras=("notebook",), **HERO)
    tile = 0.42 * 4096 / 192
    L.ribbon("flow_in", [(-13 + i * 0.35, 4.9 + 0.02 * i, 2.05 + math.sin(i * 0.35) * 0.08)
                         for i in range(31)], width=0.42, tile=tile, emit=0.7, upright=True, flow=0.0045)
    s2, s7 = SH["s02_zack"], SH["s07_vers"]
    fz = T.f("Zack Zeilenbruch")
    verses = []
    for k, (z, tilt) in enumerate(((2.75, 0.04), (2.15, -0.05), (1.55, 0.03))):
        pts = [(0.3 + i * 0.3, 4.75, z + tilt * i) for i in range(6)]
        v = L.ribbon(f"verse{k}", pts, width=0.42, tile=tile, emit=0.7, upright=True, u0=k * 1.5 / tile)
        L.show_between(v, fz + 2 + 2 * k)
        verses.append(v)
    L.area("key", (2.5, 0.5, 4.5), (0, 6, 2.3), 450, (1.0, 0.85, 0.75), 2.5)
    L.area("rim_pink", (-3.5, 9, 4), (0, 6, 2.3), 600, (1.0, 0.3, 0.7), 2)
    L.area("rim_cyan", (3.5, 9, 3.5), (0, 6, 2.3), 500, (0.3, 0.8, 1.0), 2)
    L.pose_keys("zack_ich", [(s2.f0, "idle"), (fz - 7, "chop"), (fz + 1, "chop_down"), (s2.f1, "chop_down")])
    ff, fv = T.f("Falsch"), T.f("der Vers")
    shake = [(ff + k * 3, pose("idle", head=(0, 0, a))) for k, a in enumerate((0, 18, -18, 14, -8, 0))]
    L.pose_keys("zack_ich", [(s7.f0, "idle"), *shake, (fv - 4, "idle"),
                             (fv + 3, pose("idle", armR=(0, -88, 0), head=(0, 0, -20))),
                             (s7.f1, pose("idle", armR=(0, -88, 0), head=(0, 0, -20)))])
    cams = {s2.id: cam_move(s2, ((0.2, -1.4, 1.6), (-0.3, 6, 2.15)), ((0.1, 0.4, 1.75), (-0.2, 6, 2.2)),
                            lens=(38, 38), fstop=2.2, focus=7.0),
            s7.id: cam_move(s7, ((3.4, 0.3, 2.0), (-0.1, 5.6, 2.1)), ((2.9, 1.4, 2.0), (-0.1, 5.6, 2.1)),
                            lens=(32, 32), fstop=2.8, focus=6.0)}
    return cams


def set_mayor():
    L.new_set("set_mayor", N)
    L.night_sky(1.0)
    L.moonlight(0.5)
    L.town(length=70, ribbons=False, posters=False, trees=20)
    L.box("podium", (2.6, 1.8, 1.2), (0, 24, 0.6), L.mat((0.45, 0.12, 0.16), 0.5), 0.06)
    L.plane("rede_poster", 3.2, 4.8, (0, 26.5, 3.6), L.image_mat("poster_mayor.png", emit=0.5, repeat=False))
    L.character("mayor_bm", loc=(0, 24, 1.2), pose="speech", **MAYOR)
    pts = [(0.75, 23.1, 1.95), (0.95, 22.7, 1.3), (1.15, 22.3, 0.6), (1.3, 21.8, 0.07)]
    pts += [(1.3 + math.sin(i * 0.35) * 1.4, 21.8 - i * 0.5, 0.06) for i in range(1, 30)]
    L.ribbon("rede", pts, width=0.5, tile=0.5 * 4096 / 192, emit=0.6, flow=0.004)
    rnd = random.Random(3)
    for k in range(9):
        person(f"mayor_fan{k}", rnd, loc=(rnd.uniform(-4, 4), rnd.uniform(14, 19), 0.03),
               rot_z=math.pi + rnd.uniform(-0.3, 0.3))
    L.area("key", (3, 18, 6), (0, 24, 2.5), 700, (1.0, 0.85, 0.7), 3)
    L.area("rim", (-3, 28, 5), (0, 24, 2.5), 500, (1.0, 0.4, 0.7), 2)
    s = SH["s04_buergermeister"]
    gesture("mayor_bm", s.f0, s.f1, ["speech", pose(armR=(-60, -30, 0), armL=(-100, 25, 0), head=(-6, 0, 8)),
                                     pose("speech", head=(-4, 0, -8))], every=12)
    return {s.id: cam_move(s, ((2.5, 7.0, 3.7), (0, 24, 2.9)), ((1.0, 11.5, 3.9), (0, 24, 3.2)), lens=(30, 45))}


def set_baker():
    L.new_set("set_baker", N)
    L.night_sky(1.0)
    L.moonlight(0.4)
    L.town(length=60, ribbons=False, posters=False, trees=15)
    L.box("shop", (6, 0.4, 3.4), (0, 9.2, 1.7), L.mat((0.95, 0.88, 0.7), 0.8), 0.05)
    L.box("shopwin", (4.4, 0.45, 1.6), (0, 9.15, 1.6), L.mat((1.0, 0.8, 0.5), 0.4, emit=1.2), 0.02)
    L.plane("shopsign", 4.2, 1.08, (0, 8.9, 3.9), L.image_mat("sign_baecker.png", emit=0.9, repeat=False))
    rhyme = L.plane("rhyme", 3.3, 0.74, (0, 7.2, 5.0), L.image_mat("sign_brot.png", emit=1.2, repeat=False))
    L.character("baker_b", skin=4, shirt=(0.95, 0.95, 0.95), pants=(0.25, 0.25, 0.3), hat="chef",
                extras=("apron", "bread"), pose="present", mouth="smile", brows=12,
                hair=(0.55, 0.35, 0.15), loc=(0, 7.4, 0.03))
    L.area("key", (2.5, 2, 5), (0, 7.4, 2.3), 500, (1.0, 0.88, 0.75), 3)
    L.area("rim", (-3, 10, 4), (0, 7.4, 2.3), 500, (1.0, 0.4, 0.7), 2)
    s = SH["s06_baecker"]
    fb = T.f("Brot rot Not")
    L.key_scale(rhyme, 1, 0.0)
    L.key_scale(rhyme, fb - 1, 0.0)
    L.key_scale(rhyme, fb + 4, 1.15)
    L.key_scale(rhyme, fb + 8, 1.0)
    gesture("baker_b", s.f0, s.f1, ["present", pose("present", head=(-6, 0, 10)),
                                    pose("present", head=(-10, 0, -10))], every=10)
    return {s.id: cam_move(s, ((0.4, 0.2, 2.2), (0, 7.4, 3.0)), ((0.3, 2.4, 2.4), (0, 7.4, 3.3)),
                           lens=(30, 32), fstop=2.8, focus=6.5)}


def set_roof():
    L.new_set("set_roof", N)
    L.night_sky(1.2)
    L.moonlight(0.35, rot=(70, 0, 200))
    L.town(length=110, posters=False, ribbon_flow=0.0016)
    L.box("tower", (8, 8, 13), (-22, 30, 6.5), L.mat((0.55, 0.5, 0.68), 0.85), 0.08)
    L.box("tower_rim", (8.3, 8.3, 0.35), (-22, 30, 13.15), L.mat((0.35, 0.3, 0.45), 0.8), 0.05)
    hero_loc = (-18.45, 30, 12.35)
    L.character("roof_ich", loc=hero_loc, rot_z=math.pi / 2, pose="write_sit", extras=("notebook", "pen"),
                mouth="flat", **HERO)
    L.moon((300, 130, 110), r=30, strength=7)
    L.area("moon_rim", (-8, 34, 20), (-18.4, 30, 14), 500, (0.75, 0.82, 1.0), 6)
    L.area("hero_fill", (-14.5, 31, 15.5), (-18.4, 30, 13.8), 220, (1.0, 0.85, 0.7), 2)
    L.point("lamp_roof", (-21, 27.5, 14.4), 80, (1.0, 0.75, 0.5), 0.2)
    # books: novel, novella, ballad
    books = [L.book(f"buch_{n}", f"book_{n}.png", (-19.0, 31.4 + 0.95 * k, 13.33), rot=(0, 0, 90))
             for k, n in enumerate(("roman", "novelle", "ballade"))]
    # the role (lyrisches Ich): a translucent copy of the hero
    L.character("roof_rolle", loc=(-20.3, 28.0, 13.33), rot_z=math.pi / 2 + 0.3, pose="idle", mouth="smile", **HERO)
    L.ghostify("roof_rolle", L.ghost_mat())
    fi = T.f("lyrische Ich")
    L.show_between(bpy.data.objects["roof_rolle"], fi)
    rolle = bpy.data.objects["roof_rolle"]
    fn, fnn = T.f("Sie kann mir nahe"), T.f("aber sie ist nicht")
    L.key_loc(rolle, fn, (-20.3, 28.0, 13.33))
    L.key_loc(rolle, fn + 14, (-19.6, 28.9, 13.33))
    L.key_loc(rolle, fnn, (-19.6, 28.9, 13.33))
    L.key_loc(rolle, fnn + 14, (-20.6, 27.4, 13.33))

    cams = {}
    s8, s9, s10 = SH["s08_dach_totale"], SH["s09_dach_schreiben"], SH["s10_motive"]
    s12, s12b, s13, s13b = SH["s12_stoff"], SH["s12b_buecher"], SH["s13_ich"], SH["s13b_rolle"]
    cams[s8.id] = cam_move(s8, ((-30, 22, 19), (-10, 30, 14)), ((-27, 24.5, 17.5), (-10, 30, 14)), lens=(28, 28))
    cams[s9.id] = cam_move(s9, ((-24.2, 26.6, 15.9), (-10, 33, 13)), ((-23.6, 27.1, 15.7), (-10, 33, 13)),
                           lens=(30, 30), fstop=2.8, focus=7.0)
    cams[s10.id] = cam_move(s10, ((-21.5, 29.0, 14.6), (300, 130, 110)), ((-24.6, 26.4, 16.1), (-11, 33, 12.6)),
                            lens=(85, 28))
    front = ((-14.0, 31.0, 15.0), (-18.4, 30, 14.15))
    cams[s12.id] = cam_move(s12, front, ((-14.4, 30.9, 14.95), (-18.4, 30, 14.15)), lens=(32, 34), fstop=2.8,
                            focus=4.5)
    cams[s12b.id] = cam_move(s12b, ((-13.6, 32.35, 14.4), (-19.0, 32.35, 13.95)),
                             ((-14.2, 32.35, 14.3), (-19.0, 32.35, 14.0)), lens=(30, 30))
    cams[s13.id] = cam_move(s13, ((-14.3, 31.7, 15.0), (-18.4, 30, 14.2)), ((-14.8, 31.4, 14.9), (-18.4, 30, 14.2)),
                            lens=(34, 36), fstop=2.8, focus=4.4)
    cams[s13b.id] = cam_move(s13b, ((-14.8, 27.4, 15.0), (-19.4, 29.2, 14.0)),
                             ((-15.5, 27.9, 14.8), (-19.4, 29.2, 14.0)), lens=(30, 32))

    # hero animation: writing, pen-chop on the 2nd "Zack", shrug, head shake on "Nein"
    write = [pose(SIT, armR=(-62, 0, 8), armL=(-55, 0, -12), head=(16, 0, 0)),
             pose(SIT, armR=(-56, 0, 20), armL=(-55, 0, -12), head=(16, 0, 4))]
    gesture("roof_ich", s8.f0, s10.f1, write, every=6)
    fz2 = T.f("Zack Zeilenbruch", 2)
    L.pose_keys("roof_ich", [(fz2 - 6, pose(SIT, armR=(-150, 0, 0), armL=(-55, 0, -12), head=(0, 0, 0))),
                             (fz2 + 1, pose(SIT, armR=(-60, 0, 5), armL=(-55, 0, -12), head=(10, 0, 0)))])
    fh = T.f("Hat mein Gedicht nicht")
    L.pose_keys("roof_ich", [(s12.f0, pose(SIT, armR=(-40, 0, 10), armL=(-40, 0, -10))),
                             (fh, pose(SIT, armR=(-40, 0, 10), armL=(-40, 0, -10))),
                             (fh + 6, pose(SIT, armL=(-20, 45, 0), armR=(-20, -45, 0), head=(0, 10, 0))),
                             (s13.f0 - 1, pose(SIT, armL=(-20, 45, 0), armR=(-20, -45, 0), head=(0, 10, 0)))])
    fno = T.f("Nein")
    L.pose_keys("roof_ich", [(s13.f0, pose(SIT, armR=(-40, 0, 10), armL=(-40, 0, -10)))] +
                [(fno + k * 3, pose(SIT, armR=(-40, 0, 10), armL=(-40, 0, -10), head=(0, 0, a)))
                 for k, a in enumerate((0, 16, -16, 12, 0))])
    fbal = T.f("die Ballade")
    bal = books[2]
    L.key_loc(bal, fbal, (-19.0, 31.4 + 1.9, 13.33))
    L.key_loc(bal, fbal + 5, (-19.0, 31.4 + 1.9, 13.75))
    L.key_loc(bal, fbal + 10, (-19.0, 31.4 + 1.9, 13.4))
    L.key_scale(bal, fbal, 1.0)
    L.key_scale(bal, fbal + 5, 1.25)
    L.key_scale(bal, fbal + 12, 1.15)
    return cams


def set_stage():
    L.new_set("set_stage", N)
    L.night_sky(0.8)
    L.moonlight(0.25)
    L.box("ground", (200, 200, 0.2), (0, 0, -0.1), L.mat((0.05, 0.12, 0.06), 0.9), 0)
    L.box("stage", (14, 7, 1.2), (0, 0, 0.6), L.mat((0.12, 0.1, 0.16), 0.5), 0.05)
    L.box("stage_edge", (14.1, 0.25, 0.25), (0, -3.5, 1.2), L.mat((1.0, 0.75, 0.3), 0.3, emit=4), 0.03)
    L.box("screen_frame", (10.6, 0.3, 6.1), (0, 3.45, 6.5), L.mat((0.03, 0.03, 0.04), 0.4), 0.05)
    L.plane("screen_base", 10.2, 5.74, (0, 3.24, 6.5), L.mat((0.055, 0.07, 0.17), 0.5, emit=1.0))
    L.plane("banner", 7.0, 1.75, (0, 3.1, 10.3), L.image_mat("sign_wettstreit.png", emit=1.2, repeat=False))
    for side in (-1, 1):
        L.box(f"truss{side}", (0.35, 0.35, 11.6), (side * 6.6, 3.0, 5.8),
              L.mat((0.2, 0.2, 0.22), 0.3, metal=0.8), 0.02)
    L.box("truss_top", (13.6, 0.35, 0.35), (0, 3.0, 11.5), L.mat((0.2, 0.2, 0.22), 0.3, metal=0.8), 0.02)
    # poem screen: lines appear one by one, then the annotations
    steps = [("poem_lines_1.png", "Der Mond hängt tief"), ("poem_lines_2.png", "Du gehst Ich bleibe"),
             ("poem_lines_3.png", "dir Verse die du"), ("poem_lines_4.png", "Allein Doch jede"),
             ("poem_annot_1.png", "Zeilenstil"), ("poem_annot_2.png", "Enjambement"),
             ("poem_annot_3.png", "Eine Strophe"), ("poem_annot_4.png", "Sonett")]
    frames = [T.f(p) for _, p in steps] + [None]
    for k, (png, _) in enumerate(steps):
        pl = L.plane(f"screen_{k}", 10.2, 5.74, (0, 3.2 - 0.002 * k, 6.5),
                     L.image_mat(png, emit=1.6, repeat=False))
        L.show_between(pl, frames[k], frames[k + 1])
    # people
    L.character("stage_ich", loc=(6.0, -1.0, 1.2), rot_z=math.pi / 2, pose="idle", extras=("mic",),
                mouth="smile", **HERO)
    L.character("stage_bm", loc=(-6.3, -1.2, 1.2), pose="idle", **MAYOR)
    L.box("jury_desk", (6, 1.2, 1.3), (-10.5, -2, 0.65), L.mat((0.35, 0.18, 0.55), 0.5), 0.05)
    L.plane("jury_sign", 3.6, 0.9, (-10.5, -2.65, 0.75), L.image_mat("sign_reimhausen.png", emit=0.8, repeat=False))
    for k in range(3):
        L.character(f"stage_jury{k}", skin=[0, 2, 4][k], shirt=(0.5, 0.25, 0.75), pants=(0.25, 0.15, 0.4),
                    hat="beret", hat_color=(0.4, 0.15, 0.6), brows=10, mouth="flat",
                    loc=(-12.3 + k * 1.8, -1.0, -0.25), rot_z=D(-20), scale=0.95,
                    pose=pose(SIT, armL=(-60, 0, 0), armR=(-60, 0, 0)))
    rnd = random.Random(7)
    for k in range(26):
        person(f"stage_fan{k}", rnd, loc=(rnd.uniform(-7, 7), rnd.uniform(-14, -6.5), 0),
               rot_z=math.pi + rnd.uniform(-0.4, 0.4), pose=rnd.choice(["idle", "idle", "cheer"]))
    L.string_lights("lights_a", (-9, -21, 7), (9, -19, 7.5), n=22)
    L.string_lights("lights_b", (-9, -17, 7.6), (9, -15.5, 7.4), n=22)
    L.area("jury_light", (-8.5, -6.5, 5.0), (-10.5, -1, 2.2), 650, (1.0, 0.85, 0.75), 3)
    L.spot("spot_pink", (-7, -9, 9), (0, -1.2, 2.4), 3500, (1.0, 0.35, 0.7), 22)
    L.spot("spot_cyan", (7, -9, 9), (0, -1.2, 2.4), 3000, (0.35, 0.8, 1.0), 22)
    L.spot("spot_key", (0, -12, 6), (0, -1.2, 2.6), 2200, (1.0, 0.9, 0.8), 14)
    # the giant novel drops onto the stage
    roman = L.book("stage_roman", "book_roman400.png", (-3.6, -0.3, 9.5), size=(3.2, 1.0, 2.3), emit=0.5)
    fr = T.f("einen Roman ein")
    L.key_loc(roman, 1, (-3.6, -0.3, 9.5))
    L.key_loc(roman, fr - 8, (-3.6, -0.3, 9.5))
    L.key_loc(roman, fr + 2, (-3.6, -0.3, 1.2))
    L.show_between(roman, SH["s16_roman"].f0)
    L.pose_keys("stage_bm", [(fr, "idle"), (fr + 6, "cheer"), (SH["s16_roman"].f1, "cheer"),
                             (SH["s17_vortreten"].f0, "idle")])
    # hero walks to the microphone, reads, answers
    s17 = SH["s17_vortreten"]
    L.walk("stage_ich", SH["s16_roman"].f0 + 30, s17.f1 - 2, (6.0, -1.0, 1.2), (0.0, -1.2, 1.2), step_frames=8)
    ich = bpy.data.objects["stage_ich"]
    L.key_loc(ich, s17.f1 + 2, rot_z=2 * math.pi)   # turn to the audience (short way round)
    L.pose_keys("stage_ich", [(SH["s18_gedicht"].f0, "mic"), (SH["s22_antwort"].f1, "mic")])
    # jury stands up and cheers
    fj = T.f("Dann stand ganz")
    for k in range(3):
        nm = f"stage_jury{k}"
        r = bpy.data.objects[nm]
        L.key_loc(r, fj + 2, (-12.3 + k * 1.8, -1.0, -0.25))
        L.key_loc(r, fj + 10, (-12.3 + k * 1.8, -1.0, 0.0))
        L.pose_keys(nm, [(fj + 2, pose(SIT, armL=(-60, 0, 0), armR=(-60, 0, 0))), (fj + 10, "cheer")])
    # the mayor comes over to ask (cut)
    s21 = SH["s21_frage"]
    bm = bpy.data.objects["stage_bm"]
    L.key_loc(bm, s21.f0 - 1, (-6.3, -1.2, 1.2), 0.0)
    L.key_loc(bm, s21.f0, (-2.3, -1.4, 1.2), math.pi / 4)
    L.pose_keys("stage_bm", [(s21.f0, pose("speech", head=(-4, 0, 0))), (s21.f1, pose("point", head=(0, 0, 10)))])

    cams = {}
    s = SH["s15_wettstreit"]
    cams[s.id] = cam_move(s, ((2, -24, 11), (0, 0, 4)), ((1.2, -17.5, 3.0), (0, 0, 4.8)), lens=(26, 30))
    s = SH["s16_roman"]
    cams[s.id] = cam_move(s, ((-1.0, -10.5, 4.3), (-3.8, 0, 2.4)), ((-1.6, -9.0, 4.1), (-3.8, 0, 2.5)), lens=(30, 32))
    cams[s17.id] = cam_move(s17, ((3.5, -10, 4.1), (2.5, 0, 2.5)), ((2.5, -9.5, 4.0), (0.3, 0, 2.6)), lens=(32, 34))
    s = SH["s18_gedicht"]
    cams[s.id] = cam_move(s, ((1.2, -17.5, 2.9), (0, 0, 5.2)), ((0.8, -11.5, 3.6), (0, 2, 5.6)), lens=(30, 32))
    s = SH["s18b_lesen"]
    cams[s.id] = cam_move(s, ((-0.7, -5.3, 3.4), (0, -1.2, 3.3)), ((-0.55, -4.6, 3.4), (0, -1.2, 3.35)),
                          lens=(45, 48), fstop=2.8, focus=4.2)
    s = SH["s18c_zeile"]
    cams[s.id] = cam_move(s, ((0, -12.8, 5.6), (0, 3.2, 6.0)), ((0, -11.8, 5.5), (0, 3.2, 5.9)), lens=(33, 34))
    s = SH["s19_erklaerung"]
    cams[s.id] = cam_move(s, ((0, -13.6, 6.3), (0, 3.2, 6.3)), ((0, -12.6, 6.3), (0, 3.2, 6.3)), lens=(32, 32))
    s = SH["s19b_formen"]
    cams[s.id] = cam_move(s, ((0, -12.6, 6.2), (0, 3.2, 6.0)), ((0, -9.8, 5.0), (0, 3.2, 4.7)), lens=(32, 36))
    s = SH["s20_stille"]
    cams[s.id] = cam_move(s, ((-7, -15, 4.5), (0, 0, 3)), ((-6.8, -14.6, 4.5), (0, 0, 3)), lens=(26, 26))
    s = SH["s20b_jury"]
    cams[s.id] = cam_move(s, ((-8.0, -8.8, 3.4), (-10.6, -1, 2.4)), ((-8.3, -8.1, 3.4), (-10.6, -1, 2.6)), lens=(32, 32))
    cams[s21.id] = cam_move(s21, ((-0.4, -4.8, 3.5), (-2.3, -1.4, 3.3)), ((-0.6, -4.3, 3.5), (-2.3, -1.4, 3.35)),
                            lens=(40, 42), fstop=2.8, focus=3.9)
    s = SH["s22_antwort"]
    cams[s.id] = cam_move(s, ((0.6, -5.4, 3.5), (0, -1.2, 3.3)), ((0.45, -4.6, 3.45), (0, -1.2, 3.35)),
                          lens=(45, 48), fstop=2.8, focus=4.2)
    return cams


def set_morning():
    L.new_set("set_morning", N)
    L.day_sky(1.0, sun=4.5)
    L.town(length=70, ribbons=False, posters=False, lights=False, trees=20)
    L.box("podium", (2.6, 1.8, 1.2), (0, 24, 0.6), L.mat((0.45, 0.12, 0.16), 0.5), 0.06)
    L.plane("rede_neu", 3.2, 4.8, (0, 26.5, 3.6), L.image_mat("poster_verse.png", emit=0.1, repeat=False))
    L.character("morning_bm", loc=(0, 24, 1.2), pose="speech", **MAYOR)
    rnd = random.Random(11)
    for k in range(10):
        person(f"morning_fan{k}", rnd, loc=(rnd.uniform(-4, 4), rnd.uniform(14, 19.5), 0.03),
               rot_z=math.pi + rnd.uniform(-0.3, 0.3), pose=rnd.choice(["idle", "cheer"]))
    L.character("morning_ich", loc=(2.6, 17.0, 0.03), rot_z=math.pi + 0.4, pose="idle", mouth="smile", **HERO)
    s = SH["s23_morgen"]
    fz = T.f("Zack", 3)
    gesture("morning_bm", s.f0, fz - 8, ["speech", pose("speech", head=(-4, 0, 8))], every=14)
    L.pose_keys("morning_bm", [(fz - 7, "chop"), (fz + 1, "chop_down"), (N, "chop_down")])
    return {s.id: cam_move(s, ((2.5, 7.0, 3.9), (0, 24, 3.0)), ((1.0, 11.5, 4.0), (0, 24, 3.2)), lens=(30, 45))}


SETS = {"town": set_town, "zack": set_zack, "mayor": set_mayor, "baker": set_baker, "roof": set_roof,
        "stage": set_stage, "morning": set_morning}


# --------------------------------------------------------------------------- edit
def text_strip(se, name, text, ch, f0, f1, *, size, loc, font, color=(1, 1, 1, 1), box=None,
               outline=True, wrap=0.92):
    st = se.strips.new_effect(name=name, type="TEXT", channel=ch, frame_start=f0, length=max(f1 - f0, 2))
    st.text = text
    st.font = font
    st.font_size = size
    st.color = color
    st.location = loc
    st.anchor_x = st.anchor_y = "CENTER"
    st.alignment_x = "CENTER"
    st.wrap_width = wrap
    st.use_shadow = True
    st.shadow_color = (0, 0, 0, 0.55)
    st.shadow_blur = 0.25
    if outline:
        st.use_outline = True
        st.outline_color = (0, 0, 0, 1)
        st.outline_width = 0.1
    if box:
        st.use_box = True
        st.box_color = (*box, 1)
        st.box_margin = 0.025
        st.box_roundness = 0.5
    return st


def build_edit(cams_all, a):
    ed = bpy.data.scenes.new("EDIT")
    ed.frame_start, ed.frame_end = 1, N
    ed.render.fps = FPS
    ed.render.resolution_x, ed.render.resolution_y = 1080, 1920
    ed.render.resolution_percentage = a.pct
    ed.render.use_sequencer = True
    ed.render.engine = "CYCLES"
    se = ed.sequence_editor_create()
    for i, s in enumerate(SHOTS):
        st = se.strips.new_scene(name=s.id, scene=bpy.data.scenes[f"set_{s.set}"], channel=1 + i, frame_start=1)
        st.scene_input = "CAMERA"
        st.scene_camera = cams_all[s.id]
        st.frame_final_start = s.f0
        st.frame_final_end = s.f1 + 1
    se.strips.new_sound("voice", str(AUDIO / "voiceover_final.mp3"), channel=40, frame_start=1)
    for k in (1, 2, 3):
        se.strips.new_sound(f"sfx_zack{k}", str(AUDIO / "sfx_zack.wav"), channel=41, frame_start=T.f("Zack", k) - 2)
    se.strips.new_sound("sfx_thud", str(AUDIO / "sfx_thud.wav"), channel=42, frame_start=T.f("einen Roman ein") + 2)
    black = bpy.data.fonts.load(str(FONTS / "Montserrat-Black.ttf"))
    xbold = bpy.data.fonts.load(str(FONTS / "Montserrat-ExtraBold.ttf"))
    for k, (word, s, e) in enumerate(T.captions()):
        size = min(100, int(1000 / (0.72 * max(len(word), 1))))
        text_strip(se, f"cap{k:03d}", word, 50 + (k % 2), T.f(s), T.f(e), size=size, loc=(0.5, 0.36), font=black)
    starts = [T.f(ph) for *_, ph, _ in TERMS] + [N]
    for k, (label, definition, ph, col) in enumerate(TERMS):
        f0, f1 = starts[k], min(starts[k] + int(3.2 * FPS), starts[k + 1] - 2)
        text_strip(se, f"term{k}", label, 60, f0, f1, size=104, loc=(0.5, 0.86), font=black, box=col,
                   outline=False)
        text_strip(se, f"def{k}", definition, 61, f0 + 3, f1, size=46, loc=(0.5, 0.795), font=xbold,
                   color=(0.07, 0.07, 0.1, 1), box=(1, 1, 1), outline=False, wrap=0.86)
    text_strip(se, "credit", "Stimme: ElevenLabs · Erklärvideo Gruppe 1", 62, N - int(4 * FPS), N, size=34,
               loc=(0.5, 0.06), font=xbold, outline=True)
    return ed


# --------------------------------------------------------------------------- main
def build(a):
    L.reset()
    cams = {}
    for name, fn in SETS.items():
        if a.only and name not in a.only.split(","):
            continue
        t = time.time()
        cams.update(fn())
        L.render_settings(pct=a.pct, samples=a.samples, fps=FPS)
        if a.gpu:
            L.gpu_if_available()
        print(f"[video] set {name}: {len(L.scene().objects)} objects, {time.time() - t:.1f}s", flush=True)
    if a.only:
        global SHOTS
        SHOTS = [s for s in SHOTS if s.id in cams]
    return build_edit(cams, a)


def find_music():
    for folder in (ROOT / "inbox", ROOT / "audio"):
        for ext in ("mp3", "wav", "m4a", "ogg", "flac"):
            hits = sorted(folder.glob(f"musik*.{ext}"))
            if hits:
                return hits[0]
    return None


def add_music(se, end, volume, start_s=0.0):
    """Background music (inbox/musik.mp3): quiet under the voice, looped, fade in/out."""
    path = find_music()
    if not path:
        print("[video] no background music (put a file named musik.mp3 into inbox/ to add one)")
        return
    skip = int(round(start_s * FPS))          # start this many seconds into the song
    start, k, strips = 1 - skip, 0, []
    while start <= end:
        st = se.strips.new_sound(f"musik{k}", str(path), channel=10 + k % 2, frame_start=start)
        if st.frame_final_start < 1:
            st.frame_final_start = 1
        if st.frame_final_end > end + 1:
            st.frame_final_end = end + 1
        strips.append(st)
        length = st.frame_final_end - st.frame_final_start
        if length <= 1:
            break
        start, k = st.frame_final_end, k + 1
    fade_in, fade_out = int(0.8 * FPS), int(2.5 * FPS)
    first, last = strips[0], strips[-1]
    first.volume = 0.0
    first.keyframe_insert("volume", frame=1)
    first.volume = volume
    first.keyframe_insert("volume", frame=1 + fade_in)
    for st in strips[1:]:
        st.volume = volume
    last.volume = volume
    last.keyframe_insert("volume", frame=end - fade_out)
    last.volume = 0.0
    last.keyframe_insert("volume", frame=end)
    print(f"[video] background music: {path.name} from {start_s:.1f}s at volume {volume} ({len(strips)}x)")


def encode(a):
    """Frames + audio -> MP4, using Blender's own FFmpeg (no extra install)."""
    frames = sorted(Path(a.out).glob("*.jpg"))
    if not frames:
        sys.exit("no frames in renders/frames - run --render first")
    sc = bpy.data.scenes.new("ENCODE")
    sc.frame_start, sc.frame_end = 1, N
    sc.render.fps = FPS
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.resolution_percentage = 100
    sc.render.use_sequencer = True
    se = sc.sequence_editor_create()
    im = se.strips.new_image("frames", str(frames[0]), channel=1, frame_start=1)
    for f in frames[1:]:
        im.elements.append(f.name)
    voice = se.strips.new_sound("voice", str(AUDIO / "voiceover_final.mp3"), channel=2, frame_start=1)
    voice.volume = a.voice_volume
    for k in (1, 2, 3):
        se.strips.new_sound(f"sfx_zack{k}", str(AUDIO / "sfx_zack.wav"), channel=3, frame_start=T.f("Zack", k) - 2)
    se.strips.new_sound("sfx_thud", str(AUDIO / "sfx_thud.wav"), channel=4, frame_start=T.f("einen Roman ein") + 2)
    add_music(se, len(frames), a.music_volume, a.music_start)
    r = sc.render
    if hasattr(r.image_settings, "media_type"):   # Blender 5: choose "video" before FFmpeg
        r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format = "MPEG4"
    r.ffmpeg.codec = "H264"
    r.ffmpeg.constant_rate_factor = "HIGH"
    r.ffmpeg.audio_codec = "AAC"
    r.ffmpeg.audio_bitrate = 192
    sc.frame_end = len(frames)
    r.filepath = str(OUT / "erklaervideo.mp4")
    r.use_file_extension = False
    bpy.ops.render.render(animation=True, scene=sc.name)
    print(f"[video] done -> {OUT / 'erklaervideo.mp4'}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true", help="render all frames to renders/frames/")
    ap.add_argument("--encode", action="store_true", help="frames + audio -> renders/erklaervideo.mp4")
    ap.add_argument("--save", action="store_true", help="save renders/video.blend to open in Blender")
    ap.add_argument("--gpu", action="store_true")
    ap.add_argument("--pct", type=int, default=100)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--preview", action="store_true", help="cloud check: 25%%, 6 samples, every 12th frame")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--frames", default=None, help="e.g. 1-240")
    ap.add_argument("--only", default=None, help="only these sets, e.g. town,zack")
    ap.add_argument("--out", default=str(OUT / "frames"))
    ap.add_argument("--music-volume", type=float, default=0.15, help="background music level (0.15 = quiet)")
    ap.add_argument("--music-start", type=float, default=0.0, help="start the song at this second, e.g. 32")
    ap.add_argument("--voice-volume", type=float, default=1.0, help="voice level in --encode (0.8 = a bit quieter)")
    a = ap.parse_args(argv)
    if a.preview:
        a.pct, a.samples, a.step = 25, 6, max(a.step, 12)
    if a.encode:
        return encode(a)
    t = time.time()
    ed = build(a)
    print(f"[video] built in {time.time() - t:.1f}s: {len(SHOTS)} shots, {N} frames ({N / FPS:.1f}s)", flush=True)
    if a.save:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "video.blend"))
    if a.render:
        ed.frame_step = a.step
        if a.frames:
            ed.frame_start, ed.frame_end = map(int, a.frames.split("-"))
        r = ed.render
        r.image_settings.file_format = "JPEG"
        r.image_settings.quality = 92
        r.use_overwrite = False      # restartable: existing frames are skipped
        r.use_placeholder = True
        Path(a.out).mkdir(parents=True, exist_ok=True)
        r.filepath = str(Path(a.out) / "####")
        bpy.ops.render.render(animation=True, scene=ed.name)
        print(f"[video] frames done in {(time.time() - t) / 60:.1f} min -> {a.out}")


if __name__ == "__main__":
    main()
