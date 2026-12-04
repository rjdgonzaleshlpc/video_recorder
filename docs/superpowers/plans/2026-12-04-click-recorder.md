# Click Recorder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A small Windows recorder that saves the screen and microphone plus a log of every click, with a close-up screenshot of each one, so the `training-video` skill can place zooms and time narration on real clicks.

**Architecture:**
- **Pure logic, unit-tested:** the click log, the ffmpeg command building and zoom planning from clicks.
- **Thin edges, checked by a manual test recording:** the tkinter window and the input hooks.
- **Capture:** ffmpeg captures to a temporary MKV with wall-clock timestamps. The first video frame's timestamp becomes the time origin for clicks; the MKV is then remuxed to MP4.

**Tech Stack:**
- Python 3.15 and tkinter (built in);
- ffmpeg 9.1 (`gdigrab` + `dshow`);
- `pynput` (new, `pip install pynput`);
- Pillow (installed).

**Spec:** `docs/2026-12-04-click-recorder-design.md`

## Global Constraints

- One monitor, the primary screen, at 100% display scale. The process still calls `ctypes.windll.shcore.SetProcessDpiAwareness(2)` at startup.
- Outputs go to `raw/<name>.mp4`, `raw/<name>.clicks.json` and `raw/<name> clicks/NNNN.png` (4-digit, starting at `0001.png`).
- Close-ups are 480×240, centered on the cursor and clamped to the screen edges.
- Typing is logged only as bursts (start, end, cursor position). **Never store key values.**
- Click times are seconds from the first video frame, rounded to 0.01 s, and must match video time to within 0.1 s.
- The video is 25 fps, H.264 (libx264, crf 18, preset veryfast while capturing, so the PC isn't overloaded), with AAC mono audio.
- The settings file is `code/recorder/settings.json`, holding `{"mic": "<dshow device name>"}`.
- The project folder is not a git repo, so there are no commit steps. Run the tests with `python -m pytest tests -q` (one-time `pip install pytest`).

## Review Focus

1. **Silent recording:** no mic chosen, or the mic is muted. Record stays disabled until a mic is picked, and the level bar must visibly move before recording starts. *(Task 4)*
2. **Name collision:** a `raw/<name>.mp4` already exists. Refuse, and suggest `<name> 2`; never overwrite a raw file. *(Task 1, `safe_name`)*
3. **Crash mid-recording:** the click log is rewritten to disk after every event, so a crash keeps every click logged so far. *(Task 1)*
4. **Clicks on the recorder's own window,** or before the first frame (negative time): drop them. *(Task 1 + Task 4)*
5. **Long recordings (30+ minutes):** close-ups are written to disk as they're taken, and nothing accumulates in memory except the event list. *(Task 4)*

---

### Task 1: Click log (pure logic)

**Files:**
- Create: `code/recorder/clicklog.py`
- Test: `tests/test_clicklog.py`

**Interfaces:**
- Produces:
  - `class ClickLog(path: Path, shots_dir: Path)`
  - `.set_origin(t0: float)`: the wall-clock time of the first frame. Events logged before this are queued and re-timed once it's set.
  - `.click(t: float, x: int, y: int, button: str) -> str | None`: returns the shot file name (`"0001.png"`), or None when dropped (t < t0).
  - `.key(t: float, x: int, y: int)`: extends the current typing burst if the gap to the last key is ≤ 1.5 s, otherwise starts a new one.
  - `.save()`: writes JSON (a list of events, sorted by `t`). It's called automatically at the end of `click`/`key`.
  - `safe_name(raw_dir: Path, name: str) -> str`: strips characters Windows doesn't allow in file names, and adds ` 2`, ` 3`… if `raw/<name>.mp4` exists.
  - Event shapes:
    - `{"t": 12.84, "x": 1040, "y": 745, "button": "left", "shot": "0001.png"}`
    - `{"t": 20.1, "type_end": 24.6, "x": 600, "y": 410}`

- [ ] **Step 1: Write the failing tests**

```python
def test_click_times_are_relative_and_rounded(tmp_path):
    log = ClickLog(tmp_path / "a.clicks.json", tmp_path / "shots"); log.set_origin(1000.0)
    assert log.click(1012.843, 10, 20, "left") == "0001.png"
    assert json.loads((tmp_path / "a.clicks.json").read_text())[0] == {"t": 12.84, "x": 10, "y": 20, "button": "left", "shot": "0001.png"}

def test_click_before_origin_is_dropped(tmp_path):
    log = ClickLog(tmp_path / "a.json", tmp_path / "s"); log.set_origin(1000.0)
    assert log.click(999.5, 1, 1, "left") is None

def test_events_before_origin_known_are_retimed(tmp_path):
    log = ClickLog(tmp_path / "a.json", tmp_path / "s"); log.click(1002.0, 1, 1, "left"); log.set_origin(1000.0)
    assert json.loads((tmp_path / "a.json").read_text())[0]["t"] == 2.0

def test_keys_merge_into_bursts_and_store_no_keys(tmp_path):
    log = ClickLog(tmp_path / "a.json", tmp_path / "s"); log.set_origin(0)
    for t in (5.0, 5.4, 6.8): log.key(t, 300, 200)
    log.key(9.0, 300, 200)
    ev = json.loads((tmp_path / "a.json").read_text())
    assert ev == [{"t": 5.0, "type_end": 6.8, "x": 300, "y": 200}, {"t": 9.0, "type_end": 9.0, "x": 300, "y": 200}]

def test_safe_name_never_overwrites(tmp_path):
    (tmp_path / "Refills.mp4").touch()
    assert safe_name(tmp_path, "Refills") == "Refills 2"
    assert safe_name(tmp_path, 'a/b:c?') == "abc"
```

- [ ] **Step 2:** Run `python -m pytest tests/test_clicklog.py -q`. Expected: FAIL (module not found).
- [ ] **Step 3:** Implement `ClickLog` and `safe_name` in `code/recorder/clicklog.py`. Write the JSON to a temp file, then `os.replace`, so a crash never leaves half a file.
- [ ] **Step 4:** Run the same command. Expected: 5 passed.

---

### Task 2: Capture commands and time origin

**Files:**
- Create: `code/recorder/capture.py`
- Test: `tests/test_capture.py`

**Interfaces:**
- Produces:
  - `list_mics(ffmpeg_output: str) -> list[str]`: parses the audio device names from `ffmpeg -list_devices true -f dshow -i dummy` stderr.
  - `record_cmd(mic: str, tmp_mkv: Path) -> list[str]`: `ffmpeg -y -f gdigrab -framerate 25 -draw_mouse 1 -i desktop -f dshow -i audio=<mic> -copyts -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p -c:a aac -ac 1 <tmp_mkv>`. The process is started with stdin=PIPE; stop it by writing `q`.
  - `first_frame_wallclock(tmp_mkv: Path) -> float`: the first video packet's pts in seconds, from `ffprobe -select_streams v:0 -show_entries packet=pts_time -read_intervals %+#1`. gdigrab stamps frames with wall-clock time, so this matches `time.time()`.
  - `finalize_cmd(tmp_mkv: Path, out_mp4: Path, t0: float) -> list[str]`: remux with `-ss` / `-output_ts_offset` so video starts at 0, using `-c copy -movflags +faststart`.
  - `level_cmd(mic: str) -> list[str]`: mic preview printing RMS once per 0.1 s via `astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-`, `-f null -`.

- [ ] **Step 1: Write the failing tests**

```python
SAMPLE = '[dshow @ 0] "Integrated Camera" (video)\n[dshow @ 0] "Headset Microphone (Jabra)" (audio)\n[dshow @ 0]   Alternative name "@device_cm_x"\n[dshow @ 0] "Microphone Array (Realtek)" (audio)\n'
def test_list_mics_only_audio():
    assert list_mics(SAMPLE) == ["Headset Microphone (Jabra)", "Microphone Array (Realtek)"]
def test_record_cmd_has_wallclock_and_mic(tmp_path):
    c = record_cmd("Headset Microphone (Jabra)", tmp_path / "x.mkv")
    assert "gdigrab" in c and "audio=Headset Microphone (Jabra)" in c and "-copyts" in c and c[-1].endswith("x.mkv")
```

- [ ] **Step 2:** Run `python -m pytest tests/test_capture.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement the five functions in `code/recorder/capture.py`.
- [ ] **Step 4:** Run the tests. Expected: 2 passed.
- [ ] **Step 5: Spike-check the clock assumption by hand.** Record about 10 s with `record_cmd`, and note `time.time()` just before starting. Check that `first_frame_wallclock(tmp)` is within 1 s after that. If it isn't (the pts isn't wall-clock), switch the origin to "the `time.time()` when stderr shows the first `frame=` line minus 1/25 s". Write down which method was used in a comment in `capture.py`. Task 5 checks the 0.1 s target end to end.

---

### Task 3: Zooms from clicks

**Files:**
- Modify: `code/zoom_plan.py`. Add the function; in the main flow, use clicks when `raw/<stem>.clicks.json` exists and fall back to motion detection otherwise.
- Test: `tests/test_zoom_from_clicks.py`

**Interfaces:**
- Produces: `zooms_from_clicks(events: list[dict], W: int, H: int, total: float) -> list[dict]`. It returns the same dicts `build_video.py` already reads: `{"start", "end", "zoom", "cx", "cy"}`.
- Rules:
  1. Group events in time order. An event joins the current group when its gap to the group's last event is < 4.0 s **and** its distance to the group's center is < 0.25·W.
  2. Each group zooms from `start = first t − 0.8` (≥ 0) to `end = max(last t, last type_end) + 2.0` (≤ total − 0.5); a single click therefore zooms for 2.8 s.
  3. The zoom center is the group's mean x/y; the zoom level is 1.6.
  4. Drop groups shorter than 2.5 s.
- To keep the zoom away from screen edges, the center needs no extra clamping: `build_video.zoom_exprs` already clamps x/y.

- [ ] **Step 1: Write the failing tests**

```python
def test_nearby_clicks_share_one_zoom():
    ev = [{"t": 10, "x": 1000, "y": 500}, {"t": 12, "x": 1050, "y": 520}]
    assert zooms_from_clicks(ev, 1920, 1080, 60) == [{"start": 9.2, "end": 14.0, "zoom": 1.6, "cx": 1025, "cy": 510}]
def test_far_or_late_click_starts_new_zoom():
    ev = [{"t": 10, "x": 100, "y": 100}, {"t": 11, "x": 1800, "y": 900}, {"t": 30, "x": 1800, "y": 900}]
    assert len(zooms_from_clicks(ev, 1920, 1080, 60)) == 3
def test_typing_extends_zoom_and_clamps_to_video():
    ev = [{"t": 0.3, "x": 500, "y": 400}, {"t": 1.0, "type_end": 58.9, "x": 500, "y": 400}]
    z = zooms_from_clicks(ev, 1920, 1080, 60)[0]
    assert z["start"] == 0 and z["end"] == 59.5
```

- [ ] **Step 2:** Run `python -m pytest tests/test_zoom_from_clicks.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement it. Move the module-level script code in `zoom_plan.py` under `if __name__ == "__main__":` so the test can import the function.
- [ ] **Step 4:** Run the tests, then `python code/zoom_plan.py "raw/Pre-Charting.mp4"`. Expected: tests pass, and Pre-Charting (no click log) still gives "2 zooms", proving the fallback is unchanged.

---

### Task 4: Recorder window and input hooks

**Files:**
- Create: `code/recorder/app.py`, run as `python code/recorder/app.py`.

**Interfaces:**
- Consumes: Task 1 `ClickLog` and `safe_name`; Task 2 `list_mics`, `record_cmd`, `first_frame_wallclock`, `finalize_cmd`, `level_cmd`.

The window has these controls:
- a name box;
- a mic dropdown, filled from `list_mics` and pre-selected from `settings.json`;
- a level bar fed by `level_cmd` while idle;
- a **Record** button, disabled until a mic is chosen and the name is non-empty;
- an elapsed-time label;
- a **Stop** button.

On Record:
1. Stop the level preview.
2. Resolve the name with `safe_name`.
3. Start ffmpeg with `record_cmd`.
4. Start `pynput` mouse and keyboard listeners.
5. Minimize the window.

Mouse `on_click` (pressed only):
- Ignore the click if it's inside the recorder window's rectangle.
- Otherwise put `(time.time(), x, y, button)` on a queue.
- A worker thread grabs `PIL.ImageGrab.grab(bbox)` for the 480×240 box (clamped to the screen), calls `log.click`, and saves the PNG under the returned name.

Keyboard `on_press`: call `log.key(time.time(), *mouse.position)`, and nothing else. Don't touch the key argument.

About 2 s after start, call `log.set_origin(first_frame_wallclock(tmp))`. Retry until the MKV has a packet.

On Stop:
1. Write `q` to ffmpeg and wait.
2. Run `finalize_cmd` into `raw/<name>.mp4` and delete the temp MKV.
3. Call a final `log.save()`.
4. Show "Saved: raw/<name>.mp4 — N clicks".
5. Save the mic choice to `settings.json`.

- [ ] **Step 1:** Implement `app.py` as above. Add `pynput` to the one-time setup line in the skill (Task 5).
- [ ] **Step 2: Manual check.** Launch it, pick a mic, and confirm the level bar moves when you speak. Record 20 s with 5 clicks and some typing, then Stop. Expected:
  - `raw/<name>.mp4` plays with sound;
  - `.clicks.json` has 5 click events plus typing bursts with no key values;
  - there are 5 PNGs, each showing what was under the cursor;
  - clicks on the recorder window itself are absent.
- [ ] **Step 3: Kill test.** Start a recording, click 3 times, end the process in Task Manager. Expected: `.clicks.json` holds those 3 clicks.

---

### Task 5: Timing check and skill update

**Files:**
- Modify: `.claude/skills/training-video/SKILL.md`, steps 1–2.

- [ ] **Step 1: End-to-end timing.** Open an online stopwatch, record it, and click it 5 times. For each logged `t`, extract `ffmpeg -ss <t> -i raw/<name>.mp4 -frames:v 1` and confirm the click ring or pressed state is visible in that frame. Expected: all 5 match within 0.1 s, about 2–3 frames at 25 fps. If they don't, fix the origin method in Task 2 Step 5 and repeat.
- [ ] **Step 2: Update the skill.**
  - **Recording:** `python code/recorder/app.py` (first time: `pip install pynput`).
  - **Step 2:** when `raw/<name>.clicks.json` exists, build the step map from it. Read each close-up in `raw/<name> clicks/` for the exact Epic label, use frame sheets only between clicks, and start each narration line about 0.5–1 s before its click.
  - **Zooms:** come from clicks automatically.
- [ ] **Step 3: Real run.** Record a short Epic workflow through Citrix, then run the skill ("edit <name>"). Expected:
  - zooms land on the clicked buttons;
  - every narrated button name matches its close-up;
  - the build has no "runs past its slot" notes.
