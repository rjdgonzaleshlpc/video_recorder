# Training Video App — Plan

*Draft, 2026-12-04. Nothing built yet.*

## What it is

This is an internal Windows app for Healthy Living Primary Care. Staff record an Epic workflow, and the app turns it into a polished training video, similar to Clueso. A reviewer checks the draft, fixes anything wrong, and exports it.

## Why

Clueso-style videos look professional. The goal is to get that look, plus results that already match our Epic terms and our clinic, with no new subscription.

## Goals

- **Record:** capture the screen and the trainer's voice. Log every mouse click and keystroke.
- **Auto-draft:** the app produces a first draft automatically. It includes:
  - zooms where the clicks happen;
  - callouts;
  - a cleaned-up script that uses our Epic glossary;
  - the Ava AI voice;
  - captions, burned in and as a .srt;
  - chapters;
  - a branded title card and end card;
  - quiet background music.
- **Review screen:** the reviewer can change all of these:
  - script text;
  - glossary;
  - zooms;
  - callouts;
  - chapters;
  - cuts;
  - music level;
  - voice.

  Every save is kept as a version.
- **Export:** an MP4 and a .srt file, ready for SharePoint or OneDrive.

## Non-goals (for now)

- Redaction. We only use test patients. An optional check will warn if a name not on the test-patient list appears on screen.
- Sharing outside the clinic, analytics, or a hosted website.
- Mac support, or editing on several machines at once.

## Anti-goals

These would make the project a failure even if the app technically works:

- **A new monthly subscription.** The only paid part is the AI script cleanup, about $0.50 per video, billed per use.
- **Wrong Epic terms or wrong medical content reaching staff.** A person always approves the script before export.
- **Slower than editing by hand.** A 15-minute video should need under 30 minutes of review.

## Tools

| Part | Tool | Cost |
|---|---|---|
| Screen and voice recording, click log | ffmpeg (gdigrab) plus a small Python input logger | Free |
| Speech to text | Whisper, built into ffmpeg | Free, runs locally |
| Script cleanup, chapters, callout text | Claude API (claude-opus-5-5), switchable to GPT 6 Luna | About $0.50 per video |
| Voice | edge-tts, Ava (Windows built-in voice as backup) | Free |
| Zooms, captions, music mix, final render | ffmpeg; reuses `build_video.py`, `zoom_plan.py`, `music.py` | Free |
| Title, chapter, callout animations | HyperFrames, rendered locally (Pillow as fallback) | Free |
| Review screen | Local web page in the browser, served by Python (FastAPI) | Free |

## Approaches considered

1. **Local Python server + browser review screen.** This is the recommended option. It reuses the existing Python and ffmpeg scripts as they are, and browser pages are the easiest way to build a timeline editor.
2. **Desktop app (Electron or similar).** It feels more like a native app, but it's heavier and duplicates the browser approach for little gain.
3. **Command line plus editing text files.** Fastest to build, and close to how v1 and v2 were made. Reviewers who aren't comfortable with files would struggle with it.

## How the pieces fit

```
Record (screen + mic + click log)
   → Transcribe (Whisper)
   → AI cleanup (script, glossary fixes, chapters, callouts)   ← Epic glossary
   → Plan zooms (click log first, motion detection as backup)
   → Voice (Ava) + captions
   → Graphics (HyperFrames title, chapters, callouts)
   → Render draft (ffmpeg)
   → Review screen: edit, re-render, save version
   → Export MP4 + .srt
```

## Phases

| # | Phase | What you get | Rough time |
|---|---|---|---|
| 0 | HyperFrames test | Animated title card next to the Pillow version. Decides the graphics tool. | ½ day |
| 1 | Pipeline as one command | Turn the current scripts into one command: recording in, video out. AI cleanup replaces the manual fixes. Glossary file. | 1 week |
| 2 | Recorder + click log | Record button. Zooms follow real clicks instead of guessed motion. | 1 week |
| 3 | Animated graphics | HyperFrames title, chapter bars and callouts in the clinic's brand. | 1 week |
| 4 | Review screen | Script and caption editor, zoom and callout timeline, chapters, cuts, re-render, version history. | 2–3 weeks |
| 5 | Polish + staff pilot | Test-patient name check, export presets, short how-to for staff. Pilot with 2–3 trainers. | 1 week |

Total: about 6–8 weeks of build time. Each phase is usable on its own: after phase 1, we can already make videos faster than v2 was made.

## Open questions

1. **What does "much better than Clueso" mean most to you?** Accuracy with Epic terms, or smoother editing? This decides whether more time goes to phase 1 or phase 4.
2. Who reviews the videos (role), and do they need sign-off before a video is published?
3. Where do finished videos live: SharePoint, OneDrive, or an LMS?
4. Is the Claude API cost (about $0.50 per video) approved, or should cleanup stay in Claude Code?
5. Who provides the starting list of Epic terms for the glossary? The v2 narration fixes are a start.

## Risks

- **edge-tts could stop working.** It's a free, unofficial route to Microsoft's voices. The fallback is the Windows built-in voices, which sound less natural.
- **HyperFrames is untested on this computer.** Some of its packages didn't install. Phase 0 settles this.
- **The script text goes to cloud services.** It's sent to the Claude API and to Microsoft, for the voice. That's fine while we only use test patients, but the whole app depends on keeping that rule. Transcription stays on this computer.
- **GPT 6 Luna's details are unconfirmed.** Claude is the default; Luna can be added later through the same setting.
