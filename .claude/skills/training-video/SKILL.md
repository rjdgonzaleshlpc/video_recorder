---
name: training-video
description: >-
  Turn a raw Epic/EpicCare screen recording into the clinic's standard polished training video. The result has the Healthy Living Primary Care title slide with chapters, a rewritten and clearer AI voice-over (Ava), automatic zoom-ins on on-screen actions, chapter header bars, burned-in captions plus a .srt, quiet background music, and the branded end card. Use this whenever someone in the trainingvids folder wants a recording in raw/ edited, enhanced, narrated, captioned, made "like the others", or "do the usual" — even if they only name the file. Also use it to rebuild or tweak an already-edited video: fix a word in the narration, move a chapter, or remove a zoom.
---

# Training video

Every training video gets the same treatment so the library looks consistent. This skill holds the decisions already made with the user, so they never need repeating in a prompt. Folders are relative to the `trainingvids` project root:

| Folder | Holds |
|---|---|
| `raw/` | Original recordings. Never modify them. |
| `edited/` | Finished videos: `<name> - enhanced vN.mp4` + `.srt`. |
| `assets/` | The logo, `Healthy Living Primary Care.png`. |
| `narration/` | One script per video, `<raw name>.tsv`. This is the main thing you write. |
| `code/` | The pipeline. |
| `_build/` | Scratch space, safe to delete. Voice clips and music are shared; each video has its own subfolder. |

## The standard look (already built into `code/build_video.py`)

- **Intro (6 s), animated with HyperFrames.** The user asked for a more professional, presentable look (2026-12-04). It's a calm sequence on a soft teal wash, with a slow push-in:
  - the logo rises in;
  - then "EPICCARE TRAINING FOR CLINIC STAFF";
  - the title slides up out of a mask;
  - a divider draws;
  - the numbered chapters stagger in (up to 10, in rows of 5).

  It crossfades into the recording. `code/cards.py` fills `code/hyperframes/title/template.html` with the title and chapters and renders it to `_build/<video>/title.mp4`. It only re-renders when the text changes, and a render takes about 1 minute.
- **Outro (5 s), animated with HyperFrames:** the logo, then a rule, "Folsom · Fair Oaks" and "THANK YOU FOR WATCHING". It comes from `code/hyperframes/end/index.html`, is rendered once to `_build/end.mp4`, and is shared by all videos.
- **How HyperFrames runs:** it renders HTML and GSAP in your installed Chrome, through the HyperFrames plugin's CLI. It's free and local, with telemetry turned off, and has no HeyGen account or paid features. If it can't run, the build prints a note and falls back to the still Pillow cards, so a video always gets made. Mention that in the report.
- **Changing the look of every video:** edit those two HTML files (fonts in `assets/fonts`, brand colors in the `:root` variables), then run `npx hyperframes check` in that folder. Keep animations on transform and opacity only; HyperFrames rejects animating letter-spacing or layout.
- **Recording:**
  - sits in a rounded panel with a soft shadow;
  - a header bar shows "CHAPTER n / N", the chapter name and progress dashes.
- **Magnifier callouts** (`@magnify` lines, `code/magnify.py`): one small control is enlarged about 2× in place on a rounded white card with a teal border and soft shadow, while the rest of the screen stays still. Examples: a button, a checkbox row, a field. The card fades in and out over 0.25 s. You choose these yourself (step 2); nothing places them automatically.
- **Zooms:** the user asked for them to stay calm, since too much zooming in and out is distracting.
  - smooth zoom-ins (1.5× from clicks, at most 1.6× from motion) onto the area where the action is happening, then back out;
  - a lone click gets no zoom; use a magnifier if it matters;
  - zooms less than 3 s apart glide from spot to spot without zooming out;
  - any zoom that overlaps a magnifier is dropped;
  - picked automatically by `code/zoom_plan.py`: from the click log when the recorder made one, otherwise from on-screen motion during each narration line.
- **Voice:** **Kokoro "Heart"** (`af_heart`, speed 0.95), chosen by the user on 2026-12-04 after comparing samples. It's a warm US female voice.
  - **Runs on this PC:** the narration text never leaves it, so it's usable for the HIPAA live track too.
  - **License:** Apache-2.0 model.
  - **How it runs:** `code/kokoro_tts.py` runs in its own Python 3.12 environment, `~/.video-cleanup/tts/kokoro-venv`, with the model in `~/.video-cleanup/tts/kokoro/`. Voice clips are cached in `_build/tts_*.wav`.
  - **Fallback:** if Kokoro fails, test videos fall back to the Ava cloud voice (edge-tts) and the build prints a note. Mention that in the report. Live videos must never fall back.
  - **Pronunciation:** if Kokoro mispronounces a word, write it in the narration the way it should sound (e.g. "Pend" rather than an abbreviation) and note it in the glossary.
  - **Loudness:** mixed to −16 LUFS.
