"""把 tools/adapters/*.json 合成总目录，并补齐看板预览。
用法：python -I -X utf8 tools/build_catalog.py [--no-media]
产出：catalog.json（插件和 AI 读）、site/catalog.js（看板读）、site/media/<id>.mp4/.jpg（预览）。
"""
import json, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
MEDIA = ROOT / "site" / "media"
MEDIA.mkdir(parents=True, exist_ok=True)

USES = ["宣传广告", "产品发布", "品牌片", "数字人口播", "知识解说", "数据新闻", "社媒短片", "MV音乐",
        "游戏预告", "片头片尾", "艺术动画", "纪录叙事", "运镜参考"]
METHODS = ["代码渲染", "视频模型", "数字人包装", "混合"]

# 每个来源怎么照着做片（插件 get_style 会一起返回）
HOW = {
    "opuscar": "代码做片：读 STYLE.md 定画面规矩，参考 demo/ 的代码结构（Three.js / Canvas / HTML 逐帧渲染）。仓库自带 Claude Code 插件（plugin/）和 tools/ 渲染、配音、混音脚本，按其 README / DIRECTOR.md 走。文档 CC BY-NC：只照着做自己的片，不要把文档原样转发给外人。",
    "mg": "代码做片：读 prompts/<风格>.md（就是给 Claude 的一句话提示词 + 导演笔记），参考 demos/ 对应源码，按仓库 README 的 harness 渲染成 MP4。",
    "huashu": "代码做片：按 huashu-art-motion 的 SKILL.md 流程（一帧先行 → 渲染器 → 让画活起来），风格细节读对应配方卡；口播整片看 references/12、13。可以直接把仓库当技能装进 ~/.claude/skills 用。",
    "launches": "代码做片：HyperFrames（HTML 写画面、渲成 MP4）。参考这支发布片的工程结构（compositions/、index.html、hyperframes.json），用 `npx hyperframes` 渲染；需要先装 HyperFrames（heygen-com/hyperframes）。",
    "htmlvideo": "代码做片：html-video 模板（HTML/CSS + 数据驱动），按仓库 README 装好后选这个模板、填文案数据、本地导出 MP4。",
    "koubo": "数字人口播：先用数字人工具出口播视频（我们走 ai-film-avatar / 客户专属技能），再按这个风格的剪辑规范和包装组件（Remotion）加字幕条、信息卡、B-roll。",
    "seedcam": "视频模型：把这个运镜的提示词写法用到 Seedance 2.5（WaveSpeed）里，按 ai-film-generate 技能出片；生成视频前先报价等用户同意。",
    "seedprompt": "视频模型：以这条 Seedance 2.5 提示词为底，替换主体、产品、场景后出片（ai-film-generate 技能，WaveSpeed）；生成视频前先报价等用户同意。",
}


def ff(*a):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)


def make_media(s):
    """按 adapter 里的 preview 补预览，已有就跳过。返回看板用的媒体信息。"""
    sid, p = s["id"], s.get("preview") or {}
    mp4, jpg = MEDIA / f"{sid}.mp4", MEDIA / f"{sid}.jpg"
    url = s.get("preview_url") or ""
    if (p.get("type") in (None, "none")) and url.lower().split("?")[0].endswith((".mp4", ".mov", ".webm")) and not mp4.exists():
        local = SRC / "_remote" / f"{sid}.mp4"  # 外链示例视频先下到本机（不进仓库）
        local.parent.mkdir(parents=True, exist_ok=True)
        if not local.exists():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "video-style-atlas/1.0"})
                with urllib.request.urlopen(req, timeout=120) as r, open(local, "wb") as f:
                    f.write(r.read())
            except Exception as e:
                print("外链预览没下到：", sid, e)
        if local.exists():
            p = {"type": "video", "path": f"_remote/{sid}.mp4", "start": 0}
    if not mp4.exists() and not jpg.exists() and p.get("type") not in (None, "none") and p.get("path"):
        src = SRC / p["path"]
        if not src.exists():
            print("预览文件不存在：", sid, p["path"])
        else:
            try:
                if p["type"] in ("video", "gif"):
                    start = float(p.get("start") or 0)
                    ff("-ss", f"{start:.2f}", "-t", "6", "-i", str(src), "-an", "-vf",
                       "scale=480:-2:flags=lanczos,fps=24,format=yuv420p", "-c:v", "libx264", "-crf", "31",
                       "-preset", "slow", "-movflags", "+faststart", str(mp4))
                    ff("-ss", f"{start + 2:.2f}", "-i", str(src), "-frames:v", "1", "-vf", "scale=480:-2",
                       "-q:v", "4", str(jpg))
                    if jpg.stat().st_size == 0:
                        jpg.unlink()
                else:
                    ff("-i", str(src), "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "4", str(jpg))
            except subprocess.CalledProcessError as e:
                print("预览没做成：", sid, e)
    out = {}
    if mp4.exists():
        out["video"] = f"media/{sid}.mp4"
    if jpg.exists():
        out["poster"] = f"media/{sid}.jpg"
    return out


def main():
    src_info = {s["key"]: s for s in json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))["sources"]}
    styles, seen, problems = [], set(), []
    for f in sorted((ROOT / "tools" / "adapters").glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        key = data["source"]
        for s in data["styles"]:
            sid = s.get("id", "")
            if not sid or sid in seen:
                problems.append(f"{f.name}: id 空或重复 {sid}")
                continue
            seen.add(sid)
            s["source"] = key
            s["uses"] = [u for u in s.get("uses", []) if u in USES] or ["艺术动画"]
            if s.get("method") not in METHODS:
                problems.append(f"{sid}: method 不对 {s.get('method')}")
            for path in [s.get("doc")] + list(s.get("files") or []):
                if path and not (SRC / path).exists():
                    problems.append(f"{sid}: 路径不存在 {path}")
            info = src_info.get(key, {})
            s["source_name"] = info.get("name", key)
            s["license"] = info.get("license", "")
            s["credit"] = info.get("credit", "")
            s["how_to_make"] = HOW.get(key, "")
            if "--no-media" not in sys.argv:
                s["media"] = make_media(s)
            else:
                s["media"] = {k: v for k, v in (("video", f"media/{sid}.mp4"), ("poster", f"media/{sid}.jpg"))
                              if (ROOT / "site" / v).exists()}
            styles.append(s)
    order = {k: i for i, k in enumerate(src_info)}
    styles.sort(key=lambda s: (order.get(s["source"], 99), s["id"]))
    (ROOT / "catalog.json").write_text(json.dumps(styles, ensure_ascii=False, indent=1), encoding="utf-8")
    lite = [{k: s.get(k) for k in ("id", "name_cn", "name_en", "look_cn", "uses", "method", "pace", "can_avatar",
                                    "avatar_how_cn", "ad_tip_cn", "doc", "files", "upstream_url", "source",
                                    "source_name", "license", "credit", "media", "preview_url", "preview_note")} for s in styles]
    (ROOT / "site" / "catalog.js").write_text("window.CATALOG = " + json.dumps(lite, ensure_ascii=False) + ";\n",
                                              encoding="utf-8")
    print(f"{len(styles)} 种风格 → catalog.json、site/catalog.js")
    for p in problems[:40]:
        print("  问题：", p)
    if len(problems) > 40:
        print(f"  …还有 {len(problems) - 40} 个问题")


if __name__ == "__main__":
    main()
