"""把上游的 HTML 视频工程（HyperFrames / html-video 模板）逐帧渲染成看板预览，不花钱、不用视频模型。
用法：python -I -X utf8 tools/render_html_previews.py [卡号 ...] [--force]
不给卡号 = 渲染所有「做法是代码渲染、doc 指向 index.html、还没有预览视频」的卡。
做法：本机 Chrome（Playwright）打开工程，把 data-composition-src 子画面内联进来，
按时间逐帧 seek 所有 GSAP 时间线和 CSS 动画再截图；先按 1 帧/秒扫一遍，挑画面变化最多的 6 秒做预览。
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
MEDIA = ROOT / "site" / "media"
FPS, CLIP = 24, 6.0

PLAYER = r"""
<script>
(function () {
  function reexec(root) {
    root.querySelectorAll('script').forEach(function (old) {
      if (old.src) {  // 外部脚本（gsap 等）主文件已加载，重复的去掉；没加载过的照样加
        if (/gsap/i.test(old.src) && window.gsap) { old.remove(); return; }
        var e = document.createElement('script'); e.src = old.src; e.async = false;
        old.parentNode.replaceChild(e, old); return;
      }
      var s = document.createElement('script');
      s.textContent = '{\n' + old.textContent + '\n}';
      old.parentNode.replaceChild(s, old);
    });
  }
  function mount(host) {
    var text = (window.__COMPOSITIONS__ || {})[host.getAttribute('data-composition-src')];
    if (!text) return;
    var holder = document.createElement('div'); holder.innerHTML = text;
    var tpl = holder.querySelector('template');
    host.appendChild(tpl ? tpl.content.cloneNode(true) : holder);
    reexec(host);
    host.querySelectorAll('[data-composition-src]').forEach(mount);
  }
  function absStart(el) {
    var t = 0;
    for (var e = el; e && e.getAttribute; e = e.parentElement) {
      if (e.hasAttribute('data-start')) t += parseFloat(e.getAttribute('data-start')) || 0;
    }
    return t;
  }
  window.__duration = function () {
    var r = document.querySelector('[data-composition-id][data-duration]');
    if (r) return parseFloat(r.getAttribute('data-duration')) || 10;
    // 单文件模板没写总长：取有限 CSS 动画和 GSAP 动画的最长结束时间，返回负数表示「从头截」
    var m = 0;
    document.getAnimations().forEach(function (an) {
      var tm = an.effect && an.effect.getComputedTiming ? an.effect.getComputedTiming() : null;
      if (tm && isFinite(tm.endTime)) m = Math.max(m, tm.endTime / 1000);
    });
    var tls = window.__timelines || {};
    Object.keys(tls).forEach(function (k) { var d = tls[k] && tls[k].duration && tls[k].duration(); if (isFinite(d)) m = Math.max(m, d); });
    return -Math.max(m, 3);
  };
  window.__seek = function (t) {
    document.querySelectorAll('[data-start][data-duration]').forEach(function (el) {
      if (el.tagName === 'AUDIO') return;
      var a = absStart(el), d = parseFloat(el.getAttribute('data-duration')) || 0;
      var on = t >= a && t < a + d;
      if (el.dataset.hfVis === undefined) el.dataset.hfVis = el.style.visibility || '';
      el.style.visibility = on ? el.dataset.hfVis : 'hidden';
      if (el.tagName === 'VIDEO') {
        try { el.pause(); el.currentTime = Math.max(0, t - a + (parseFloat(el.getAttribute('data-media-start')) || 0)); } catch (e) {}
      }
    });
    var tls = window.__timelines || {};
    Object.keys(tls).forEach(function (k) {
      var tl = tls[k]; if (!tl || typeof tl.seek !== 'function') return;
      var host = document.querySelector('[data-composition-id="' + k + '"][data-start]') ||
                 document.getElementById(k) || document.querySelector('[data-composition-id="' + k + '"]');
      var a = host ? absStart(host) : 0;
      tl.pause(); tl.seek(Math.max(0, t - a), false);
    });
    document.getAnimations().forEach(function (an) { try { an.pause(); an.currentTime = t * 1000; } catch (e) {} });
  };
  function boot() {
    document.querySelectorAll('[data-composition-src]').forEach(mount);
    // HyperFrames 运行时会按 data-width/height 给每个画面定尺寸；这里补上，不然子画面高度为 0、内容跑到画外
    document.querySelectorAll('[data-composition-id][data-width][data-height]').forEach(function (el) {
      var cs = getComputedStyle(el);
      if (!el.style.width && parseFloat(cs.width) < 2) el.style.width = el.getAttribute('data-width') + 'px';
      if (!el.style.height && parseFloat(cs.height) < 2) el.style.height = el.getAttribute('data-height') + 'px';
      if (cs.position === 'static') el.style.position = 'relative';
    });
    window.__booted = true;
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
</script>"""


def prepare(index: Path) -> Path:
    raw = index.read_text(encoding="utf-8", errors="replace")
    comps = {}
    for rel in re.findall(r'data-composition-src=["\']([^"\']+)["\']', raw):
        p = index.parent / rel
        if p.exists():
            text = p.read_text(encoding="utf-8", errors="replace")
            comps[rel] = text
            for sub in re.findall(r'data-composition-src=["\']([^"\']+)["\']', text):  # 嵌套子画面
                q = index.parent / sub
                if q.exists():
                    comps[sub] = q.read_text(encoding="utf-8", errors="replace")
    safe = json.dumps(comps).replace("</", "<\\/").replace("<!--", "<\\!--")
    head = f"<script>window.__timelines=window.__timelines||{{}};window.__COMPOSITIONS__={safe};</script>"
    out = raw.replace("__VIDEO_DURATION__", "15")
    out = re.sub(r"<head[^>]*>", lambda m: m.group(0) + "\n" + head, out, count=1) if re.search(r"<head[^>]*>", out) else head + out
    out = out.replace("</body>", PLAYER + "\n</body>") if "</body>" in out else out + PLAYER
    tmp = index.parent / ".atlas-render.html"
    tmp.write_text(out, encoding="utf-8")
    return tmp


def render(page, index: Path, sid: str, tmpdir: Path):
    page_file = prepare(index)
    try:
        size = re.search(r'data-width="(\d+)"[^>]*data-height="(\d+)"', index.read_text(encoding="utf-8", errors="replace"))
        w, h = (int(size.group(1)), int(size.group(2))) if size else (1920, 1080)
        page.set_viewport_size({"width": w, "height": h})
        page.goto(page_file.as_uri(), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_function("window.__booted === true", timeout=30000)
        page.wait_for_timeout(2500)  # 等字体、子画面脚本
        try:
            page.evaluate("document.fonts.ready")
        except Exception:
            pass
        dur = float(page.evaluate("__duration()"))
        from_zero = dur < 0  # 单文件模板：动画都在开头，从第 0 秒截
        dur = abs(dur)
        # 1 帧/秒扫一遍，挑变化最多的 6 秒
        import numpy as np
        from PIL import Image
        import io
        thumbs = []
        for t in ([] if from_zero else range(0, max(1, int(dur)))):
            page.evaluate(f"__seek({t + 0.5})")
            page.wait_for_timeout(60)
            img = Image.open(io.BytesIO(page.screenshot(type="jpeg", quality=40))).convert("L").resize((96, 54))
            thumbs.append(np.asarray(img, dtype=np.float32))
        win = int(CLIP)
        best, start = -1.0, 0.0
        for s in range(0, max(1, len(thumbs) - win + 1)):
            seg = thumbs[s:s + win]
            score = sum(float(np.abs(seg[i + 1] - seg[i]).mean()) for i in range(len(seg) - 1)) + \
                    sum(float(x.std()) for x in seg) * 0.2
            # 片头片尾多是 logo，稍微偏向中段
            mid, half = (len(thumbs) - win) / 2, max(1.0, (len(thumbs) - win) / 2)
            score *= 1 - 0.35 * abs(s - mid) / half
            if score > best:
                best, start = score, float(s)
        frames = tmpdir / sid
        frames.mkdir(parents=True, exist_ok=True)
        n = int((min(CLIP, dur + 1.0) if from_zero else min(CLIP, max(1.0, dur - start))) * FPS)
        for i in range(n):
            page.evaluate(f"__seek({start + i / FPS})")
            page.screenshot(path=str(frames / f"{i:04d}.jpg"), type="jpeg", quality=85)
        mp4, jpg = MEDIA / f"{sid}.mp4", MEDIA / f"{sid}.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", str(frames / "%04d.jpg"),
                        "-vf", "scale=480:-2:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-crf", "31",
                        "-preset", "slow", "-movflags", "+faststart", str(mp4)], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(frames / f"{min(n - 1, FPS * 2):04d}.jpg"),
                        "-vf", "scale=480:-2", "-q:v", "4", str(jpg)], check=True)
        return start, dur
    finally:
        page_file.unlink(missing_ok=True)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    cat = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    todo = []
    for s in cat:
        if args and s["id"] not in args:
            continue
        doc = s.get("doc") or ""
        idx = None
        for cand in [doc] + list(s.get("files") or []):
            p = SRC / cand if cand else None
            if p and (p.name == "index.html" or (p.suffix == ".html" and s.get("source") == "hfreg")) and p.exists():
                idx = p
                break
            if p and p.is_dir() and (p / "index.html").exists():
                idx = p / "index.html"
                break
        if idx is None and doc:
            d = (SRC / doc).parent
            if (d / "index.html").exists():
                idx = d / "index.html"
        if idx is None or s.get("method") != "代码渲染":
            continue
        if not force and (MEDIA / f"{s['id']}.mp4").exists():
            continue
        todo.append((s["id"], idx))
    print(f"要渲染 {len(todo)} 条")
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        for sid, idx in todo:
            page = browser.new_page(device_scale_factor=0.25)
            try:
                start, dur = render(page, idx, sid, Path(td))
                print(f"  好了 {sid}（全长 {dur:.1f}s，取 {start:.0f}–{start + CLIP:.0f}s）")
            except Exception as e:
                print(f"  没做成 {sid}: {str(e)[:200]}")
            finally:
                page.close()
        browser.close()


if __name__ == "__main__":
    main()