- **Captions:** burned in, plus a separate `.srt` file.
  - They sit in their own strip **below** the screen panel: dark teal Segoe UI Semibold, no box, one line of up to 72 characters.
  - The panel is sized to the recording's shape and leaves room for that strip.
  - Captions never cover the Epic screen. The user asked for this because the old white-on-dark box hid parts of the view.
- **Music:**
  - a soft synthesized pad (`code/music.py`, no licensing issues);
  - about −30 LUFS;
  - ducks under the voice and swells a little on the title and end cards.
- **Pacing (the voice sets the speed):** `code/retime.py` changes the recording's speed line by line, so narration is never rushed and there's no dead air. The user decided this on 2026-12-04.
  - **The voice needs more time than the action:** that stretch is slowed down, never below 0.6×.
  - **After a line:** a 0.6 s pause at normal speed. Then the rest plays at 2× while the screen is moving, or at 4× while it's still (loading).
  - **A still screen that would show for more than 3 s even at 4×:** its middle is cut, keeping 6 s of recording at each end. Nothing else is ever cut.
  - **Sync:** zooms, captions and chapters follow the speed map automatically. The build prints what it did, e.g. "retimed 73s -> 71s: slowed 19s, sped up 3s, cut 0s".

Change the look only when the user asks. If they want a different style permanently, edit the constants in `build_video.py` and mention it, because it affects every future video.

## Workflow

Run commands from the project root. ffmpeg must be on PATH. In PowerShell, refresh it first with:

```
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
```

### 0a. Recordings from other staff

Other staff record on their own PCs with the packaged app, `recorder-app/TrainingRecorder.zip`. It includes its own ffmpeg, so they need no Python or setup. Each recording comes back as `<name>.zip`, holding `<name>.mp4`, `<name>.clicks.json` and `<name> clicks/`. When the user mentions a recording and `raw/<name>.zip` exists, or they hand you a zip, extract it into `raw/` without overwriting existing files, then continue as usual. The zip can be deleted after extracting.

To rebuild the app after changing `code/recorder/`:

```
python -m PyInstaller --noconfirm --clean --windowed --onedir --name TrainingRecorder --paths code/recorder --add-binary "<ffmpeg.exe>;." --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 --workpath _build/pyinstaller --specpath _build/pyinstaller --distpath recorder-app code/recorder/app.py
```

Then copy `HOW TO RECORD.txt` back in and re-zip the folder. The packaged app saves recordings to the user's Documents\Training Recordings folder, not to `raw/`.

### 0. Recording (when the user asks how to record)

Run `python code/recorder/app.py`. The first time, run `pip install pynput`.

1. Pick a microphone and speak until the level bar moves.
2. Type a name and press Record. The window hides.
3. Press **F9** to stop.

It saves three things in `raw/`:
- `<name>.mp4`;
- `<name>.clicks.json`: every click's time, x and y, plus typing bursts, never the keys;
- `<name> clicks/NNNN.png`: a 480×240 close-up around each click.

Epic runs in Citrix, so Windows can't read button names, but the close-ups are sharp enough to read.

The recorder captures only the **primary** screen. The user has a second monitor, and early test recordings captured both at 3840 px wide. If a raw video is wider than one screen, crop the Epic screen into `_build/<name>/<name>.mp4`, copy `<name>.clicks.json` next to it, and build from that path. Primary-screen click coordinates start at 0,0, so they stay valid. The build converts any recording to a steady 25 fps, since screen captures can drop frames.

If the trainer didn't speak (a silent recording), skip transcription and narrate entirely from the click map. If a recording crashed, `raw/<name>.recording.mkv` holds what was captured. Convert it with `ffmpeg -i "<name>.recording.mkv" -c copy "<name>.mp4"`.

### 1. Transcribe

```
python code/transcribe.py "raw/<video>.mp4"
```

This writes `_build/<video>/transcript.srt`. Whisper runs locally inside ffmpeg; on CPU, a 17-minute video takes a few minutes. Also check the video length and grab a few frames (`ffmpeg -ss T -i … -frames:v 1 f.png`), so you know which Epic screens are shown.

### 2. Write `narration/<video>.tsv`

