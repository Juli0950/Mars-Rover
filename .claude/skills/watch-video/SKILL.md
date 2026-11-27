---
name: watch-video
description: Watch and analyse a video the user sends - a TikTok, YouTube Short, Instagram Reel, X or other link, or a local video file. Downloads it, detects cuts, renders timestamped contact sheets of the frames and transcribes the voice with word timestamps, so the video can be described shot by shot (hook, pacing, camera, art style, characters, captions, voice, music). Use whenever the user pastes a video link or says "schau dir das an", "analysier das Video", "watch this", or wants a reference video broken down or recreated.
---

# watch-video

Turns a video link or file into images + text Claude can read.

## Run it

```bash
pip install -q -r .claude/skills/watch-video/requirements.txt   # once per container
python3 .claude/skills/watch-video/scripts/watch.py "<url-or-file>" [--lang de|en] [--model small]
```

Output goes to `watch-output/<slug>/` (git-ignored):

| File | What it is |
|---|---|
| `summary.md` | metadata (creator, sound/track, likes), cut timeline, transcript, words/min |
| `sheet_NN.jpg` | contact sheets, 12 frames each, timestamp in the corner, red label = hard cut |
| `frames/` | the individual 720p frames, for a closer look at one moment |
| `transcript.srt` / `transcript.json` | subtitles and word-level timestamps |
| `meta.json` | raw metadata from the platform |

## After running

1. Read `summary.md`, then **read every `sheet_NN.jpg` in order** with the Read tool (they are images).
   Open single files from `frames/` when a detail matters (text on screen, a face, a UI).
2. Report as a shot list: `time | what we see | what is said | camera / motion | on-screen text`.
3. Then the format analysis the user cares about: hook (first 1-2 s), structure/beats, average shot
   length, art style and world (palette, lighting, character design), voice (tone, tempo in wpm,
   language), music/sound, caption style, ending/loop.
4. If the goal is to make a similar video, end with a reusable template: beat structure, timing per
   beat, and prompts/specs for the visuals and the voice. Make something original in the same format;
   do not copy the creator's characters, script or footage.

## When it fails

- `403 ... no rule allows host`: the cloud environment's network policy blocks the site
  (TikTok/YouTube CDN or huggingface.co for the speech model). Tell the user which host was named.
  The workaround that always works: the user saves the video on their phone and puts the file in the
  repo (e.g. `inbox/`), then run the script on that file.
- YouTube "confirm you're not a bot": YouTube blocks many cloud IPs. Use the file workaround.
- Transcript "not available": frames are still fine; say the transcript is missing, don't guess the words.
- Use `--lang de` or `--lang en` when language detection is wrong; `--model medium` for better
  accuracy on music-heavy audio (slower).
