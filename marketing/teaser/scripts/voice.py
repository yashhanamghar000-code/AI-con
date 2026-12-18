"""Narration for the Admiro teaser, made with Kokoro TTS (pip install kokoro-onnx soundfile).
Download kokoro-v1.0.onnx and voices-v1.0.bin from the thewh1teagle/kokoro-onnx GitHub releases and
point KOKORO_MODEL_DIR at their folder. Usage: python3 scripts/voice.py [voice] [speed]"""
import json, os, sys
from pathlib import Path
import soundfile as sf
from kokoro_onnx import Kokoro
M=os.environ.get("KOKORO_MODEL_DIR", "kokoro-model").rstrip("/")+"/"
OUT=str(Path(__file__).resolve().parent.parent/"audio")+"/"
os.makedirs(OUT, exist_ok=True)
voice=sys.argv[1] if len(sys.argv)>1 else "af_heart"
speed=float(sys.argv[2]) if len(sys.argv)>2 else 1.05
k=Kokoro(M+"kokoro-v1.0.onnx", M+"voices-v1.0.bin")
lines=[
 "CAP season. Hundreds of colleges. Multiple rounds. One shot to get it right.",
 "Meet Admiro, your admission guide for Maharashtra engineering.",
 "Ask in English, Marathi, or Hindi. Every answer comes from official C-E-T Cell records.",
 "Simulate your CAP rounds, see the true four-year cost, and know when to freeze, float, or slide.",
 "No guesswork. No fake data. Admiro. Admissions, made clear.",
]
info=[]
for i,t in enumerate(lines,1):
    s,sr=k.create(t, voice=voice, speed=speed, lang="en-us")
    sf.write(f"{OUT}line{i}.wav", s, sr)
    info.append({"line":i,"text":t,"seconds":round(len(s)/sr,2)})
json.dump(info, open(OUT+"lines.json","w"), indent=1)
print(json.dumps(info,indent=1), "total", round(sum(x["seconds"] for x in info),2))
