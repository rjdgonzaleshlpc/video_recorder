# Training Video App — Plan

*Updated 2026-12-04. The recorder, animated cards, magnifiers and voice-paced retiming are built (see Status).*

## What it is

This is an internal Windows app for Healthy Living Primary Care. Staff record an Epic workflow, and the app turns it into a polished training video, similar to Clueso. A reviewer checks the draft, fixes anything wrong, and exports it.

## Why

Clueso-style videos look professional. The goal is to get that look, plus results that already match our Epic terms and our clinic, with no new subscription.

## Two tracks: test data vs. live data (decided 2026-12-04)

| | **Test track** (test patients only) | **Live track** (real patient data, PHI) |
|---|---|---|
| Who edits | **Claude Code**, using the `training-video` skill ("edit <name>") | **Codex** (CLI/desktop on the editing PC, not Codex cloud) running on the **Azure OpenAI** deployment, following `AGENTS.md` ("edit <name>"). Codex is used **only** for this editing; all building stays in Claude Code. |
| AI for narration, chapters, magnifiers | Claude (in Claude Code) | **Azure OpenAI under Microsoft's BAA** (model chosen from what the deployment offers) |
| Voice | **Kokoro "Heart"**, local (chosen 2026-12-04) | **Kokoro "Heart"**, local: no BAA needed because nothing leaves the PC. edge-tts and other cloud voices are never allowed on this track. |
| Speech to text, rendering, cards | Whisper, ffmpeg, HyperFrames: all local | Same, all local |
| Where files live | `raw/`, `edited/` on the editing PC | BitLocker-encrypted PC, shared only via M365 OneDrive/SharePoint (BAA), access limited, retention rule |
| Code repo (GitHub) | Code + narration scripts | **Code only.** No live narration scripts, transcripts, click close-ups or videos ever go to GitHub. |

**Why two tracks:** test videos already work well with Claude Code and cost nothing extra. Live data needs every outside service under a BAA, and Claude Code is not part of that chain. Codex on Azure OpenAI gives the same chat-style editing for live data, with no separate app to build: it runs the same scripts, and the voice is already local (Kokoro).

**Guardrails:**
- Every recording is marked test or live, and live is the default when unsure.
- The build refuses to send a live recording to edge-tts or to any service without a configured BAA key.
- **Where the file is decides its track:** recordings under `live/` are live. Everything they produce stays in `live/` (git-ignored), and the build refuses the cloud-voice fallback for them. *(Built.)*
- Claude Code is blocked from reading or writing `live/` (`.claude/settings.json`), refuses live recordings, and stops and asks if a "test" recording shows what looks like a real patient. *(Built.)*
- Codex follows `AGENTS.md`: it must be on Azure OpenAI, never commits or uploads live content, keeps patient identifiers out of narration and titles, and doesn't change the tools. *(Written.)*
- The API keys (Azure Speech, Azure OpenAI) are stored in environment variables or Azure Key Vault on the editing PC only, never in code or git.

## Goals

- **Record:** capture the screen and the trainer's voice. Log every mouse click and keystroke. *(Built.)*
- **Auto-draft:** the app produces a first draft automatically. It includes:
  - zooms where the clicks happen *(built)*;
  - magnifier callouts *(built)*;
  - a cleaned-up script that uses our Epic glossary;
  - the Ava AI voice *(built)*;
  - captions, burned in and as a .srt *(built)*;
  - chapters *(built)*;
  - an animated title card and end card *(built)*;
  - quiet background music *(built)*;
  - voice-paced speed changes *(built)*.
- **Review screen:** the reviewer can change script text, glossary, zooms, callouts, chapters, cuts, music level and voice. Every save is kept as a version.
- **Export:** an MP4 and a .srt file, ready for SharePoint or OneDrive.

## Non-goals (for now)

- Redaction or blurring of patient data. Live recordings are protected by the live track's BAAs and storage rules instead.
- Sharing outside the clinic, analytics, or a hosted website.
- Mac support, or editing on several machines at once.

## Anti-goals

These would make the project a failure even if the app technically works:

- **PHI reaching a service without a BAA:** edge-tts, Claude Code, GitHub, email or a personal cloud.
- **A new monthly subscription.** Azure and OpenAI are pay-per-use under the organization's agreements.
- **Wrong Epic terms or wrong medical content reaching staff.** A person always approves the script before export.
- **Slower than editing by hand.** A 15-minute video should need under 30 minutes of review.

