"""给没有可用预览的卡渲染我们自己做的示意动画（网页代码逐帧截图，不花钱）。
用法：python -I -X utf8 tools/render_own_previews.py [--force]
- 脚本结构卡（launchtpl-*）：tools/own_previews/structure.html，注入 sources/launchtpl/script_templates.json 里那一型的结构。
- 「界面放大」运镜卡（adcam-screen-zoom）：tools/own_previews/screen_zoom.html，虚构界面。
页面里只有一个 render(t) 函数，按 24 帧/秒逐帧调用再截图，压成 6 秒 480 宽的预览。
"""
import json, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "site" / "media"
OWN = ROOT / "tools" / "own_previews"
FPS, CLIP = 24, 6.0


def jobs():
    tpl = json.loads((ROOT / "sources" / "launchtpl" / "script_templates.json").read_text(encoding="utf-8"))
    for t in tpl["templates"]:
        yield f"launchtpl-{t['id'].replace('_', '-')}", OWN / "structure.html", t
    yield "adcam-screen-zoom", OWN / "screen_zoom.html", None


def main():
    force = "--force" in sys.argv
    todo = [j for j in jobs() if force or not (MEDIA / f"{j[0]}.mp4").exists()]
    if not todo:
        print("都有预览了（要重做加 --force）")
        return
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", args=["--mute-audio"])
        page = browser.new_page(viewport={"width": 960, "height": 540})
        for sid, html, data in todo:
            page.goto(html.as_uri())
            if data is not None:
                page.evaluate("d => { window.TPL = d; }", data)
            frames = Path(td) / sid
            frames.mkdir()
            for i in range(int(CLIP * FPS)):
                page.evaluate(f"render({i / FPS})")
                page.screenshot(path=str(frames / f"{i:04d}.jpg"), type="jpeg", quality=88)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", str(frames / "%04d.jpg"),
                            "-vf", "scale=480:-2:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-crf", "28",
                            "-preset", "slow", "-movflags", "+faststart", str(MEDIA / f"{sid}.mp4")], check=True)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(frames / f"{int(FPS * 3.2):04d}.jpg"),
                            "-vf", "scale=480:-2", "-q:v", "4", str(MEDIA / f"{sid}.jpg")], check=True)
            print("做好", sid)
        browser.close()


if __name__ == "__main__":
    main()
