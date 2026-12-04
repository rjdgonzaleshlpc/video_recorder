"""ffmpeg commands for the recorder: screen + mic to a crash-safe MKV, then a lossless remux to MP4.

Time origin: gdigrab stamps frames with wall-clock time, and ffmpeg's input log prints it
("Input #0, gdigrab ... start: <epoch seconds>"). Video t=0 is that first frame, so click time
= time.time() at the click - that start. Checked 2026-12-04: start was 0.08 s after launch.
"""
import re
from pathlib import Path

FPS = 25


def list_mics(ffmpeg_output: str) -> list[str]:
    """Audio device names from `ffmpeg -list_devices true -f dshow -i dummy` stderr."""
    return re.findall(r'"([^"]+)" \(audio\)', ffmpeg_output)


def list_mics_cmd() -> list[str]:
    return ["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"]


def record_cmd(mic: str, tmp_mkv: Path, screen: tuple[int, int] = (1920, 1080)) -> list[str]:
    """Records only the primary screen (it always starts at 0,0), so a second monitor stays private.
    Run with stdin=PIPE and stop by writing 'q', so the file is closed cleanly."""
    return ["ffmpeg", "-hide_banner", "-n",       # -n: never overwrite (names are made unique by safe_name)
            "-f", "gdigrab", "-framerate", str(FPS), "-draw_mouse", "1",
            "-offset_x", "0", "-offset_y", "0", "-video_size", f"{screen[0]}x{screen[1]}", "-i", "desktop",
            "-f", "dshow", "-i", f"audio={mic}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ac", "1", str(tmp_mkv)]


def parse_video_start(log: str):
    """Wall-clock time of the first screen frame, or None until ffmpeg has printed it."""
    m = re.search(r"Input #\d+, gdigrab.*?\n\s*Duration:.*?start: ([\d.]+)", log)
    return float(m.group(1)) if m else None


def finalize_cmd(tmp_mkv: Path, out_mp4: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-n", "-i", str(tmp_mkv), "-c", "copy", "-movflags", "+faststart", str(out_mp4)]


def level_cmd(mic: str) -> list[str]:
    """Mic preview: prints the RMS level (dB) about 10 times a second on stdout."""
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "dshow", "-audio_buffer_size", "50", "-i", f"audio={mic}",
            "-af", "asetnsamples=4800,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-",
            "-f", "null", "-"]


def silence_cmd(video: Path) -> list[str]:
    """Finds stretches of 60 s or more with no voice (muted or unplugged mic)."""
    return ["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn", "-af", "silencedetect=noise=-50dB:d=60", "-f", "null", "-"]


def long_silences(log: str, total: float) -> list[tuple[float, float]]:
    starts = [float(v) for v in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(v) for v in re.findall(r"silence_end: ([\d.]+)", log)]
    return [(s, ends[i] if i < len(ends) else total) for i, s in enumerate(starts)]