This is where the quality comes from. Trainers often speak in summaries ("add your orders and pend them") while the screen shows five separate clicks, and they leave long silent stretches. The user watched an early version and complained about exactly this: there were too many silent moments, and the orders section "rushed too much and the instructions [were] not exact." So the narration must follow **what the screen actually shows**, not just what the trainer said.

1. **Map the on-screen steps first.**

   **If `raw/<name>.clicks.json` exists, start from it.** Each click has an exact time and a close-up in `raw/<name> clicks/`. Read the close-ups to get the exact Epic label, and keep a "time → label" list. Typing bursts tell you when a field was filled in. Use frame sheets only to see what happened between clicks (windows opening, scrolling). Zooms come from the clicks automatically.

   Ignore clicks that aren't part of the lesson, such as clicks on the taskbar to stop the recording or stray clicks. Don't narrate them; if one gets a zoom, remove it from `zooms.json`.

   Without a click log, make timestamped frame sheets of the whole recording, every 2–3 s, plus every 1 s in busy stretches (tile with `fps=1/2,scale=958:-1,tile=3x4`). Zoom into crops to read button labels. For each click, write down the time, the exact Epic label (Add Order, Dx Association, Problems, Accept, Dismiss and Continue, Pend Orders…) and what changed on screen.
2. **Narrate every meaningful step, in order, close to when it happens.** Name the exact button. Where the trainer explained why, add the why. Cover the silent stretches with the steps happening in them. Silence is only fine during a page load or a pause of a couple of seconds.
3. **Keep lines about as long as their action.** The build slows the video for a line that needs more time, and speeds up quiet stretches (see Pacing). So you don't have to squeeze wording into tight gaps. Still:
   - Write the explanation the step deserves.
   - Avoid lines that need more than about 1.6× their on-screen time. Slowing is capped at 0.6×; beyond that, the voice gets sped up and pushes the next line, which sounds rushed.
   - If the build prints "runs past its slot", shorten that line.

   Ava reads about 2.3–2.8 words per second. Abbreviations like "PT/INR" take longer to say than their length suggests.

4. **Add magnifiers for the small things staff must find.** Add one when the narration names a small control: a button like Accept or Pend Orders, a checkbox row, a single field or link. The user asked for this Clueso-style highlight.
   - **Line format:** `@magnify<TAB>start<TAB>end<TAB>x,y,w,h` (optional 5th column: scale, default 2).
   - **Units:** recording seconds and recording pixels.
   - **Timing:** start about 1 s before the click, so viewers see the control *before* it changes, and end about 1 s after.
   - **The box:** fit it tightly around the control, plus a few pixels. Find the coordinates from a click close-up (its top-left is the click minus 240,120, kept inside the screen) or from a frame crop with a pixel ruler. Look at the frame to confirm.
   - **How many:** use them sparingly, about one per key step, not on every click. Never two at once.
   - **After building,** check each magnifier on a frame. It must show the control as it looks *before* the click.
5. **Watch the amount of zooming.** After `zoom_plan.py`, read `_build/<video>/zooms.json`. If zooms come more often than about one every 10–15 s, or jump between distant spots, delete the weaker ones and keep the zooms that show a form being filled in or a window opening. Calm beats busy. A magnifier on the one control that matters is often better than a zoom.

Write the file in this format, with TAB-separated columns:

```
@title	Workflow of a Follow-up Visit
@chapter	0	Opening the Chart
@chapter	30	Reviewing Vitals
0.0	In this video, we'll go over the usual flow when seeing a follow-up patient.
13.1	The first thing to do when you open the chart is click Expand All, ...
```

- **Times** are seconds in the raw recording. Start a line that describes a click about 0.5–1 s before the click happens, so the viewer hears the instruction as they see it done. Use your frame map for that. The transcript cues are only a rough guide, because trainers often talk before or after they click.
- **One line per step or thought**, usually one short sentence. Busy stretches need several short lines; calm stretches can take one longer one.

  If a line is too long for its gap, the build speeds it up (up to 1.2×) and pushes the next line later. Both sound rushed, so aim for **zero** "runs past its slot" notes.
- **Gaps:** don't add filler lines just to cover waiting. The build speeds quiet stretches up to 2× or 4×. Do narrate every meaningful step, though: if a step goes unnarrated, it just zips past at 2×.
- **Chapters:**
  - 3–10 of them: 3–5 for a short clip, up to 10 for a long walkthrough;
  - short title-case names, 2–5 words;
  - each placed at the narration line where the topic changes;
  - the first chapter always starts at 0.
- **Title:** a plain description of the workflow, title case, under about 40 characters so it fits on one line.

**Improving the explanation** (the user asked for this explicitly). Rewrite the trainer's speech into clear, calm narration addressed to "you":

