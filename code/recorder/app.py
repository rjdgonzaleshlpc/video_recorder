"""Training recorder: screen + mic + a log of every click (with a close-up), saved into raw/.
  python code/recorder/app.py
Pick a mic, say something until the level bar moves, type a name, press Record.
The window minimizes while recording; press F9 (or restore the window and press Stop) to finish.
Typing is logged only as "typing happened" (time + cursor position), never which keys.
"""
import ctypes, glob, json, os, queue, shutil, subprocess, sys, threading, time, zipfile, tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from PIL import ImageGrab
from pynput import keyboard, mouse

sys.path.insert(0, str(Path(__file__).parent))
from capture import finalize_cmd, level_cmd, list_mics, list_mics_cmd, long_silences, parse_video_start, record_cmd, silence_cmd
from clicklog import ClickLog, safe_name


class KillOnExitJob:
    """Windows job object: ffmpeg is killed when this app exits for any reason (crash, Task Manager),
    so an invisible ffmpeg never keeps recording or holding the mic."""
    def __init__(self):
        k = ctypes.windll.kernel32
        k.CreateJobObjectW.restype = ctypes.c_void_p
        self.h = k.CreateJobObjectW(None, None)

        class Limits(ctypes.Structure):   # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (64-bit layout)
            _fields_ = [("a", ctypes.c_int64 * 2), ("LimitFlags", ctypes.c_uint32), ("b", ctypes.c_byte * 124)]   # 144 bytes in total
        info = Limits(); info.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        assert ctypes.sizeof(info) == 144 and k.SetInformationJobObject(self.h, 9, ctypes.byref(info), ctypes.sizeof(info)), "job setup failed"

    def add(self, proc):
        k = ctypes.windll.kernel32
        k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k.AssignProcessToJobObject(self.h, ctypes.c_void_p(int(proc._handle)))


JOB = KillOnExitJob()

ctypes.windll.shcore.SetProcessDpiAwareness(2)   # click positions = screen pixels, even if display scaling changes later
PACKAGED = getattr(sys, "frozen", False)          # running as TrainingRecorder.exe on a recording person's PC
if PACKAGED:
    _docs = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, _docs)   # the real Documents folder, even if OneDrive moved it
    RAW = Path(_docs.value or Path.home() / "Documents") / "Training Recordings"
    SETTINGS = RAW / "recorder-settings.json"
else:
    RAW = Path(__file__).resolve().parents[2] / "raw"
    SETTINGS = Path(__file__).with_name("settings.json")
