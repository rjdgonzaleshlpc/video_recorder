# Click Recorder — Design

*Draft, 2026-12-04. Phase 2 of `training-video-app-plan.md`. Nothing built yet.*

## Why

Today, after recording, Claude has to work out every click from the video, frame by frame. That's slow, and some clicks get missed. If the recorder writes down each click as it happens, zooms land exactly on each click, the narration can name the exact button, and editing goes faster. This is the main thing that makes Clueso's zooms precise.

## What it does

A small Windows window with a name box, a **Record** button and a **Stop** button. While it records:

| Captures | Detail |
|---|---|
| Screen + microphone | One MP4, same quality as today's recordings. |
| Every mouse click | Time (seconds from the start of the video), x/y position in video pixels, and which mouse button. |
| A close-up of each click | A 480×240 screenshot centered on the cursor, taken at the moment of the click. |
| Typing bursts | The start and end time of each burst and where the cursor was. **Never the keys typed**, so no passwords or patient text are logged. |

When you press Stop, it saves into `raw/`:

```
raw/Refill Requests.mp4
raw/Refill Requests.clicks.json      [{ "t": 12.84, "x": 1040, "y": 745, "button": "left", "shot": "0007.png" }, { "t": 20.1, "type_end": 24.6, "x": 600, "y": 410 }, ...]
raw/Refill Requests clicks/0007.png  one close-up per click
```

## Epic runs in Citrix

Windows sees the Citrix window as a picture, so it can't read button names directly. The picture is sharp, so the close-up screenshots are enough: **Claude reads the labels from them during editing.** This approach is more accurate than built-in text recognition (OCR) and needs nothing installed. Text recognition at record time can be added later if it's ever needed.

## How editing uses it

- **`zoom_plan.py`:** if `clicks.json` exists, zooms anchor on the clicks.
  - Zoom in about 0.8 s before a click, onto that spot, and hold through any typing nearby.
  - Clicks close together in time and space share one zoom.
  - Motion detection stays as the fallback for recordings without a click log.
- **The skill, step 2:** the click list with close-ups replaces the frame sheets as the step map.
  - Each click becomes "time + exact label"; frame sheets are only needed in between.
  - Narration lines are timed to the logged clicks.
- **Later:** the same click list plus screenshots can produce a written step-by-step guide.

## Tools (all free)

- **Screen and mic:** ffmpeg (already installed), `gdigrab` for the screen and `dshow` for the microphone.
- **Window:** Python with tkinter (built in).
- **Click and typing hooks:** `pynput`, one small pip install.
- **Close-up screenshots:** Pillow (already installed).

## Key details for the builder

- **Clock sync:** click times must line up with video time to within about 0.1 s. Take the start time from when ffmpeg actually starts capturing, not from when the button was pressed. Verify with a test recording: click a visible on-screen timer and compare the two.
- **Display scaling and monitors:** Windows display scaling (125% or 150%) and multiple monitors shift click coordinates. Make the recorder DPI-aware, record one chosen monitor, and convert clicks to that monitor's pixels.
- **Microphone:** list the devices once (`ffmpeg -list_devices true -f dshow -i dummy`), save the choice in a small settings file, and show a live input level so a muted mic is obvious *before* recording.
- **Stopping:** send ffmpeg a clean stop (`q`) so the MP4 isn't corrupted. If the app crashes, the click log written so far is still saved.
- **The recorder's own window:** exclude its clicks from the log, and keep the window small or minimized while recording.

## Not included (for now)

- Reading labels with text recognition at record time.
- An editing screen (phase 4).
- Recording the system sound (only the mic).
- Logging which keys are typed.
- Uploading anywhere.

## Effort

| Part | Time |
|---|---|
| Recorder window, ffmpeg capture, click and typing log, close-ups | 2–3 days |
| `zoom_plan.py` uses click logs | 1 day |
| Skill update: step map from clicks, narration timed to clicks | ½ day |
| Test with a real Epic recording through Citrix | ½ day |

About **one week** in total.

## Decided

1. **One monitor.** Record the primary screen. No monitor picker.
2. **Microphone:** headset or built-in, so the recorder offers a dropdown of available mics, remembers the last choice, and shows a live level bar.
3. **Display scale is 100%**, so screen and video pixels match directly. Stay DPI-aware anyway (one line), so a later scale change doesn't silently break zoom positions.
