"""Local narration voice: Kokoro (Apache-2.0 open model), voice "af_heart". Nothing leaves this PC.
Runs inside its own Python 3.12 environment (onnxruntime has no wheel for the main Python):
  ~/.video-cleanup/tts/kokoro-venv/Scripts/python -I code/kokoro_tts.py <jobs.json>
jobs.json: {"model_dir": "...", "voice": "af_heart", "speed": 0.95, "lines": [{"text": "...", "out": "x.wav"}, ...]}
"""
import json, sys
import soundfile as sf
from kokoro_onnx import Kokoro

job = json.load(open(sys.argv[1], encoding="utf-8"))
k = Kokoro(f"{job['model_dir']}/kokoro-v1.0.onnx", f"{job['model_dir']}/voices-v1.0.bin")
for line in job["lines"]:
    audio, sr = k.create(line["text"], voice=job["voice"], speed=job["speed"], lang="en-us")
    sf.write(line["out"], audio, sr)
print(f"kokoro: {len(job['lines'])} lines")
