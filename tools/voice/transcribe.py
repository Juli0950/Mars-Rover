import json, os, sys, wave, subprocess
import numpy as np
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
from faster_whisper import WhisperModel
src, out = sys.argv[1], sys.argv[2]
wav = out + ".wav"
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-ac", "1", "-ar", "16000", wav], check=True)
with wave.open(wav) as wf:
    a = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
m = WhisperModel(sys.argv[3] if len(sys.argv) > 3 else "small", device="cpu", compute_type="int8")
segs, info = m.transcribe(a, language="de", word_timestamps=True, vad_filter=False,
                          initial_prompt="Fließtext, Zeilenbruch, Enjambement, Zeilenstil, Strophe, lyrisches Ich, Reimhausen, Sonett, Volkslied, Ode, Ballade.")
words = []
for s in segs:
    print(f"[{s.start:6.2f}-{s.end:6.2f}] {s.text.strip()}")
    words += [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)} for w in s.words]
json.dump(words, open(out + ".json", "w"), ensure_ascii=False, indent=0)
print("words:", len(words))
