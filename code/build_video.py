"""Build the standard enhanced training video from a raw screen recording.
  python code/transcribe.py  "raw/<video>.mp4"   -> _build/<video>/transcript.srt
  (write narration/<video>.tsv: @title, @chapter lines and timed narration)
  python code/build_video.py "raw/<video>.mp4"   -> edited/"<video> - enhanced vN.mp4" + .srt (next free N; raw/ never touched)
Zooms (code/zoom_plan.py) and music (code/music.py) are made automatically if missing.
"""
import asyncio, hashlib, json, re, subprocess, sys
from pathlib import Path
import edge_tts
from retime import remap, select_expr, setpts_expr, speed_map
from zoom_plan import motion_boxes
import magnify, cards
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent.parent   # project root (code/ lives one level down)
SRC = (HERE / (sys.argv[1] if len(sys.argv) > 1 else "raw/Workflow of Follow up Visit v2.mp4")).resolve()
# Recordings under live/ hold real patient data (PHI): everything they produce stays under live/ (git-ignored).
LIVE = (HERE / "live") in SRC.parents
DATA = HERE / "live" if LIVE else HERE
NARRATION = DATA / "narration" / (SRC.stem + ".tsv")
LOGO = HERE / "assets" / "Healthy Living Primary Care.png"
PUBLIC = HERE / "_build"                 # music + end card: no patient data, shared by both tracks
SHARED = DATA / "_build"                 # voice cache (spoken narration stays with its track)
B = SHARED / SRC.stem                    # this video's working files
EYEBROW = "EPICCARE TRAINING FOR CLINIC STAFF"

def read_narration():
    """@title / @chapter directives plus (start_seconds, text) narration lines."""
    title, chapters, lines, mags = SRC.stem, [], [], []
    for l in NARRATION.read_text(encoding="utf-8").splitlines():
        if not l.strip() or l.startswith("#"): continue
        f = l.split("\t")
        if f[0] == "@title": title = f[1].strip()
        elif f[0] == "@chapter": chapters.append((float(f[1]), f[2].strip()))
        elif f[0] == "@magnify": mags.append(magnify.parse(f))
        else: lines.append((float(f[0]), f[1].strip()))
    assert lines, f"no narration lines in {NARRATION}"
    chapters = sorted(chapters) or [(0.0, title)]
    assert len(chapters) <= 10, "the title slide fits at most 10 chapters"
    chapters[0] = (0.0, chapters[0][1])  # first chapter must cover the start
    return title, chapters, lines, mags

def next_out():
    """edited/<video> - enhanced vN.mp4 with the next unused N, so earlier versions are kept."""
    n = max([int(m.group(1)) for p in (DATA / "edited").glob(f"{SRC.stem} - enhanced v*.mp4")
             if (m := re.search(r" v(\d+)\.mp4$", p.name))] + [0]) + 1
    (DATA / "edited").mkdir(parents=True, exist_ok=True)
    return DATA / "edited" / f"{SRC.stem} - enhanced v{n}.mp4"
VOICE, RATE = "en-US-AvaNeural", "-6%"          # fallback only (cloud, no BAA): test videos when Kokoro can't run
KOKORO_VOICE, KOKORO_SPEED = "af_heart", 0.95    # main voice, chosen by the user 2026-12-04: runs on this PC
KOKORO_HOME = Path.home() / ".video-cleanup" / "tts"
TITLE, END, XF = 6.0, 5.0, 1.0           # title slide, end card, crossfade seconds
OFFSET = TITLE - XF                      # where the screen recording starts in the output
MAX_TEMPO = 1.2                          # most we speed up a line to fit its slot
EASE = 0.8                               # zoom in/out seconds
W, H = 1920, 1080
# screen panel: keeps the recording's shape and leaves a caption strip below it, so captions never cover the screen
_iw, _ih = map(int, subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(SRC)]).decode().strip().split(","))
PY, PH = 96, 880
PW = round(PH * _iw / _ih / 2) * 2; PX = (W - PW) // 2
BG, INK, SOFT = (250, 251, 251), (29, 75, 87), (92, 128, 137)
F = lambda name, size: ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)

def run(*a): subprocess.run(a, check=True, cwd=B)
def dur(p): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))
def ts(t): h, r = divmod(t, 3600); m, s = divmod(r, 60); return f"{int(h):02}:{int(m):02}:{s:06.3f}".replace(".", ",")

