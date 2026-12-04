"""给看板做循环预览：每个风格一段 6 秒无声小片（480 宽）+ 一张封面帧。
用法：python -I -X utf8 tools/make_previews.py [opuscar|mg|huashu|launches|all] [--redo]
- opuscar：从 lemo-opuscar-films（CC BY 4.0）下载 720p 演示片到 sources/_films/（不进仓库），从代表帧前 2 秒剪起。
- mg：mg-styles-15 自带 videos/*.mp4（MIT）。
- huashu：花叔仓库里的展示 gif / 总览图。
- launches：hyperframes-launches 仓库里现成的成片或快照。
输出 site/media/<风格id>.mp4 / .jpg。
"""
import json, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
OUT = ROOT / "site" / "media"
FILMS = SRC / "_films"
OUT.mkdir(parents=True, exist_ok=True)
FILMS.mkdir(parents=True, exist_ok=True)
REDO = "--redo" in sys.argv


def ff(*a):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)


def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def loop(src, sid, start, length=6.0, width=480):
    mp4, jpg = OUT / f"{sid}.mp4", OUT / f"{sid}.jpg"
    if mp4.exists() and jpg.exists() and not REDO:
        return
    d = dur(src)
    start = max(0.0, min(start, d - length - 0.1)) if d > length else 0.0
    vf = f"scale={width}:-2,fps=24"
    ff("-ss", f"{start:.2f}", "-t", f"{length}", "-i", str(src), "-an", "-vf", vf, "-c:v", "libx264",
       "-crf", "31", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4))
    ff("-ss", f"{start + length / 2:.2f}", "-i", str(src), "-frames:v", "1", "-vf", f"scale={width}:-2",
       "-q:v", "4", str(jpg))


def still(src, sid, width=480):
    jpg = OUT / f"{sid}.jpg"
    if jpg.exists() and not REDO:
        return
    ff("-i", str(src), "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "4", str(jpg))


def gif_loop(src, sid, width=480):
    mp4 = OUT / f"{sid}.mp4"
    if not (mp4.exists() and not REDO):
        ff("-i", str(src), "-t", "6", "-an", "-vf", f"scale={width}:-2:flags=lanczos,fps=24,format=yuv420p",
           "-c:v", "libx264", "-crf", "31", "-movflags", "+faststart", str(mp4))
    still(src, sid, width)


def opuscar():
    base = json.loads((SRC / "lemo-opuscar/styleboard/films_repo.json").read_text(encoding="utf-8"))["base"]
    for sj in sorted((SRC / "lemo-opuscar/styles").glob("*/style.json")):
        st = json.loads(sj.read_text(encoding="utf-8"))
        slug, sid = st["slug"], "opuscar-" + st["slug"]
        if (OUT / f"{sid}.mp4").exists() and not REDO:
            continue
        film = FILMS / f"{slug}.mp4"
        if not film.exists():
            try:
                req = urllib.request.Request(base + slug + ".mp4", headers={"User-Agent": "video-style-atlas/1.0"})
                with urllib.request.urlopen(req, timeout=120) as r, open(film, "wb") as f:
                    f.write(r.read())
            except Exception as e:  # 没有演示片就用 poster
                print("没下到", slug, e)
                poster = sj.parent / "poster.jpg"
                if poster.exists():
                    still(poster, sid)
                continue
        loop(film, sid, float(st.get("frame_sec", 3)) - 2)
        print("ok", sid, flush=True)


def mg():
    for v in sorted((SRC / "mg-styles-15/videos").glob("*.mp4")):
        sid = "mg-" + v.stem
        loop(v, sid, dur(v) * 0.3)
        print("ok", sid, flush=True)


def huashu():
    show = SRC / "huashu-art-motion/assets/showcase"
    for g in sorted(show.glob("*.gif")):
        gif_loop(g, "huashu-show-" + g.stem)
        print("ok huashu", g.stem, flush=True)
    over = SRC / "huashu-art-motion/assets/全风格总览.jpg"
    if over.exists():
        still(over, "huashu-overview", width=1200)


def launches():
    cfg = json.loads((ROOT / "tools/launch_previews.json").read_text(encoding="utf-8"))
    for sid, spec in cfg.items():
        p = SRC / "hyperframes-launches" / spec["file"]
        if not p.exists():
            print("缺", p)
            continue
        if p.suffix.lower() in (".mp4", ".mov", ".webm", ".gif"):
            loop(p, sid, spec.get("start", 0))
        else:
            still(p, sid)
        print("ok", sid, flush=True)


if __name__ == "__main__":
    which = (sys.argv[1:] or ["all"])[0]
    for name, fn in [("opuscar", opuscar), ("mg", mg), ("huashu", huashu), ("launches", launches)]:
        if which in (name, "all"):
            fn()
