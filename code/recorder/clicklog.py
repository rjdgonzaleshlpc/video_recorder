"""Click and typing log for a recording -> raw/<name>.clicks.json (rewritten after every event)."""
import json, os, re, threading
from pathlib import Path

BURST_GAP = 1.5      # keys closer than this belong to one typing burst


def safe_name(raw_dir: Path, name: str) -> str:
    """A file name Windows accepts that doesn't collide with an existing raw recording."""
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip().rstrip(".") or "Recording"
    cand, n = base, 1
    taken = lambda c: any((Path(raw_dir) / f).exists() for f in (f"{c}.mp4", f"{c}.recording.mkv", f"{c}.clicks.json", f"{c} clicks"))
    while taken(cand):                 # leftovers of a failed recording count too: they may be the only copy
        n += 1; cand = f"{base} {n}"
    return cand


class ClickLog:
    def __init__(self, path: Path, shots_dir: Path):
        self.path, self.shots_dir = Path(path), Path(shots_dir)
        self.t0 = None                 # wall-clock time of the first video frame
        self.events = []               # times stay absolute until t0 is known
        self.shots = 0
        self.lock = threading.Lock()   # clicks come from the screenshot worker, keys from the keyboard hook

    def set_origin(self, t0: float):
        with self.lock:
            self.t0 = t0
            self.events = [e for e in self.events if e["t"] >= t0]
            self._save()

    def click(self, t: float, x: int, y: int, button: str):
        with self.lock:
            if self.t0 is not None and t < self.t0: return None
            self.shots += 1; shot = f"{self.shots:04}.png"
            self.events.append({"t": t, "x": x, "y": y, "button": button, "shot": shot})
            self._save()
            return shot

    def key(self, t: float, x: int, y: int):
        """Only the time and cursor position are kept, never which key."""
        with self.lock:
            if self.t0 is not None and t < self.t0: return
            last = next((e for e in reversed(self.events) if "type_end" in e), None)
            if last and t - last["type_end"] <= BURST_GAP: last["type_end"] = t
            else: self.events.append({"t": t, "type_end": t, "x": x, "y": y})
            self._save()

    def save(self):
        with self.lock: self._save()

    def _save(self):
        if self.t0 is None: return     # nothing meaningful to write yet
        rel = lambda v: round(v - self.t0, 2)
        out = []
        for e in sorted(self.events, key=lambda e: e["t"]):
            e = dict(e, t=rel(e["t"]))
            if "type_end" in e: e["type_end"] = rel(e["type_end"])
            out.append(e)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)     # never leave half a file behind