def logo_on(im, width, cx, top):
    """Paste the logo with its white background knocked out, tinted to INK."""
    l = Image.open(LOGO).convert("L"); l = l.resize((width, round(l.height * width / l.width)), Image.LANCZOS)
    alpha = l.point(lambda v: min(255, (255 - v) * 2))  # logo ink is mid-grey, so boost to solid
    im.paste(Image.new("RGB", l.size, INK), (cx - width // 2, top), alpha)
    return l.height

def stills(TITLE_TEXT, CHAPTERS):
    # title slide, like the sample: eyebrow, big title, divider, numbered chapters
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    logo_on(im, 300, W // 2, 120)
    d.text((W // 2, 330), " ".join(EYEBROW), font=F("seguisb.ttf", 26), fill=SOFT, anchor="ma")
    d.text((W // 2, 385), TITLE_TEXT, font=F("segoeuib.ttf", 92), fill=INK, anchor="ma")
    d.rounded_rectangle([W // 2 - 60, 530, W // 2 + 60, 536], 3, fill=SOFT)
    for i, (_, name) in enumerate(CHAPTERS):
        row_n = min(5, len(CHAPTERS) - i // 5 * 5)       # centre each row of up to 5
        cx, y = W // 2 + (i % 5 - (row_n - 1) / 2) * 365, 640 - (len(CHAPTERS) <= 5) * 60 + (i // 5) * 170
        d.text((cx, y), f"{i + 1:02}", font=F("segoeuib.ttf", 40), fill=SOFT, anchor="ma")
        d.text((cx, y + 62), name, font=F("segoeui.ttf", 27), fill=INK, anchor="ma")
    im.save(B / "title.png")
    # end card
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    h = logo_on(im, 900, W // 2, 300)
    d.text((W // 2, 300 + h + 70), "Folsom  ·  Fair Oaks", font=F("segoeui.ttf", 40), fill=SOFT, anchor="ma")
    im.save(B / "end.png")
    # chapter backgrounds: header + soft drop shadow under the panel
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle([PX, PY + 10, PX + PW, PY + PH + 10], 22, fill=70)
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    base = Image.composite(Image.new("RGB", (W, H), (120, 135, 140)), Image.new("RGB", (W, H), BG), shadow)
    for i, (_, name) in enumerate(CHAPTERS):
        im = base.copy(); d = ImageDraw.Draw(im)
        d.text((PX, 56), f"CHAPTER {i + 1} / {len(CHAPTERS)}", font=F("seguisb.ttf", 22), fill=SOFT, anchor="lm")
        d.text((W // 2, 56), name, font=F("segoeui.ttf", 40), fill=INK, anchor="mm")
        for k in range(len(CHAPTERS)):  # progress dashes, current one dark
            x = PX + PW - (len(CHAPTERS) - k) * 46
            d.rounded_rectangle([x, 53, x + 36, 59], 3, fill=INK if k == i else (205, 214, 216))
        im.save(B / f"ch{i:02}.png")
    # rounded-corner cover: background colour everywhere outside the rounded panel, transparent inside
    m = Image.new("L", (PW, PH), 255); ImageDraw.Draw(m).rounded_rectangle([0, 0, PW - 1, PH - 1], 22, fill=0)
    cov = base.crop((PX, PY, PX + PW, PY + PH)).convert("RGBA"); cov.putalpha(m); cov.save(B / "corners.png")

def chunks(text, limit=72):   # 72 chars fits one line in the caption strip
    """Split a line into caption-sized pieces at sentence/clause breaks."""
    out, cur = [], ""
    for w in re.split(r"(?<=[.,:;?!—])\s+", text):
        if cur and len(cur) + len(w) + 1 > limit: out.append(cur); cur = w
        else: cur = f"{cur} {w}".strip()
    out.append(cur)
    res = []
    for c in out:  # a single clause can still be too long: hard-wrap at words
        while len(c) > limit:
            cut = c.rfind(" ", 0, limit); res.append(c[:cut]); c = c[cut + 1:]
        res.append(c)
    return res

def zoom_exprs(zooms, iw, ih):
    """zoompan z/x/y expressions: smoothstep ease into each zoom; back-to-back zooms glide target to target."""
    zs = sorted(zooms, key=lambda z: z["start"])
    for a, b in zip(zs, zs[1:]):
        if b["start"] - a["end"] < 3.0:          # too short a gap to zoom out and back in: glide instead (calmer)
            mid = (a["end"] + b["start"]) / 2; a["end"], b["start"] = mid + EASE / 2, mid - EASE / 2
    S = lambda u: f"(({u})*({u})*(3-2*({u})))"
    env = [f"{S(f'clip((it-{z['start']})/{EASE},0,1)')}*{S(f'clip(({z['end']}-it)/{EASE},0,1)')}" for z in zs]
    zexp = "1" + "".join(f"+{z['zoom'] - 1:.3f}*{e}" for z, e in zip(zs, env))
    cx = f"{iw / 2}" + "".join(f"+({z['cx'] - iw / 2:.1f})*{e}" for z, e in zip(zs, env))
    cy = f"{ih / 2}" + "".join(f"+({z['cy'] - ih / 2:.1f})*{e}" for z, e in zip(zs, env))
    return zexp, f"clip({cx}-iw/zoom/2,0,iw-iw/zoom)", f"clip({cy}-ih/zoom/2,0,ih-ih/zoom)"

def kokoro(lines):
    """Voice every line locally with Kokoro (one process for all missing lines). Returns the clip paths."""
    tag = f"kokoro:{KOKORO_VOICE}:{KOKORO_SPEED}:"
    clips = [SHARED / f"tts_{hashlib.md5((tag + text).encode()).hexdigest()[:12]}.wav" for _, text in lines]
    todo = [{"text": t, "out": str(c)} for (_, t), c in zip(lines, clips) if not c.exists()]
    if todo:
        job = B / "kokoro_jobs.json"
        job.write_text(json.dumps({"model_dir": str(KOKORO_HOME / "kokoro"), "voice": KOKORO_VOICE,
                                   "speed": KOKORO_SPEED, "lines": todo}), encoding="utf-8")
        subprocess.run([str(KOKORO_HOME / "kokoro-venv" / "Scripts" / "python.exe"), "-I",
                        str(HERE / "code" / "kokoro_tts.py"), str(job)], check=True)
    return clips

async def tts(lines):
    try:
        for c in kokoro(lines): yield c
        return
    except Exception as e:
        if LIVE: raise SystemExit(f"Kokoro voice failed ({e}). Live recordings never use a cloud voice: fix Kokoro and rebuild.")
        print(f"  note: local Kokoro voice failed ({e}); falling back to the Ava cloud voice (test videos only)")
    for _, text in lines:
        p = SHARED / f"tts_{hashlib.md5((VOICE + RATE + text).encode()).hexdigest()[:12]}.mp3"
        if not p.exists(): await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(p))
        yield p

def retime_video(lines, clips, total):
    """Let the voice set the pace (see retime.py): returns the retimed recording and the speed map."""
    active = [b is not None for b in motion_boxes(SRC, _iw, _ih)]
    clicks = SRC.with_name(SRC.stem + ".clicks.json")
    if clicks.exists():                       # a click or typing counts as activity even if the screen barely changed
        for e in json.loads(clicks.read_text(encoding="utf-8")):
            for t in {e["t"], e.get("type_end", e["t"])}:
                for i in range(max(0, int((t - 0.4) / 0.2)), min(len(active), int((t + 0.4) / 0.2) + 1)): active[i] = True
    m = speed_map([(s, dur(c)) for (s, _), c in zip(lines, clips)], active, total)
    out, key = B / "retimed.mp4", hashlib.md5((json.dumps(m) + str(SRC.stat().st_mtime)).encode()).hexdigest()
    if not (out.exists() and (B / "retimed.key").exists() and (B / "retimed.key").read_text() == key):
        vf = ["fps=25"] + ([f"select='{s}'"] if (s := select_expr(m)) else []) + [f"setpts='{setpts_expr(m)}'", "fps=25"]
        (B / "retime.txt").write_text(",".join(vf))
        run("ffmpeg", "-v", "error", "-y", "-i", str(SRC), "-an", "-/vf", "retime.txt",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(out))
        (B / "retimed.key").write_text(key)
    took = lambda f: sum(b - a for a, b, s in m if f(s))
    print(f"  retimed {total:.0f}s -> {remap(m, total):.0f}s: slowed {took(lambda s: 0 < s < 1):.0f}s, "
          f"sped up {took(lambda s: s > 1):.0f}s, cut {took(lambda s: s == 0):.0f}s")
    return out, m

async def main():
    B.mkdir(parents=True, exist_ok=True)
    TITLE_TEXT, CHAPTERS, lines, mags = read_narration(); OUT = next_out()
    if not (PUBLIC / "music.wav").exists(): subprocess.run([sys.executable, str(HERE / "code" / "music.py")], check=True)
    if not (B / "zooms.json").exists(): subprocess.run([sys.executable, str(HERE / "code" / "zoom_plan.py"), str(SRC)], check=True)
    stills(TITLE_TEXT, CHAPTERS)
    # animated intro/outro made with HyperFrames; the still cards above are the fallback if it can't run
    try:
        intro = ["-i", str(cards.title_card(B, TITLE_TEXT, EYEBROW, [n for _, n in CHAPTERS]))]
        outro = ["-i", str(cards.end_card(PUBLIC))]
    except Exception as e:
        print(f"  note: HyperFrames cards failed ({e}); using the still title and end cards")
        intro, outro = ["-loop", "1", "-t", str(TITLE), "-i", "title.png"], ["-loop", "1", "-t", str(END), "-i", "end.png"]
    clips = [p async for p in tts(lines)]
    zooms = json.loads((B / "zooms.json").read_text())
    VIDEO, m = retime_video(lines, clips, dur(SRC))
    # everything planned on the recording's own clock moves to the retimed clock
    lines = [(remap(m, s), t) for s, t in lines]
    CHAPTERS = [(remap(m, s), n) for s, n in CHAPTERS]
    zooms = [z for z in (dict(z, start=remap(m, z["start"]), end=remap(m, z["end"])) for z in zooms) if z["end"] - z["start"] >= 1.5]
    mags = [(remap(m, a), remap(m, b), r, k) for a, b, r, k in mags]
    zooms = magnify.drop_zooms_during(zooms, mags)
    total = dur(VIDEO)
    length = OFFSET + total - XF + END                                       # final video length

    placed, srt, cursor = [], [], 0.0
    for i, ((start, text), clip) in enumerate(zip(lines, clips)):
        start = max(start, cursor)
        nxt = lines[i + 1][0] if i + 1 < len(lines) else total
        slot = nxt - start - 0.2
        d = dur(clip); tempo = min(MAX_TEMPO, max(1.0, d / slot)) if slot > 0 else MAX_TEMPO
        d /= tempo; placed.append((clip, start, tempo)); cursor = start + d + 0.25
        if start + d > nxt + 0.05: print(f"  note: line at {lines[i][0]:.1f}s runs {start + d - nxt:.1f}s past its slot; next line is pushed later")
        parts = chunks(text); n = sum(map(len, parts)); t = start
        for c in parts:
            e = t + d * len(c) / n; srt.append((t, e, c)); t = e
    for path, shift in ((B / "captions.srt", 0.0), (OUT.with_suffix(".srt"), OFFSET)):
        path.write_text("\n".join(f"{k}\n{ts(a + shift)} --> {ts(b + shift)}\n{c}\n" for k, (a, b, c) in enumerate(srt, 1)), encoding="utf-8")

    # narration on the original timeline
    ins, fl = [], []
    for k, (clip, start, tempo) in enumerate(placed):
        ins += ["-i", str(clip)]; ms = int(start * 1000)
        fl.append(f"[{k}:a]aresample=48000,atempo={tempo:.3f},adelay={ms}|{ms}[a{k}]")
    fl.append("".join(f"[a{k}]" for k in range(len(placed))) + f"amix=inputs={len(placed)}:normalize=0,apad,atrim=0:{total:.3f},loudnorm=I=-16:TP=-1.5:LRA=11[out]")
    (B / "mix.txt").write_text(";\n".join(fl))
    run("ffmpeg", "-v", "error", "-y", *ins, "-/filter_complex", "mix.txt", "-map", "[out]", "-ac", "1", "-ar", "48000", "narration.wav")

    # chapter backgrounds as one stream on the original timeline
    bounds = [c[0] for c in CHAPTERS] + [total]
    (B / "chapters.txt").write_text("".join(f"file 'ch{i:02}.png'\nduration {bounds[i + 1] - bounds[i]:.3f}\n" for i in range(len(CHAPTERS))) + f"file 'ch{len(CHAPTERS) - 1:02}.png'\n")

    z, x, y = zoom_exprs(zooms, _iw, _ih)
    # magnifier cards: crop the field from the (unzoomed) recording, enlarge, round, fade in/out over a shadow + border plate
    mag_graph, mag_inputs = "", []
    for j, (t0, t1, rect, k) in enumerate(mags):
        L = magnify.layout(rect, k, _iw, _ih, (PX, PY, PW, PH))
        S = magnify.images(L["W"], L["H"], B / f"mag{j}_under.png", B / f"mag{j}_mask.png")
        u, mk = 7 + 2 * j, 8 + 2 * j
        mag_inputs += ["-loop", "1", "-t", f"{total:.3f}", "-i", f"mag{j}_under.png", "-loop", "1", "-t", f"{total:.3f}", "-i", f"mag{j}_mask.png"]
        fade = f"fade=t=in:st={t0:.2f}:d={magnify.FADE}:alpha=1,fade=t=out:st={t1 - magnify.FADE:.2f}:d={magnify.FADE}:alpha=1"
        x, y, w, h = rect
        mag_graph += (f"[ms{j}]crop={w}:{h}:{x}:{y},scale={L['cw']}:{L['ch']}:flags=lanczos,pad={L['W']}:{L['H']}:{magnify.PAD}:{magnify.PAD}:white,format=rgba[mc{j}];"
                      f"[{mk}:v]format=gray,fps=25[mm{j}];[mc{j}][mm{j}]alphamerge,{fade}[card{j}];"
                      f"[{u}:v]format=rgba,fps=25,{fade}[pl{j}];"
                      f"[c{j + 2}][pl{j}]overlay={L['X'] - S}:{L['Y'] - S}:enable='between(t,{t0:.2f},{t1:.2f})'[cu{j}];"
                      f"[cu{j}][card{j}]overlay={L['X']}:{L['Y']}:enable='between(t,{t0:.2f},{t1:.2f})'[c{j + 3}];")
    # dark teal text on the page background, in the strip under the panel (ASS units: 1 = 3.75 px at 1080p)
    style = "FontName=Segoe UI Semibold,FontSize=11,PrimaryColour=&H00574B1D,BorderStyle=1,Outline=0,Shadow=0,MarginV=9"
    end_at = OFFSET + total - XF
    vf = (f"[0:v]format=yuv420p,fps=25,settb=1/25[t];[2:v]format=yuv420p,fps=25,settb=1/25[e];"
          f"[4:v]fps=25,format=yuv420p,trim=0:{total:.3f},setpts=PTS-STARTPTS[bg];"
          f"[1:v]fps=25,setpts=PTS-STARTPTS,split={len(mags) + 1}[zsrc]{''.join(f'[ms{j}]' for j in range(len(mags)))};"
          f"[zsrc]zoompan=z='{z}':x='{x}':y='{y}':d=1:s={PW}x{PH}:fps=25,setpts=PTS-STARTPTS[p];"
          f"[bg][p]overlay={PX}:{PY}:shortest=1[c1];[c1][5:v]overlay={PX}:{PY}:shortest=1[c2];"
          + mag_graph + f"[c{len(mags) + 2}]"
          f"subtitles=captions.srt:force_style='{style}',format=yuv420p,fps=25,settb=1/25[m];"
          f"[t][m]xfade=transition=fade:duration={XF}:offset={OFFSET}[tm];"
          f"[tm][e]xfade=transition=fade:duration={XF}:offset={end_at:.3f}[v];"
          # music: louder on the title/end cards, ducked under the voice, faded at both ends
          f"[3:a]adelay={int(OFFSET * 1000)},apad,atrim=0:{length:.3f},asplit[n1][n2];"
          f"[6:a]atrim=0:{length:.3f},loudnorm=I=-30:TP=-8,aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=2,afade=t=out:st={length - 3:.3f}:d=3[mu];"
          f"[n1]aformat=channel_layouts=stereo[key];"
          f"[mu][key]sidechaincompress=threshold=0.015:ratio=8:attack=150:release=900:makeup=1[duck];"
          f"[n2]aformat=channel_layouts=stereo[vo];[vo][duck]amix=inputs=2:normalize=0,alimiter=limit=0.89[a]")
    (B / "video.txt").write_text(vf)
    run("ffmpeg", "-v", "error", "-stats", "-y", *intro, "-i", str(VIDEO),
        *outro, "-i", "narration.wav",
        "-f", "concat", "-i", "chapters.txt", "-loop", "1", "-t", f"{total:.3f}", "-i", "corners.png",
        "-stream_loop", "-1", "-i", str(PUBLIC / "music.wav"), *mag_inputs,
        "-/filter_complex", "video.txt", "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(OUT))
    print("done:", OUT.name, "+", OUT.with_suffix(".srt").name)

asyncio.run(main())