## Tools

| Part | Test track | Live track | Cost |
|---|---|---|---|
| Recording + click log | TrainingRecorder (packaged, ffmpeg + pynput) | Same | Free |
| Speech to text | Whisper in ffmpeg, local | Same | Free |
| Narration, chapters, magnifiers | Claude Code | Codex on Azure OpenAI (BAA) | Live: roughly 100k–300k tokens per 10-min video (chat editing uses more than a fixed prompt); check the Azure price sheet |
| Voice | Kokoro "Heart" (local, Apache-2.0); Ava via edge-tts only as a test-track fallback | Kokoro "Heart" (local) | Free |
| Zooms, retiming, captions, music, render | ffmpeg + `code/` scripts | Same | Free |
| Intro / outro | HyperFrames, local (Pillow fallback) | Same | Free |
| Review screen | Local web page (FastAPI) | Same | Free |

## How the pieces fit

```
Record (screen + mic + click log)                       ← TrainingRecorder
   → mark TEST or LIVE
   → Transcribe (Whisper, local)
   → AI edit: narration, chapters, magnifiers    TEST: Claude Code    LIVE: Codex on Azure OpenAI (BAA)
   → Plan zooms (click log first, motion as backup)
   → Voice: Kokoro "Heart", local on this PC (both tracks)
   → Retime, captions, magnifiers, HyperFrames cards, music
   → Render draft (ffmpeg)
   → Review screen: edit, re-render, save version
   → Export MP4 + .srt
```

## Status and phases

| # | Phase | Status |
|---|---|---|
| 0 | HyperFrames test | **Done.** Animated title and end cards in use, still cards as fallback. |
| 1 | Pipeline as one command | Partly done: `build_video.py` does recording → video. The AI draft step is still done by Claude Code. |
| 2 | Recorder + click log | **Done.** Packaged for staff (`TrainingRecorder.zip`); zooms follow real clicks. |
| 3 | Animated graphics | Mostly done: animated intro/outro, magnifiers. Chapter-transition animations are optional. |
| 4 | Review screen | Not started (2–3 weeks). |
| 5 | Polish + staff pilot | Not started (1 week). Next: one staff member tests the packaged recorder on their PC. |
| **6** | **Live (HIPAA) track** | **Tooling done; waiting on agreements.** Done: `live/` area, automatic live routing, cloud-voice block, Claude Code blocked from `live/`, `AGENTS.md` for Codex. Still to do: (a) confirm Microsoft's BAA covers Azure OpenAI for our subscription; (b) set up Codex (CLI/desktop) with the Azure OpenAI deployment, and confirm what Codex itself sends (telemetry, logs) with compliance; (c) dry run: Codex edits a **test** recording placed in `live/` to prove the workflow; (d) BitLocker, access and retention for `live/` and M365 sharing; (e) compliance sign-off before the first real recording. |

## Open questions

1. **BAA:** does the Microsoft agreement cover Azure OpenAI for our subscription? Who in the organization owns that? And does compliance approve Codex's own data flows (telemetry, logs)?
2. **Compliance owner:** who does the HIPAA risk assessment and signs off on the live track before the first real-patient recording?
3. Who reviews the videos (role), and do they need sign-off before a video is published?
4. Where do finished videos live: SharePoint, OneDrive, or an LMS? Is it different for live-data videos?
5. **Retention:** how long are live raw recordings kept after the video is approved?
6. Which OpenAI model should the live track use? (GPT 6 Luna's details are unconfirmed; pick from what Azure OpenAI offers under the BAA.)

## Risks

- **A live recording edited on the test track by mistake.** This is the biggest risk. Mitigation: live is the default when unsure, the skill refuses live recordings, and the build blocks edge-tts for live.
- **Kokoro pronunciation:** a local voice may stumble on Epic words. Fix it by spelling the word the way it should sound in the narration. Azure AI Speech (BAA) stays a backup option if quality ever falls short.
- **HyperFrames needs internet at render time** (it loads its animation library online). If offline, the build falls back to still cards.
- **The packaged recorder is untested on other staff PCs:** possible unsigned-app blocking or mic differences. The pilot settles this.
- **OpenAI narration quality may differ from Claude's.** Compare both on the same test recording before going live.
