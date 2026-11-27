#!/usr/bin/env python3
"""watch.py - turn a video link or file into something Claude can "watch".

Pipeline:
  1. Download (yt-dlp: TikTok, YouTube, Instagram, X, ... or a local file)
  2. Probe (duration, resolution, fps) and detect hard cuts (ffmpeg scene filter)
  3. Extract frames (every cut + even sampling) and tile them into contact sheets
  4. Transcribe the audio with word timestamps (faster-whisper, runs on CPU)
  5. Write summary.md, which links everything together

Usage:
  python3 watch.py <url-or-file> [--out DIR] [--max-frames 48] [--model small]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SHEET_COLS = 4
SHEET_ROWS = 3
THUMB_H = 480          # height of each tile in a contact sheet
FRAME_H = 720          # height of the individual frames saved to disk


# --------------------------------------------------------------------------- helpers
def sh(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def fmt_ts(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


def srt_ts(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def slugify(text: str) -> str:
    text = re.sub(r"^https?://(www\.)?", "", text)
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")
    return text[-60:] or "video"


# --------------------------------------------------------------------------- 1. download
META_KEYS = [
    "title", "description", "uploader", "channel", "creator", "upload_date",
    "duration", "view_count", "like_count", "comment_count", "repost_count",
    "track", "artist", "album", "tags", "webpage_url", "extractor",
]


def download(url: str, out: Path) -> tuple[Path, dict]:
    import yt_dlp

    opts = {
        "outtmpl": str(out / "video.%(ext)s"),
        "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info))
    if not path.exists():  # merged output may have a different extension
        candidates = sorted(out.glob("video.*"))
        path = candidates[0]
    meta = {k: info.get(k) for k in META_KEYS if info.get(k) not in (None, "", [])}
    return path, meta


# --------------------------------------------------------------------------- 2. probe + cuts
def probe(video: Path) -> dict:
    r = sh(["ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(video)])
    data = json.loads(r.stdout or "{}")
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))
    num, _, den = (v.get("r_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    return {
        "duration": float(data.get("format", {}).get("duration", 0.0)),
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": round(fps, 2),
        "has_audio": has_audio,
    }


def detect_cuts(video: Path, threshold: float) -> list[float]:
    r = sh(["ffmpeg", "-hide_banner", "-i", str(video), "-vf",
            f"select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"])
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


# --------------------------------------------------------------------------- 3. frames + sheets
def choose_timestamps(duration: float, cuts: list[float], max_frames: int) -> list[tuple[float, bool]]:
    """Return (time, is_cut) pairs: every cut plus evenly spaced samples."""
    end = max(duration - 0.05, 0.0)
    cut_ts = [min(c + 0.15, end) for c in cuts]              # land just after the cut
    budget_even = max(max_frames - len(cut_ts), 8)
    step = max(duration / budget_even, 0.5) if duration > 0 else 1.0
    even, t = [], 0.0
    while t <= end and len(even) < budget_even:
        even.append(t)
        t += step
    merged: list[tuple[float, bool]] = [(t, True) for t in cut_ts]
    for t in even:  # drop even samples that sit right on top of a cut
        if all(abs(t - c) > 0.4 for c in cut_ts):
            merged.append((t, False))
    merged.sort()
    if len(merged) > max_frames:  # thin out even samples, keep all cuts
        keep_every = len(merged) / max_frames
        thinned, acc = [], 0.0
        for i, item in enumerate(merged):
            if item[1] or i >= acc:
                thinned.append(item)
                if not item[1]:
                    acc += keep_every
        merged = thinned[:max_frames]
    return merged


def extract_frames(video: Path, stamps: list[tuple[float, bool]], frames_dir: Path) -> list[dict]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for i, (t, is_cut) in enumerate(stamps):
        name = f"f{i:03d}_{t:07.2f}s{'_CUT' if is_cut else ''}.jpg"
        path = frames_dir / name
        sh(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}",
            "-i", str(video), "-frames:v", "1", "-vf", f"scale=-2:{FRAME_H}",
            "-q:v", "3", str(path)])
        if path.exists():
            frames.append({"t": round(t, 2), "cut": is_cut, "file": str(path)})
    return frames


def _font(size: int):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def contact_sheets(frames: list[dict], out: Path) -> list[str]:
    from PIL import Image, ImageDraw

    if not frames:
        return []
    per = SHEET_COLS * SHEET_ROWS
    sample = Image.open(frames[0]["file"])
    tw = int(sample.width * THUMB_H / sample.height)
    font = _font(28)
    sheets = []
    for s in range(0, len(frames), per):
        chunk = frames[s:s + per]
        rows = (len(chunk) + SHEET_COLS - 1) // SHEET_COLS
        sheet = Image.new("RGB", (tw * SHEET_COLS, THUMB_H * rows), (20, 20, 20))
        draw = ImageDraw.Draw(sheet)
        for j, fr in enumerate(chunk):
            im = Image.open(fr["file"]).convert("RGB").resize((tw, THUMB_H))
            x, y = (j % SHEET_COLS) * tw, (j // SHEET_COLS) * THUMB_H
            sheet.paste(im, (x, y))
            label = fmt_ts(fr["t"]) + ("  CUT" if fr["cut"] else "")
            box = draw.textbbox((x + 8, y + 8), label, font=font)
            draw.rectangle((box[0] - 6, box[1] - 4, box[2] + 6, box[3] + 4),
                           fill=(200, 30, 30) if fr["cut"] else (0, 0, 0))
            draw.text((x + 8, y + 8), label, fill=(255, 255, 255), font=font)
            draw.rectangle((x, y, x + tw - 1, y + THUMB_H - 1), outline=(60, 60, 60), width=2)
        path = out / f"sheet_{s // per + 1:02d}.jpg"
        sheet.save(path, quality=85)
        sheets.append(str(path))
    return sheets


# --------------------------------------------------------------------------- 4. transcript
def transcribe(video: Path, out: Path, model_name: str, language: str | None) -> dict:
    wav = out / "audio.wav"
    sh(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video),
        "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    if not wav.exists():
        return {"error": "no audio track could be extracted"}
    # Plain HTTPS download (via huggingface.co -> *.cdn.hf.co) instead of the Xet
    # protocol, which needs extra hosts that locked-down networks usually block.
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    try:
        from faster_whisper import WhisperModel
        import wave

        import numpy as np

        # Feed raw samples instead of a path: avoids PyAV, whose API changes break decoding.
        with wave.open(str(wav)) as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        audio = pcm.astype(np.float32) / 32768.0

        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segments, info = model.transcribe(audio, language=language,
                                          word_timestamps=True, vad_filter=True)
        segs = []
        for seg in segments:
            segs.append({
                "start": round(seg.start, 2), "end": round(seg.end, 2),
                "text": seg.text.strip(),
                "words": [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)}
                          for w in (seg.words or [])],
            })
    except Exception as exc:  # model download blocked, no speech, ...
        return {"error": f"{type(exc).__name__}: {exc}"}

    (out / "transcript.json").write_text(json.dumps(segs, ensure_ascii=False, indent=1))
    with open(out / "transcript.srt", "w") as f:
        for i, sg in enumerate(segs, 1):
            f.write(f"{i}\n{srt_ts(sg['start'])} --> {srt_ts(sg['end'])}\n{sg['text']}\n\n")
    words = sum(len(sg["words"]) for sg in segs)
    speech = sum(sg["end"] - sg["start"] for sg in segs)
    return {
        "language": info.language,
        "language_prob": round(info.language_probability, 2),
        "segments": segs,
        "words": words,
        "speech_seconds": round(speech, 1),
        "wpm": round(words / speech * 60) if speech > 0 else None,
    }


# --------------------------------------------------------------------------- 5. summary
def write_summary(out: Path, src: str, meta: dict, pr: dict, cuts: list[float],
                  frames: list[dict], sheets: list[str], tr: dict | None) -> Path:
    dur = pr["duration"]
    shots = [0.0] + cuts + [dur]
    shot_lens = [b - a for a, b in zip(shots, shots[1:]) if b - a > 0.05]
    lines = [f"# Watch report: {meta.get('title') or src}", "", f"- Source: {src}"]
    for k in ("uploader", "upload_date", "view_count", "like_count", "comment_count",
              "track", "artist"):
        if k in meta:
            lines.append(f"- {k}: {meta[k]}")
    if meta.get("description"):
        lines.append(f"- description: {meta['description'][:400]}")
    lines += [
        f"- Duration: {dur:.1f}s | {pr['width']}x{pr['height']} @ {pr['fps']} fps"
        f" | audio: {'yes' if pr['has_audio'] else 'no'}",
        f"- Hard cuts: {len(cuts)} | shots: {len(shot_lens)} | avg shot "
        f"{(sum(shot_lens) / len(shot_lens)) if shot_lens else dur:.2f}s",
        "",
        "## Cut timeline",
        ", ".join(fmt_ts(c) for c in cuts) or "(no hard cuts detected)",
        "",
        "## Contact sheets (read these images, in order)",
        *[f"- {p}" for p in sheets],
        "",
        f"Individual frames ({len(frames)}, {FRAME_H}p): {out / 'frames'}",
        "",
        "## Transcript",
    ]
    if tr is None:
        lines.append("(skipped)")
    elif "error" in tr:
        lines.append(f"(not available: {tr['error']})")
    else:
        lines.append(f"Language: {tr['language']} (p={tr['language_prob']}) | "
                     f"{tr['words']} words in {tr['speech_seconds']}s of speech | "
                     f"~{tr['wpm']} words/min")
        lines.append("")
        lines += [f"[{fmt_ts(s['start'])} - {fmt_ts(s['end'])}] {s['text']}" for s in tr["segments"]]
    path = out / "summary.md"
    path.write_text("\n".join(lines) + "\n")
    return path


# --------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="video URL (TikTok, YouTube, ...) or local file")
    ap.add_argument("--out", help="output folder (default: watch-output/<slug>)")
    ap.add_argument("--max-frames", type=int, default=48)
    ap.add_argument("--scene-threshold", type=float, default=0.30)
    ap.add_argument("--model", default="small", help="faster-whisper model: tiny/base/small/medium")
    ap.add_argument("--lang", default=None, help="force language code, e.g. de or en")
    ap.add_argument("--no-transcribe", action="store_true")
    args = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not installed")

    src = args.source
    is_url = bool(re.match(r"^https?://", src))
    out = Path(args.out or Path("watch-output") / slugify(src if is_url else Path(src).stem))
    out.mkdir(parents=True, exist_ok=True)

    meta: dict = {}
    if is_url:
        print(f"[1/5] downloading {src}", flush=True)
        try:
            video, meta = download(src, out)
        except Exception as exc:
            sys.exit(f"download failed: {exc}\n"
                     "If this says 403 / 'no rule allows host', the host is not allowed "
                     "by the session's network policy.")
    else:
        video = Path(src).expanduser().resolve()
        if not video.exists():
            sys.exit(f"file not found: {video}")
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1, default=str))

    print("[2/5] probing + detecting cuts", flush=True)
    pr = probe(video)
    cuts = detect_cuts(video, args.scene_threshold)

    print("[3/5] extracting frames + contact sheets", flush=True)
    stamps = choose_timestamps(pr["duration"], cuts, args.max_frames)
    frames = extract_frames(video, stamps, out / "frames")
    sheets = contact_sheets(frames, out)

    tr = None
    if not args.no_transcribe and pr["has_audio"]:
        print(f"[4/5] transcribing (faster-whisper {args.model}, CPU)", flush=True)
        tr = transcribe(video, out, args.model, args.lang)
    else:
        print("[4/5] transcription skipped", flush=True)

    print("[5/5] writing summary", flush=True)
    summary = write_summary(out, src, meta, pr, cuts, frames, sheets, tr)
    print(f"\nDone -> {summary}")
    print(summary.read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
