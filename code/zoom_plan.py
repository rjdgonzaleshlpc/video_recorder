"""Plan zooms -> _build/<video>/zooms.json
  python code/zoom_plan.py "raw/<video>.mp4"
With a click log (raw/<video>.clicks.json from the recorder), zooms land on the real clicks.
Without one, on-screen motion is measured during each narration line (narration/<video>.tsv); a window
gets a zoom only when its activity stays in one compact area. Full-screen changes (page loads, scrolls) are ignored.
Re-run it after changing narration timings; build_video.py only creates it when missing.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent.parent   # project root
FPS, SW = 5, 482                       # motion analysis rate and width
GAP, LEAD, TAIL, ZOOM, MIN_LEN = 4.0, 0.8, 2.0, 1.5, 2.5   # click grouping and zoom timing (seconds)
# zooms are kept calm on purpose: a lone click gets no zoom (a magnifier is better for one small target)


def zooms_from_clicks(events: list[dict], W: int, H: int, total: float) -> list[dict]:
    """One zoom per group of clicks/typing that are close in time (< 4 s apart) and place (< 1/4 screen width)."""
    groups = []
    for e in sorted(events, key=lambda e: e["t"]):
        g = groups[-1] if groups else None
        if g:
            cx, cy = np.mean([p["x"] for p in g]), np.mean([p["y"] for p in g])
            last = max(max(p["t"], p.get("type_end", p["t"])) for p in g)
            if e["t"] - last < GAP and np.hypot(e["x"] - cx, e["y"] - cy) < 0.25 * W:
                g.append(e); continue
        groups.append([e])
    zooms = []
    for g in groups:
        if len(g) < 2: continue
        start = max(0.0, g[0]["t"] - LEAD)
        end = min(max(max(p["t"], p.get("type_end", p["t"])) for p in g) + TAIL, total - 0.5)
        if end - start < MIN_LEN: continue
        zooms.append({"start": round(start, 2), "end": round(end, 2), "zoom": ZOOM,
                      "cx": round(float(np.mean([p["x"] for p in g]))), "cy": round(float(np.mean([p["y"] for p in g])))})
    return zooms


def motion_boxes(src: Path, W: int, H: int) -> list:
    """One entry per 0.2 s: (x0, y0, x1, y1, changed_fraction) of what changed on screen, in analysis pixels, or None."""
    SH = round(H * SW / W / 2) * 2
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-vf", f"fps={FPS},scale={SW}:{SH},format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    boxes, prev = [], None                # per sample: (x0, y0, x1, y1, changed_fraction) or None
    while (buf := proc.stdout.read(SW * SH)) and len(buf) == SW * SH:
        f = np.frombuffer(buf, np.uint8).astype(np.int16)
        if prev is not None:
            m = (np.abs(f - prev) > 24).reshape(SH, SW)
            frac = m.mean()
            if frac > 0.0004:
                ys, xs = np.nonzero(m)
                boxes.append((xs.min(), ys.min(), xs.max(), ys.max(), frac))
            else: boxes.append(None)
        else: boxes.append(None)
        prev = f
    return boxes


def motion_zooms(src: Path, script: Path, W: int, H: int) -> tuple[list[dict], int]:
    SH = round(H * SW / W / 2) * 2
    boxes = motion_boxes(src, W, H)
    lines =[float(l.split("\t")[0]) for l in script.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith(("#", "@"))]
    total = len(boxes) / FPS
    zooms, windows = [], []
    for i, a in enumerate(lines):          # long lines usually cover several actions: judge them in pieces of up to 7 s
        end = lines[i + 1] if i + 1 < len(lines) else total
        n = max(1, int(np.ceil((end - a) / 7)))
        windows += [(a + k * (end - a) / n, a + (k + 1) * (end - a) / n) for k in range(n)]
    for a, b in windows:
        win = [bx for bx in boxes[int(a * FPS):int(b * FPS)] if bx]
        small = [bx for bx in win if (bx[2] - bx[0]) * (bx[3] - bx[1]) < 0.12 * SW * SH and bx[4] < 0.05]
        if len(small) < 6 or len(small) < 0.6 * len(win): continue      # nothing focused happening
        arr = np.array([bx[:4] for bx in small], float)
        x0, y0 = np.percentile(arr[:, 0], 10), np.percentile(arr[:, 1], 10)
        x1, y1 = np.percentile(arr[:, 2], 90), np.percentile(arr[:, 3], 90)
        pad = 0.06 * SW
        bw, bh = x1 - x0 + 2 * pad, y1 - y0 + 2 * pad
        z = min(1.6, 0.95 / max(bw / SW, bh / SH))
        if z < 1.25: continue                                              # area too large to be worth it
        zooms.append({"start": round(a + 0.3, 2), "end": round(b - 0.4, 2), "zoom": round(float(z), 2),
                      "cx": round((x0 + x1) / 2 * W / SW), "cy": round((y0 + y1) / 2 * H / SH)})
    return [z for z in zooms if z["end"] - z["start"] >= 3], len(lines)


if __name__ == "__main__":
    SRC = (HERE / (sys.argv[1] if len(sys.argv) > 1 else "raw/Workflow of Follow up Visit v2.mp4")).resolve()
    DATA = HERE / "live" if (HERE / "live") in SRC.parents else HERE    # live recordings keep everything under live/
    OUT = DATA / "_build" / SRC.stem / "zooms.json"
    CLICKS = SRC.with_name(SRC.stem + ".clicks.json")
    W, H = map(int, subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(SRC)]).decode().strip().split(","))
    if CLICKS.exists():
        events = json.loads(CLICKS.read_text(encoding="utf-8"))
        total = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(SRC)]))
        zooms = zooms_from_clicks(events, W, H, total)
        print(f"{len(zooms)} zooms from {len(events)} logged clicks/typing")
    else:
        zooms, n = motion_zooms(SRC, DATA / "narration" / (SRC.stem + ".tsv"), W, H)
        print(f"{len(zooms)} zooms over {n} lines")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(zooms, indent=1))
    for z in zooms: print(z)
