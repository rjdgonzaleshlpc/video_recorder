"""Synthesise a soft, seamless 96-second background loop -> _build/music.wav (no samples, no licensing)."""
import wave
from pathlib import Path
import numpy as np

SR, CH, BAR = 44100, 6.0, 4                         # sample rate, seconds per chord, chords per loop
CHORDS = [[48, 55, 59, 62, 64], [45, 52, 55, 59, 60], [41, 48, 52, 55, 57], [43, 50, 55, 57, 59]]  # Cmaj9 Am9 Fmaj9 G6/9
hz = lambda n: 440 * 2 ** ((n - 69) / 12)
LOOP = CH * len(CHORDS) * BAR                       # 96 s
N = int(SR * LOOP * 3)                              # render 3 loops; keep the middle one so tails wrap seamlessly
out = np.zeros((N, 2), np.float32)
rng = np.random.default_rng(7)

def add(start, sig, pan=0.5):
    i = int(start * SR); j = min(N, i + len(sig))
    if i < N: out[i:j, 0] += sig[:j - i] * (1 - pan); out[i:j, 1] += sig[:j - i] * pan

for k in range(int(3 * LOOP / CH)):
    chord, t0 = CHORDS[k % len(CHORDS)], k * CH
    n = int(SR * (CH + 3)); t = np.arange(n) / SR
    env = np.minimum(1, t / 2.0) * np.clip((CH + 3 - t) / 3, 0, 1)            # slow swell, long release
    for note in chord[1:]:                                                      # warm pad: detuned pair + soft octave
        f = hz(note)
        s = sum(np.sin(2 * np.pi * (f + d) * t + rng.random() * 6) for d in (-0.4, 0.4)) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
        add(t0, (0.035 * env * s).astype(np.float32), 0.35 + 0.3 * rng.random())
    tb = t[:int(SR * (CH + 1))]                                                 # bass root
    add(t0, (0.06 * np.minimum(1, tb / 0.3) * np.exp(-tb / 4) * np.sin(2 * np.pi * hz(chord[0] - 12) * tb)).astype(np.float32))
    arp = [chord[i] + 12 for i in (1, 2, 3, 4, 3, 2, 3, 4)]                     # gentle piano-like arpeggio
    for m, note in enumerate(arp):
        tp = np.arange(int(SR * 2.5)) / SR; f = hz(note)
        s = np.exp(-tp * 2.2) * (np.sin(2 * np.pi * f * tp) + 0.3 * np.sin(2 * np.pi * 2 * f * tp) * np.exp(-tp * 3))
        add(t0 + m * CH / len(arp), (0.05 * np.minimum(1, tp / 0.005) * s).astype(np.float32), 0.25 + 0.5 * (m % 2))

seg = out[int(SR * LOOP):int(SR * 2 * LOOP)]
for c in range(2):                                                             # one-pole low-pass for a softer tone
    y, a = np.empty_like(seg[:, c]), 0.25
    acc = 0.0
    for i, v in enumerate(seg[:, c]): acc += a * (v - acc); y[i] = acc
    seg[:, c] = y
seg /= np.abs(seg).max() / 0.8
(Path(__file__).resolve().parent.parent / "_build").mkdir(exist_ok=True)
with wave.open(str((Path(__file__).resolve().parent.parent / "_build") / "music.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((seg * 32767).astype("<i2").tobytes())
print("music.wav", LOOP, "s")
