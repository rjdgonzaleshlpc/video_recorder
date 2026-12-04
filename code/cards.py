"""Animated title and end cards, rendered with HyperFrames (HTML + GSAP -> MP4, in local Chrome).
Templates live in code/hyperframes/title (per video: title + chapters) and code/hyperframes/end (same for all).
Renders are cached: the title is re-rendered only when its text changes; the end card once for all videos.
"""
import hashlib, html, os, shutil, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / "hyperframes"
PLUGIN = Path.home() / ".claude" / "plugins" / "cache" / "hyperframes" / "hyperframes"


def cli() -> Path:
    found = sorted(PLUGIN.glob("*/skills/hyperframes/scripts/plugin-cli.mjs"))
    if not found: raise FileNotFoundError("HyperFrames plugin not installed (claude plugin install hyperframes@hyperframes)")
    return found[-1]                    # newest installed version


FONTS = ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf", "segoeuil.ttf")


def ensure_fonts():
    """Segoe UI is Microsoft's and isn't kept in git: copy it from this PC's Windows fonts when missing."""
    for card in ("title", "end"):
        d = TEMPLATES / card / "assets" / "fonts"; d.mkdir(parents=True, exist_ok=True)
        for f in FONTS:
            if not (d / f).exists(): shutil.copy(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / f, d / f)


def render(project: Path, out: Path, seconds: float):
    # telemetry off: nothing about these videos needs to leave this computer
    env = dict(os.environ, HYPERFRAMES_TELEMETRY="0", DO_NOT_TRACK="1")
    chrome = Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe"
    if chrome.exists(): env["HYPERFRAMES_BROWSER_PATH"] = str(chrome)     # use the installed Chrome, no download
    project, out = project.resolve(), out.resolve()
    tmp = out.with_suffix(".rendering.mp4")
    subprocess.run(["node", str(cli()), "render", str(project), "-o", str(tmp), "--fps", "25", "--quality", "delivery", "--quiet"],
                   check=True, cwd=project, env=env)
    os.replace(tmp, out)


def title_card(work: Path, title: str, eyebrow: str, chapters: list[str]) -> Path:
    """work: the video's _build folder. Returns the rendered 6 s title MP4."""
    ensure_fonts()
    items = "".join(f'<div class="ch"><b>{i + 1:02}</b><span>{html.escape(n)}</span></div>' for i, n in enumerate(chapters))
    page = (TEMPLATES / "title" / "template.html").read_text(encoding="utf-8")
    page = page.replace("{{TITLE}}", html.escape(title)).replace("{{EYEBROW}}", html.escape(eyebrow)).replace("{{CHAPTERS}}", items)
    out = work / "title.mp4"
    key = hashlib.md5(page.encode()).hexdigest()
    if out.exists() and (work / "title.key").exists() and (work / "title.key").read_text() == key: return out
    proj = work / "hf_title"
    shutil.rmtree(proj, ignore_errors=True)
    shutil.copytree(TEMPLATES / "title" / "assets", proj / "assets")
    (proj / "index.html").write_text(page, encoding="utf-8")
    render(proj, out, 6)
    (work / "title.key").write_text(key)
    return out


def end_card(shared: Path) -> Path:
    ensure_fonts()
    src = TEMPLATES / "end" / "index.html"
    out = shared / "end.mp4"
    key = hashlib.md5(src.read_bytes()).hexdigest()
    if out.exists() and (shared / "end.key").exists() and (shared / "end.key").read_text() == key: return out
    render(TEMPLATES / "end", out, 5)
    (shared / "end.key").write_text(key)
    return out
