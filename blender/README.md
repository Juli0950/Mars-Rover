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