- Keep every instruction, tip, number and warning. Drop filler such as "right?", "like", "let's say for example", repetitions and false starts. Merge broken sentences.
- Make each step concrete: name the button or section exactly as Epic labels it, then say what it does or why it matters.

  Example: the trainer says "click mark as reviewed, then mark all the if they're taking". Write: "Click Mark as Reviewed, then Mark All Taking if they're taking all their medicines."
- Where the trainer says the reason behind a step, keep it. Staff remember the why.
- Speak to clinic staff at a neutral, professional level. Don't add advice, policies or clinical claims the trainer didn't say. This is medical training: an invented fact is worse than a missing one.
- Describing what the screen shows (a button clicked, a window that opens) is fine even if the trainer didn't say it, because it's exact. Keep a list of those screen-only lines and report them, because the user may want different instructions there. Example: a medication warning the trainer silently dismissed.
- Keep the trainer's own examples, names and doses, but check them against the glossary. A misheard drug name or code is the most likely error.
- Write numbers the way a voice should say them: "20 milligrams", "Control E", "99214".

**Fixing misheard terms:** speech-to-text garbles Epic and medical vocabulary. Check every unusual word against `references/epic-glossary.md`, which lists the confirmed correct terms and the mishearings seen so far. When you can't confirm a word from the glossary or a frame, keep your best guess in the script, but list it for the user to verify. Don't silently guess.

### 3. Build

```
python code/build_video.py "raw/<video>.mp4"
```

- It creates the zoom plan and music automatically if they're missing.
- Voice clips are cached, so a rebuild after small script edits only re-voices the changed lines.
- It takes about 15–25 minutes for a 17-minute video; run it in the background.
- Output: `edited/<video> - enhanced vN.mp4` + `.srt`, with N one higher than the newest existing version. Earlier versions are never overwritten.
- If you rebuild to fix your own attempt before the user has seen it, delete that unseen attempt first. Version numbers should only count versions the user actually received.
- If you changed line **times**, rerun `python code/zoom_plan.py "raw/<video>.mp4"` first. The zoom plan follows the narration windows, and the build doesn't remake an existing one.

### 4. Check before reporting

- Grab frames from the output:
  - the title at about 2 s;
  - two or three zoomed moments (see `_build/<video>/zooms.json` + 5 s offset);
  - a chapter change;
  - the end card;
  - the moments with the longest captions.

  Look at them. Check that each caption fits on one line in the strip below the screen, and that the caption matches the action on screen at that moment.
- Loudness: `ffmpeg -i out.mp4 -af ebur128 -f null -`. It should be about −16 LUFS overall. Much lower usually means long silent stretches, which go back to step 2.
- The build log should have no "runs past its slot" notes.

### 5. Report to the user

Keep the report short and plain:
- the output file name and length;
- the chapter list;
- how many zooms;
- **the words to verify**: misheard or uncertain terms, doses, codes and names, each with its timestamp in the finished video (raw time + 5 s);
- **screen-only lines**: steps you narrated from the screen that the trainer didn't say, with timestamps;
- that you can't hear the result, so they should listen to a few spots you name.

Then offer the usual tweaks: change a word, move a chapter, remove or add a zoom (edit `zooms.json` and rebuild), or change the music level.

## Learning

When the user corrects a term, add it to `references/epic-glossary.md` (correct form + what Whisper heard). When they change a style preference, update this file or `build_video.py`, so the next video gets it right the first time.

## Privacy

**Two tracks (decided 2026-12-04, see `docs/training-video-app-plan.md`):**
- **Test recordings:** Claude Code edits them with this skill.
- **Live recordings with real patient data:** never edit them here. Only the HIPAA pipeline handles them, using Azure OpenAI and Azure Speech under BAAs.
- **If a recording is marked live,** or the user says it has real patient data, stop. Don't open its frames, transcript or close-ups. Say that it belongs to the live track.
- **Live recordings live in `live/`** (git-ignored). The user edits them with **Codex on their Azure OpenAI deployment (BAA)**, following `AGENTS.md`. The user decided this on 2026-12-04: Codex is used only for that editing, and all tool building and maintenance stays in Claude Code.
- **Never read anything under `live/`.** `.claude/settings.json` blocks reading and writing there; don't work around it with shell commands. When fixing tools, test with test recordings only.
- **Any change to the workflow** (paths, steps, rules) must also be reflected in `AGENTS.md`, so Codex stays in step.

These are recordings of **test patients** only. The narration text goes to Microsoft's voice service (edge-tts), which has no BAA. If a frame or the transcript shows what looks like a real patient's name or details, stop and ask before building.
