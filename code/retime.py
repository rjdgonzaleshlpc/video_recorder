"""Let the voice set the pace: slow the screen recording where the narration needs more time,
speed it up where nothing is said. A speed map is a list of (src_start, src_end, speed); speed 0 = cut.
"""
SAMPLE = 0.2          # seconds per activity sample
GAP = 0.25            # breath after each narration line
PAUSE = 0.6           # quiet time kept at normal speed before speeding up
SLOWEST = 0.6         # slower than this looks like slow motion
MOVING, STILL = 2.0, 4.0
MAX_STILL_SHOWN = 3.0 # a still screen longer than this even at 4x gets its middle cut
KEEP_EACH_SIDE = 6.0  # seconds of the still screen kept at each end of a cut (1.5 s shown each at 4x)


def _tail(a, b, active):
    """Quiet part of a slot: moving screen at 2x, still screen at 4x, very long still screens cut."""
    out, t = [], a
    while t < b - 1e-6:
        i = int(t / SAMPLE + 1e-6)          # + epsilon: 0.6 / 0.2 can come out as 2.9999
        act = active[i] if i < len(active) else True
        e = t
        while e < b - 1e-6:
            j = int(e / SAMPLE + 1e-6)
            if (active[j] if j < len(active) else True) != act: break
            e = min(b, (j + 1) * SAMPLE)
        if act: out.append((t, e, MOVING))
        elif (e - t) / STILL > MAX_STILL_SHOWN:
            out += [(t, t + KEEP_EACH_SIDE, STILL), (t + KEEP_EACH_SIDE, e - KEEP_EACH_SIDE, 0), (e - KEEP_EACH_SIDE, e, STILL)]
        else: out.append((t, e, STILL))
        t = e
    return out


def speed_map(lines: list[tuple[float, float]], active: list[bool], total: float) -> list[tuple[float, float, float]]:
    """lines: (start in the recording, voice length). active: one flag per 0.2 s (screen changing or clicks)."""
    starts = [s for s, _ in lines]
    segs = []
    if starts and starts[0] > 0: segs += _tail(0.0, starts[0], active)
    for k, (a, voice) in enumerate(lines):
        b = starts[k + 1] if k + 1 < len(lines) else total
        need = voice + GAP
        if need >= b - a:
            segs.append((a, b, max(SLOWEST, round((b - a) / need, 2))))
        else:
            calm = min(b, a + need + PAUSE)
            segs.append((a, calm, 1.0))
            segs += _tail(calm, b, active)
    merged = []
    for a, b, s in segs:
        a, b = round(a, 2), round(b, 2)
        if b <= a: continue
        if merged and merged[-1][2] == s and merged[-1][1] == a: merged[-1] = (merged[-1][0], b, s)
        else: merged.append((a, b, s))
    return merged


def remap(m, t: float) -> float:
    """Where a moment of the recording lands in the retimed video (inside a cut: at the cut)."""
    return round(sum((min(t, b) - a) / s for a, b, s in m if s and t > a), 3)


def setpts_expr(m) -> str:
    """Flat sum (no nesting, so it stays fast for long videos); frames inside cuts are dropped by select_expr."""
    return "(" + "+".join(f"clip(T-{a},0,{round(b - a, 3)})/{s}" for a, b, s in m if s) + ")/TB"


def select_expr(m) -> str | None:
    cuts = [f"between(t,{a},{b})" for a, b, s in m if not s]
    return f"not({'+'.join(cuts)})" if cuts else None
