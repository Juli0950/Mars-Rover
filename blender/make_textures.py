#!/usr/bin/env python3
"""Generate the text textures for the Blender scenes (paper ribbons, posters, poem screen, signs).

Runs with normal Python + Pillow (Blender's own Python has no Pillow), writes PNGs to
blender/assets/tex/. The PNGs are committed, so at home you only need Blender.

    python3 blender/make_textures.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "assets" / "tex"
FONTS = Path("/usr/share/fonts/truetype")
SERIF = FONTS / "crosextra/Caladea-Regular.ttf"
SERIF_IT = FONTS / "crosextra/Caladea-Italic.ttf"
SANS_B = FONTS / "crosextra/Carlito-Bold.ttf"
HEAVY = FONTS / "dejavu/DejaVuSans-Bold.ttf"

PAPER = (243, 234, 215)
INK = (38, 34, 48)

# Run-on prose for the town that only knows Fließtext (original text, deliberately endless).
PROSE = (
    "und dann ging der Bürgermeister zum Bäcker und sagte dem Bäcker dass das Brot heute "
    "wieder rot sei und der Bäcker sagte dass rot sich auf Brot reime und Not auch und dass "
    "er deshalb ein Dichter sei und der Bürgermeister nickte und redete weiter über den "
    "Marktplatz und die Laternen und die Lichterketten und den Wettstreit mit Reimhausen "
    "und dass man niemals aufhören dürfe zu reden weil ein Punkt das Ende von allem wäre "
    "und deshalb schrieb jeder in dieser Stadt immer weiter ohne Zeile ohne Pause ohne "
)


def font(path: Path, size: int):
    try:
        return ImageFont.truetype(str(path), size)
    except OSError:
        return ImageFont.load_default(size=size)


def ribbon(name="ribbon.png", w=4096, h=192):
    """One endless line of text on paper, tiles seamlessly along U."""
    im = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(im)
    f = font(SERIF, int(h * 0.56))
    text = (PROSE * 3).replace("  ", " ")
    x = 20
    for word in text.split(" "):
        wl = d.textlength(word + " ", font=f)
        if x + wl > w - 10:
            break
        d.text((x, h * 0.18), word, fill=INK, font=f)
        x += wl
    # faint paper edges
    d.rectangle((0, 0, w, 6), fill=(222, 210, 186))
    d.rectangle((0, h - 7, w, h), fill=(222, 210, 186))
    im.save(OUT / name)


def poster(name="poster.png", w=1024, h=1536, title=None):
    """A wall of justified prose (Fließtext): text fills the box, no line breaks of its own."""
    im = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(im)
    m = 70
    y = m
    if title:
        tf = font(SANS_B, 92)
        d.text((m, y), title, fill=(170, 40, 60), font=tf)
        y += 130
    f = font(SERIF, 46)
    words = (PROSE * 6).split()
    line, lines = [], []
    for wd in words:
        if d.textlength(" ".join(line + [wd]), font=f) > w - 2 * m:
            lines.append(line)
            line = [wd]
        else:
            line.append(wd)
    for ln in lines:
        if y > h - m - 50:
            break
        # justify: spread words over the full width
        total = sum(d.textlength(wd, font=f) for wd in ln)
        gap = (w - 2 * m - total) / max(len(ln) - 1, 1)
        x = m
        for wd in ln:
            d.text((x, y), wd, fill=INK, font=f)
            x += d.textlength(wd, font=f) + gap
        y += 60
    im.save(OUT / name)


def poem_screen(name="poem_screen.png", w=1920, h=1080):
    """The protagonist's poem with real line breaks (Verse!), shown on the stage screen."""
    im = Image.new("RGB", (w, h), (14, 18, 44))
    d = ImageDraw.Draw(im)
    lines = [
        "Der Mond hängt tief. Die Nacht ist kalt.",
        "Du gehst. Ich bleibe hier und schreibe",
        "dir Verse, die du nie mehr liest.",
        "Allein. Doch jede Zeile bleibt.",
    ]
    f = font(SERIF_IT, 92)
    y = 250
    for ln in lines:
        d.text((180, y), ln, fill=(250, 244, 225), font=f)
        y += 150
    d.ellipse((1620, 90, 1800, 270), fill=(250, 238, 200))  # little moon
    im.save(OUT / name)


def sign(name, text, w=1600, h=400, bg=(170, 40, 60), fg=(255, 255, 255)):
    im = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(im)
    size = int(h * 0.55)
    f = font(HEAVY, size)
    while d.textlength(text, font=f) > w * 0.9 and size > 20:
        size -= 4
        f = font(HEAVY, size)
    tw = d.textlength(text, font=f)
    d.text(((w - tw) / 2, (h - size) / 2 - size * 0.12), text, fill=fg, font=f)
    im.save(OUT / name)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    ribbon()
    poster()
    poster("poster_mayor.png", title="REDE DES BÜRGERMEISTERS")
    poem_screen()
    sign("sign_wettstreit.png", "DICHTERWETTSTREIT")
    sign("sign_baecker.png", "BÄCKEREI", w=1400, h=360, bg=(240, 190, 90), fg=(70, 40, 20))
    sign("sign_reimhausen.png", "REIMHAUSEN", w=1400, h=360, bg=(110, 60, 170))
    sign("sign_brot.png", "Brot – rot – Not", w=1600, h=360, bg=(255, 250, 235), fg=(120, 60, 30))
    for p in sorted(OUT.glob("*.png")):
        print(p)
