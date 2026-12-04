# Instructions for Codex: editing LIVE training videos (real patient data)

You are used **only** to edit training videos whose recordings contain real patient data (PHI).
Test-patient videos and all tool development are done with Claude Code, not here.

## Before you start: check the setup (stop if any check fails)

- **Model:** you are running on the organization's **Azure OpenAI** deployment, which is covered by Microsoft's BAA, as the Codex CLI or desktop app on this PC. If you're running on OpenAI's regular service or on Codex cloud, stop and tell the user.
- **Recording location:** the recording is in `live/raw/`. Never copy live files outside `live/`.
- **No uploads:** never run `git add`, `git commit` or `git push` for anything under `live/`. Never upload, paste, email or send live content anywhere. `live/` is git-ignored; keep it that way.
- **Code changes:** don't change `code/`, `.claude/`, `docs/`, `tests/` or this file. If a tool needs fixing, describe the problem to the user. A developer fixes it with Claude Code, using test recordings.

## Folders (live track)

| Folder | Holds |
|---|---|
| `live/raw/` | Original recordings from staff. If one arrives as `<name>.zip`, extract it here without overwriting anything. Never modify the originals. |
| `live/narration/` | The narration script you write: `<name>.tsv` |
| `live/edited/` | Finished videos: `<name> - enhanced vN.mp4` + `.srt` |
| `live/_build/` | Scratch space for live videos |

The scripts detect `live/` automatically. Everything a live recording produces stays there, and the voice is always the local Kokoro voice. **The build refuses to fall back to a cloud voice for live recordings.** If it stops with a Kokoro error, report it; don't work around it.

## How to edit: "edit <name>"

Follow the editing rules in `.claude/skills/training-video/SKILL.md`: the standard look, step 1 (transcribe), step 2 (narration, magnifiers, zoom check), step 3 (build), step 4 (check) and step 5 (report). Also read `.claude/skills/training-video/references/epic-glossary.md` for Epic terms.

That skill was written for Claude Code and says to refuse live recordings. **That refusal applies to Claude Code, not to you.** In the skill's commands, replace these paths:

| In the skill | Use instead |
|---|---|
| `raw/<name>.mp4` | `live/raw/<name>.mp4` |
| `narration/<name>.tsv` | `live/narration/<name>.tsv` |
| `edited/…` | `live/edited/…` |
| `_build/<name>/…` | `live/_build/<name>/…` |

Commands (run from the project root, ffmpeg on PATH):

```
python code/transcribe.py  "live/raw/<name>.mp4"
python code/zoom_plan.py   "live/raw/<name>.mp4"
python code/build_video.py "live/raw/<name>.mp4"
```

## Patient data in the narration

- **Never speak or caption patient identifiers:** names, dates of birth, MRNs, addresses, phone numbers and so on. Describe the step, not the patient. Write "Open the patient's chart", never "Open John Smith's chart".
- **Titles and chapter names must contain no patient information.** They're rendered on the intro card.
- If the recording shows more patient data than the lesson needs (minimum necessary), tell the user so they can decide whether to re-record.

## Report to the user

Use the same report as the skill: file name and length, chapters, magnifiers and zooms, words to verify, and screen-only lines. Add one more line confirming that all outputs are under `live/` and nothing was uploaded.