SHOT_W, SHOT_H = 480, 240
HEARD_DB = -50                                   # the mic counts as working once speech passes this level
NOWIN = subprocess.CREATE_NO_WINDOW
FFMPEG = str(Path(sys._MEIPASS) / "ffmpeg.exe") if PACKAGED else shutil.which("ffmpeg") or next(iter(glob.glob(os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe"))), "ffmpeg")


def ff(cmd):
    return [FFMPEG] + cmd[1:]


def bundle(name: str) -> Path:
    """One zip with everything the editor needs: video, click log and close-ups (unzip into raw/)."""
    z = RAW / f"{name}.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.write(RAW / f"{name}.mp4", f"{name}.mp4", zipfile.ZIP_STORED)           # video is already compressed
        zf.write(RAW / f"{name}.clicks.json", f"{name}.clicks.json", zipfile.ZIP_DEFLATED)
        for shot in sorted((RAW / f"{name} clicks").glob("*.png")):
            zf.write(shot, f"{name} clicks/{shot.name}", zipfile.ZIP_STORED)
    return z


class Recorder:
    def __init__(self):
        self.root = tk.Tk(); self.root.title("Training Recorder"); self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        settings = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
        out = subprocess.run(ff(list_mics_cmd()), capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
        mics = list_mics(out.stderr)

        f = ttk.Frame(self.root, padding=14); f.grid()
        ttk.Label(f, text="Video name").grid(row=0, column=0, sticky="w")
        self.name = tk.StringVar(); self.name.trace_add("write", lambda *_: self.refresh())
        ttk.Entry(f, textvariable=self.name, width=42).grid(row=1, column=0, columnspan=2, sticky="we", pady=(0, 8))
        ttk.Label(f, text="Microphone").grid(row=2, column=0, sticky="w")
        self.mic = ttk.Combobox(f, values=mics, state="readonly", width=40)
        if settings.get("mic") in mics: self.mic.set(settings["mic"])
        self.mic.bind("<<ComboboxSelected>>", lambda e: self.start_level())
        self.mic.grid(row=3, column=0, columnspan=2, sticky="we")
        self.bar = tk.Canvas(f, width=300, height=12, bg="#e6eaeb", highlightthickness=0); self.bar.grid(row=4, column=0, columnspan=2, sticky="w", pady=6)
        self.fill = self.bar.create_rectangle(0, 0, 0, 12, fill="#1d4b57", width=0)
        self.rec_btn = ttk.Button(f, text="● Record", command=self.record); self.rec_btn.grid(row=5, column=0, sticky="w", pady=(6, 0))
        self.stop_btn = ttk.Button(f, text="■ Stop (F9)", command=self.stop, state="disabled"); self.stop_btn.grid(row=5, column=1, sticky="e", pady=(6, 0))
        self.status = ttk.Label(f, text="", width=48, wraplength=330); self.status.grid(row=6, column=0, columnspan=2, sticky="w", pady=(8, 0))

        self.level, self.heard, self.level_proc, self.proc, self.note = -120.0, False, None, None, ""
        if not mics: self.say("No microphone found. Plug in your headset and reopen this window.")
        self.start_level(); self.tick()

    def say(self, text): self.status.config(text=self.note + text)

    # ---- mic preview -------------------------------------------------------------------
    def start_level(self):
        self.stop_level(); self.heard = False; self.refresh()
        if not self.mic.get(): return
        p = self.level_proc = subprocess.Popen(ff(level_cmd(self.mic.get())), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                               text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
        def read():
            for line in p.stdout:
                if "RMS_level=" in line:
                    v = line.split("=", 1)[1].strip()
                    self.level = float(v) if v not in ("-inf", "inf", "nan") else -120.0
        threading.Thread(target=read, daemon=True).start()

    def stop_level(self):
        if self.level_proc: self.level_proc.kill(); self.level_proc = None
        self.level = -120.0

    def refresh(self):
        ok = bool(self.mic.get()) and bool(self.name.get().strip()) and self.heard and self.proc is None
        self.rec_btn.config(state="normal" if ok else "disabled")
        if self.proc is None and self.mic.get() and not self.heard: self.say("Say something to test the microphone…")
        elif self.proc is None and self.heard and not self.name.get().strip(): self.say("Microphone works. Type a video name.")
        elif ok: self.say("Ready. The window hides while recording; press F9 to stop.")

    def tick(self):
        self.bar.coords(self.fill, 0, 0, max(0, min(300, (self.level + 60) * 5)), 12)
        if self.proc is None and not self.heard and self.level > HEARD_DB: self.heard = True; self.refresh()
        if self.proc is not None:
            if self.proc.poll() is not None and not self.stopping:   # ffmpeg died (mic unplugged, disk full…)
                self.stop(failed=True)
            else:
                self.root.title(f"Recording {int(time.time() - self.started) // 60}:{int(time.time() - self.started) % 60:02}")
        # input hooks must not call Tk from their thread, so they read this cached copy of the window's area
        r = self.root
        self.win_rect = (r.winfo_rootx(), r.winfo_rooty() - 40, r.winfo_rootx() + r.winfo_width(), r.winfo_rooty() + r.winfo_height()) \
            if r.state() == "normal" else None
        self.root.after(100, self.tick)

    # ---- recording ---------------------------------------------------------------------
    def record(self):
        self.stop_level()
        self.out_name = safe_name(RAW, self.name.get())
        RAW.mkdir(exist_ok=True)
        self.tmp = RAW / f"{self.out_name}.recording.mkv"
        self.shots = RAW / f"{self.out_name} clicks"; self.shots.mkdir(exist_ok=True)
        self.log = ClickLog(RAW / f"{self.out_name}.clicks.json", self.shots)
        self.stopping, self.stderr, self.started = False, "", time.time()
        primary = (ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1))
        self.proc = subprocess.Popen(ff(record_cmd(self.mic.get(), self.tmp, primary)), stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
        JOB.add(self.proc)
        threading.Thread(target=self.read_ffmpeg, daemon=True).start()
        self.shots_q, self.shot_errors = queue.Queue(), 0
        self.worker = threading.Thread(target=self.take_shots, daemon=True); self.worker.start()
        self.pointer = mouse.Controller()
        self.mouse_l = mouse.Listener(on_click=self.on_click); self.mouse_l.start()
        self.keys_l = keyboard.Listener(on_press=self.on_key); self.keys_l.start()
        self.rec_btn.config(state="disabled"); self.stop_btn.config(state="normal")
        self.note = ""; self.say(f"Recording as “{self.out_name}”…")
        self.root.after(300, self.root.iconify)

    def read_ffmpeg(self):
        for line in self.proc.stderr:
            self.stderr = (self.stderr + line)[-20000:]
            if self.log.t0 is None and (t0 := parse_video_start(self.stderr)) is not None:
                self.log.set_origin(t0)

    # The two hooks below run inside Windows' input hook: they only queue and return, because a slow
    # hook gets silently removed by Windows (typing logging and F9 would stop working).
    def on_click(self, x, y, button, pressed):
        if not pressed: return
        w = self.win_rect
        if w and w[0] <= x < w[2] and w[1] <= y < w[3]: return    # clicks on this window aren't part of the lesson
        self.shots_q.put(("click", time.time(), x, y, button.name))

    def on_key(self, key):
        if key == keyboard.Key.f9:
            self.root.after(0, self.stop); return
        self.shots_q.put(("key", time.time(), *self.pointer.position))   # the key itself is deliberately not used

    def take_shots(self):
        sw, sh = ImageGrab.grab().size
        while (item := self.shots_q.get()) is not None:
            try:
                if item[0] == "key":
                    self.log.key(*item[1:]); continue
                _, t, x, y, b = item
                name = self.log.click(t, x, y, b)
                if not name: continue
                x0 = min(max(0, x - SHOT_W // 2), sw - SHOT_W); y0 = min(max(0, y - SHOT_H // 2), sh - SHOT_H)
                ImageGrab.grab(bbox=(x0, y0, x0 + SHOT_W, y0 + SHOT_H)).save(self.shots / name)
            except Exception as e:      # e.g. lock screen or a UAC prompt: lose one close-up, keep logging
                self.shot_errors += 1; print("close-up failed:", e)

    def stop(self, failed=False):
        if self.proc is None or self.stopping: return
        self.stopping = True
        self.mouse_l.stop(); self.keys_l.stop()
        self.shots_q.put(None); self.worker.join(timeout=10)
        try:
            self.proc.stdin.write("q"); self.proc.stdin.flush()
        except OSError: pass
        try: self.proc.wait(timeout=30)
        except subprocess.TimeoutExpired: self.proc.kill()
        self.log.save()
        self.root.deiconify(); self.root.title("Training Recorder")
        out = RAW / f"{self.out_name}.mp4"
        clicks = sum(1 for e in self.log.events if "shot" in e)
        if self.log.t0 is not None and self.tmp.exists() and subprocess.run(ff(finalize_cmd(self.tmp, out)), creationflags=NOWIN).returncode == 0:
            self.tmp.unlink()
            warn = []
            if failed: warn.append("The recording stopped early (mic unplugged or disk full?). Clicks after that point have no video.")
            log = subprocess.run(ff(silence_cmd(out)), capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN).stderr
            for a, b in long_silences(log, time.time() - self.started):
                warn.append(f"No voice from {int(a) // 60}:{int(a) % 60:02} to {int(b) // 60}:{int(b) % 60:02}. Was the mic muted?")
            if self.shot_errors: warn.append(f"{self.shot_errors} click close-ups could not be taken.")
            if PACKAGED:
                z = bundle(self.out_name)
                self.note = f"Saved {z.name} — {clicks} clicks.\nSend this zip to the person who edits the videos.\n\n"
                subprocess.Popen(["explorer", "/select,", str(z)])       # show the zip, ready to send
            else:
                self.note = f"Saved raw/{out.name} — {clicks} clicks. Tell Claude: edit {self.out_name}\n\n"
            if warn:
                self.note = "⚠ " + "\n⚠ ".join(warn) + "\n\n" + self.note
                messagebox.showwarning("Check this recording", "\n".join(warn))
        else:
            self.note = f"Recording failed. Anything captured is kept in raw/{self.tmp.name}.\n\n"
            messagebox.showerror("Recording failed", self.stderr[-1500:] or "ffmpeg did not start.")
        SETTINGS.write_text(json.dumps({"mic": self.mic.get()}))
        self.proc = None; self.stop_btn.config(state="disabled"); self.name.set("")
        self.start_level()

    def close(self):
        if self.proc is not None: self.stop()
        self.stop_level(); self.root.destroy()


if __name__ == "__main__":
    Recorder().root.mainloop()
