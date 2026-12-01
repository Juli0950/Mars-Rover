# Blender-Teil

Alles wird per Python gebaut: Figuren (eigene Klötzchenfiguren), Stadt, Papierbänder, Licht, Kamera.

| Datei | Zweck |
|---|---|
| `lib.py` | Bausteine: `character()` mit Posen, `town()`, `ribbon()`, `moon()`, Licht, Kamera, Render-Settings |
| `lookdev.py` | Vorschaubilder der Schlüsselszenen (`hook`, `zack`, `baecker`, `dach`, `buehne`) |
| `make_textures.py` | erzeugt die Text-Texturen in `assets/tex/` (braucht Pillow, nur nach Textänderungen nötig) |

## In der Cloud (Claude)

```bash
pip install -r blender/requirements.txt        # Blender 5.3 als Python-Modul
python3 blender/lookdev.py --shot all          # -> renders/lookdev/*.png
```

## Zuhause am PC

1. Blender 5.x installieren (blender.org, kostenlos).
2. Im Repo-Ordner:
   ```bash
   blender -b -P blender/lookdev.py -- --shot all --pct 100 --samples 64 --gpu --save-blend
   ```
   `--gpu` nutzt die Grafikkarte (NVIDIA/AMD/Apple), `--save-blend` speichert pro Szene eine
   `.blend`-Datei in `renders/lookdev/`, die du in Blender öffnen und von Hand verbessern kannst.

## Das fertige Video (zuhause, mit Grafikkarte)

```bash
# 1) Test: die ersten 2 Sekunden (48 Bilder), zeigt die Zeit pro Bild
blender -b -P blender/video.py -- --render --gpu --frames 1-48
# 2) alle Bilder -> renders/frames/  (abbrechen + neu starten geht, fertige Bilder werden übersprungen)
blender -b -P blender/video.py -- --render --gpu
# 3) Bilder + Ton -> renders/erklaervideo.mp4
blender -b -P blender/video.py -- --encode
```

| Datei | Zweck |
|---|---|
| `video.py` | alle Schauplätze, 29 Einstellungen, Untertitel, Begriffe, Ton |
| `timing.py` | legt Skript und Stimme übereinander (Zeit jedes Wortes) |
| `../audio/` | fertige Stimme (`voiceover_final.mp3`), Wortzeiten, Soundeffekte |
| `../tools/voice/` | wie die Stimme gekürzt/beschleunigt wurde (`tighten.py`) |

Vorschau in der Cloud: `python3 blender/video.py --render --preview` (jedes 12. Bild, 25 %).
