"""Shorten pauses and speed up the voiceover; keep the poem at normal speed.
Writes <out>.wav/.mp3 and <out>_words.json (word timestamps mapped to the new timeline)."""
import json, re, subprocess, sys

src, words_json, out = sys.argv[1], sys.argv[2], sys.argv[3]
FAST, SLOW = float(sys.argv[4]) if len(sys.argv) > 4 else 1.15, 1.0
KEEP = 0.16             # pause length kept between sentences (seconds, before speed-up)
DRAMA = {               # pauses to keep longer: (approx time in original, kept length)
    80.1: 0.55,         # "Ich trat vor und las:" -> poem
    92.2: 0.6,          # after the poem
    108.7: 0.45,        # before "Stille."
    109.9: 0.6,         # after "Stille."
    118.3: 0.5,         # before the twist "Am nächsten Morgen"
    68.5: 0.35,         # scene change to the contest
}
POEM = (80.2, 91.7)     # read slowly: no speed-up

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                            "csv=p=0", src], capture_output=True, text=True).stdout)
r = subprocess.run(["ffmpeg", "-hide_banner", "-i", src, "-af", "silencedetect=noise=-38dB:d=0.18",
                    "-f", "null", "-"], capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r)]
ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]
sil = list(zip(starts, ends))

# keep-intervals = everything except the middle part of each long pause
keep, cur = [], 0.0
for s, e in sil:
    L = e - s
    want = KEEP
    for t, k in DRAMA.items():
        if s - 0.3 <= t <= e + 0.3:
            want = k
    if s < 0.05:                      # leading silence
        cur = max(0.0, e - 0.05); continue
    if L > want:
        cut0, cut1 = s + want / 2, e - want / 2
        keep.append((cur, cut0)); cur = cut1
keep.append((cur, min(dur, (sil[-1][0] + 0.25) if sil and sil[-1][1] >= dur - 0.05 else dur)))

def tempo(a, b):
    mid = (a + b) / 2
    return SLOW if POEM[0] <= mid <= POEM[1] else FAST

# split intervals at poem borders so tempo is uniform per piece
pieces = []
for a, b in keep:
    cuts = sorted({a, b, *[p for p in POEM if a < p < b]})
    pieces += list(zip(cuts, cuts[1:]))

# build ffmpeg filter + time map
fc, labels, new_t, tmap = [], [], 0.0, []
for i, (a, b) in enumerate(pieces):
    tp = tempo(a, b)
    fc.append(f"[0:a]atrim={a:.4f}:{b:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.008,"
              f"afade=t=out:st={max(b - a - 0.008, 0):.4f}:d=0.008,atempo={tp}[p{i}]")
    labels.append(f"[p{i}]")
    tmap.append((a, b, new_t, tp))
    new_t += (b - a) / tp
fc.append("".join(labels) + f"concat=n={len(pieces)}:v=0:a=1,"
          "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,"
          "loudnorm=I=-14:TP=-1.5:LRA=7[out]")
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-filter_complex",
                ";".join(fc), "-map", "[out]", "-ar", "48000", out + ".wav"], check=True)
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", out + ".wav", "-b:a", "192k",
                out + ".mp3"], check=True)

def remap(t):
    for a, b, n, tp in tmap:
        if t <= b:
            return n + max(t - a, 0) / tp
    return new_t

words = json.load(open(words_json))
for w in words:
    w["s"], w["e"] = round(remap(w["s"]), 3), round(remap(w["e"]), 3)
json.dump({"duration": round(new_t, 3), "tempo": FAST, "words": words},
          open(out + "_words.json", "w"), ensure_ascii=False, indent=0)
print(f"original {dur:.1f}s -> new {new_t:.1f}s  ({len(pieces)} pieces, {len(sil)} pauses)")
