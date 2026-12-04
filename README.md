# Training video tools — Healthy Living Primary Care

Turns Epic screen recordings into polished training videos: animated intro/outro, AI voice-over (Ava),
captions, zooms and magnifiers on real clicks, voice-paced speed changes and soft music.

- `code/recorder/` — the screen recorder (screen + mic + click log). Packaged for staff with PyInstaller.
- `code/build_video.py` — builds a finished video from `raw/<name>.mp4` and `narration/<name>.tsv`.
- `code/` — transcription, zoom planning, retiming, magnifiers, HyperFrames cards, music.
- `.claude/skills/training-video/` — the Claude Code skill that runs the whole workflow ("edit <name>").
- `narration/` — the narration scripts, `docs/` — plans and designs, `tests/` — `python -m pytest tests`.

Videos (`raw/`, `edited/`) are not stored in this repository.
