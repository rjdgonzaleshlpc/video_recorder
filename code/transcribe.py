"""Transcribe a raw recording with Whisper (runs locally, inside ffmpeg) -> _build/<video>/transcript.srt
  python code/transcribe.py "raw/<video>.mp4"
Needs the model at ~/.video-cleanup/models/ggml-small.en.bin (downloaded once by the video-cleanup setup).
"""
import shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SRC = (HERE / sys.argv[1]).resolve()
MODELS = Path.home() / ".video-cleanup" / "models"
DATA = HERE / "live" if (HERE / "live") in SRC.parents else HERE    # live recordings keep everything under live/
OUT = DATA / "_build" / SRC.stem / "transcript.srt"
assert (MODELS / "ggml-small.en.bin").exists(), f"missing Whisper model in {MODELS}"

# run inside the models folder: the whisper filter option parser can't take "C:\" paths (the colon)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(SRC), "-vn", "-af",
                "whisper=model=ggml-small.en.bin:language=en:queue=10:use_gpu=false:destination=transcript.srt:format=srt",
                "-f", "null", "-"], check=True, cwd=MODELS)
OUT.parent.mkdir(parents=True, exist_ok=True)
shutil.move(MODELS / "transcript.srt", OUT)
print("transcript:", OUT)
