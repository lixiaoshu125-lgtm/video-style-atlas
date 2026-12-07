"""把公司内部的两个站整理成图鉴能读的本地文档（放 sources/，不进仓库）。
用法：python -I -X utf8 tools/internal_sources.py      （fetch_sources.py 末尾也会调它）

- adcam：老板做的「Vivago · 广告运镜库」https://vivago-camera-moves.vercel.app/ （data.json）
  → sources/adcam/<运镜>.md：定义、广告里拿来干什么、情绪、怎么认、提示词、Higgsfield 预设、真实广告片段出处（只留链接）。
- launchtpl：公司「AIwatch launch 视频库」的脚本模板页 https://launchvideo-clone.vercel.app/#/script-templates
  （data/script_templates.json）→ sources/launchtpl/<模板>.md：结构、适合 / 别用、给客户的一句话、30/60/90 秒版、代表样片链接。

原站的视频片段是品牌广告和别家发布片，版权归各品牌，这里只记出处链接，不下载。
"""
import json, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
UA = {"User-Agent": "video-style-atlas/1.0"}
ADCAM_URL = "https://vivago-camera-moves.vercel.app/data.json"
TPL_URL = "https://launchvideo-clone.vercel.app/data/script_templates.json"


def get_json(url, cache):
    cache.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            cache.write_bytes(r.read())
    except Exception as e:
        if not cache.exists():
            raise
        print("  没取到最新的，用本机旧的：", url, e)
    return json.loads(cache.read_text(encoding="utf-8"))


def adcam():
    d = get_json(ADCAM_URL, SRC / "adcam" / "data.json")
    groups = d.get("groups", {})
    presets = {}
    for p in (d.get("hf") or {}).get("presets", []):
        presets.setdefault(p["move"], []).append(p)
    for m in d["moves"]:
        clips = [c for c in d.get("clips", []) if c.get("move") == m["id"]]
        L = [f"# {m['zh']}（{m['en']}）", "",
             f"来源：公司内部「Vivago · 广告运镜库」（老板做的）{ADCAM_URL.rsplit('/', 1)[0]}/ ，"
             f"数据取自 data.json。库里 78 个真实广告片段中，这种运镜出现 {m.get('n', 0)} 次。", "",
             f"- 别名：{m.get('alias', '')}", f"- 分类：{groups.get(m.get('group'), m.get('group'))}",
             f"- 情绪：{'、'.join(m.get('mood') or [])}（{m.get('emotion', '')}）", "",
             "## 定义", m.get("define", ""), "", "## 广告里拿来干什么", m.get("use", ""), "",
             "## 为什么用", m.get("why", ""), "", "## 常见搭配", m.get("pair", ""), "",
             "## 怎么认", m.get("how", ""), "", "## 容易和什么混", m.get("confuse", ""), "",
             "## 提示词", f"- 中文：{m.get('prompt_zh', '')}", f"- 英文：{m.get('prompt_en', '')}",
             f"- 套用句（把 [subject] 换成画面主体）：`{m.get('prompt_line', '')}`", ""]
        if presets.get(m["id"]):
            L += ["## Higgsfield 对应的镜头预设", ""]
            L += [f"- {p['name']}：`{p['prompt']}`" for p in presets[m["id"]]]
            L.append("")
        if clips:
            L += ["## 库里的真实广告片段（只记出处，视频版权归各品牌，去原站看）", ""]
            for c in clips:
                s = c.get("source") or {}
                L.append(f"- {c.get('subject', '')}｜{c.get('desc', '')}｜{s.get('brand', '')}（{s.get('where', '')}）"
                         f" {c.get('t0', '')}–{c.get('t1', '')} 秒 {s.get('link', '')}")
            L.append("")
        else:
            L += ["库里暂时没有这种运镜的干净广告例子，词条和提示词照样能用。", ""]
        (SRC / "adcam" / f"{m['id']}.md").write_text("\n".join(L), encoding="utf-8")
    print(f"adcam：{len(d['moves'])} 种运镜 → sources/adcam/")


def launchtpl():
    d = get_json(TPL_URL, SRC / "launchtpl" / "script_templates.json")
    variants = d.get("duration_variants") or []
    for t in d["templates"]:
        L = [f"# {t['label']}（{t['id']}）", "",
             "来源：公司内部「AIwatch launch 视频库」脚本模板页 https://launchvideo-clone.vercel.app/#/script-templates ，"
             f"从库里 {d.get('meta', {}).get('source_launches', '')} 条 AI 产品 launch 视频里归纳；"
             f"这一型匹配到 {t.get('sample_count', '')} 条样片。", "",
             t.get("subtitle", ""), "",
             f"- 适合：{'、'.join(t.get('best_for') or [])}", f"- 别用的情况：{t.get('avoid', '')}",
             f"- 给客户 / 写脚本时的一句话：{t.get('client_prompt', '')}", "", "## 结构（按 60 秒左右算）", "",
             "| 时间 | 这一段要干什么 | 具体写什么 |", "|---|---|---|"]
        L += [f"| {s['time']} | {s['purpose']} | {s['what']} |" for s in t.get("structure", [])]
        L += ["", "## 改成别的时长", ""]
        for v in variants:
            L.append(f"- **{v['label']}**（{v.get('best_for', '')}）：" +
                     "；".join(f"{b['time']} {b['what']}" for b in v.get("beats", [])))
        samples = sorted(t.get("samples") or [], key=lambda x: -(x.get("views") or 0))[:8]
        if samples:
            L += ["", "## 代表样片（播放量最高的几条，只记链接；是别家公司的发布片，只学结构不照搬画面）", ""]
            for s in samples:
                url = f"https://x.com/{s.get('handle', '')}/status/{s.get('id', '')}"
                L.append(f"- {s.get('company', '')}｜{s.get('date', '')}｜{s.get('views', 0):,} 次播放｜"
                         f"{round(s.get('duration_s') or 0)} 秒｜{s.get('launch_type', '')} {url}")
        (SRC / "launchtpl" / f"{t['id']}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"launchtpl：{len(d['templates'])} 种脚本结构 → sources/launchtpl/")


if __name__ == "__main__":
    adcam()
    launchtpl()
