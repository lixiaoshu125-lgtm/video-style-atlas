"""把 tools/adapters/*.json 合成总目录，并补齐看板预览。
用法：python -I -X utf8 tools/build_catalog.py [--no-media]
产出：catalog.json（插件和 AI 读）、site/catalog.js（看板读）、site/media/<id>.mp4/.jpg（预览）。
"""
import json, subprocess, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sou  # noqa: E402  总表：通用名、片种（原件在 repos\\ziyuanku-zongbiao，2026-12-31）

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
MEDIA = ROOT / "site" / "media"
MEDIA.mkdir(parents=True, exist_ok=True)

# 用途、细分的定义和打标签规矩见 tools/分类规则.md；每张卡的分类写在 tools/tags.json（覆盖 adapter 里的原值）
USES = ["宣传广告", "产品发布", "品牌片", "数字人口播", "知识解说", "数据新闻", "社媒短片", "MV音乐",
        "游戏预告", "片头片尾", "艺术动画", "纪录叙事"]
SUBS = {
    "画面风格": ["真人出镜", "实拍写实", "三维渲染", "界面演示", "排版大字", "图形动效", "数据图表", "手绘插画", "复古质感", "抽象特效"],
    "动效零件": ["字幕", "文字动效", "人名条标题条", "标注高亮", "数据图表", "界面元素", "背景氛围", "转场", "Logo演绎", "镜头效果"],
    "运镜": ["推拉变焦", "摇移", "环绕", "跟拍", "升降俯冲", "固定与手持", "角度构图", "叙事组合"],
    "脚本结构": [],
}
SUBS["提示词例子"] = SUBS["画面风格"]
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
    "adcam": "运镜：这是广告里常用的一种镜头运动，不是整片风格。先按这一刻要的情绪选它，把文档里的「套用句」（prompt_en）的 [subject] 换成画面主体，写进 Seedance 等视频模型的提示词（ai-film-generate 技能；生成视频前先报价等用户同意）；推近要写明推到什么景别为止。「界面放大」用代码在录屏上做缩放平移，不用视频模型。",
    "hfreg": "代码做片：HyperFrames 官方模板（HTML + GSAP，逐帧渲成 MP4）。画面块是一整段场景，动效零件是叠在画面上的小效果（字幕样式、光标、转场、高亮、人名条），可以混进任何风格。照 doc 指向的 HTML 改文案、颜色、素材；正式渲染用 HyperFrames（`npx hyperframes render`，要先装），或本仓库 tools/render_html_previews.py 的逐帧截图做法。变体见 variants。",
    "shotcraft": "动效零件：读卡文件（意图、参数表、命门、已知坑）和 demos/ 里的 Remotion 参考实现，用 HyperFrames（HTML + GSAP，按帧算样式）照着做；不用 Remotion（公司商用按人头付费）。2026-12-13 用 HyperFrames 照 3 张卡重做过，和原版几乎一样。",
    "own": "动效零件（自家写的）：读 doc 指向的 说明.md（画面、什么时候用、参数、翻车点），直接改同文件夹的 index.html（HyperFrames 工程：改文案、颜色、时间点），在那个文件夹跑 `npx --yes hyperframes@0.10.43 render -o 输出.mp4 .` 渲成 MP4（本机免费），再叠到片子里。预览里的文案和产品是占位；这些卡没在片子里用过、用户没看过，第一次用先出几秒小样给用户看。",
    "refstyle": "画面风格（参考片拆出来的）：读 doc 指向的 风格.md（看到的色板、线条、透视、翻车点 + 提示词骨架），按用户的故事重写镜头，照 ai-film-generate 技能用视频模型出片；生成视频前先报价等用户同意。卡上写的是参考片作者出片验证过的样子，我们自己没用这个风格出过片，第一次用先出静图或 3–4 秒小样。",
    "ownfilm": "自家片里定下来的样子：读 doc 指向的 风格.md（长什么样、什么时候用 / 别用、怎么做出来的、翻车点、验过没）。做法每张不一样（写代码渲染、三维渲染、生成图或视频），以卡上「怎么做」那段为准；代码在本机做片仓库对应的片文件夹里，换了电脑没有那个仓库就只照 风格.md 做。样本都只有 1 条片，第一次用先出静图或 3–4 秒小样。",
    "launchtpl": "脚本结构：这是一条发布片 / 宣传片的分段骨架，不管画面长什么样。先按文档的分段表和时长版本（30 / 60 / 90 秒）把用户的主题写成脚本，再另挑一张画面风格卡（search_styles kind=画面风格）照着出画面；代表样片是别家的发布片，只学结构不照搬画面。",
}

# 卡的类型：画面风格（整片长什么样）、运镜（一个镜头怎么动）、脚本结构（片子分几段、每段干什么）、动效零件（叠在任何画面上的小动效：字幕、光标、转场、高亮…）
# 2026-12-31 用户定「风格图鉴是风格图鉴，运镜是运镜，区分开」：运镜 157 张归运镜库，这里只留指路 归运镜库.json；
# seedprompt 那 150 张是一条条提示词、不是风格，单独叫「提示词例子」，不点名要就不出现在搜索里。
KINDS = ["画面风格", "动效零件", "脚本结构", "提示词例子"]


def kind_of(s):
    if s.get("part"):
        return "动效零件"
    if s["source"] == "launchtpl":
        return "脚本结构"
    if s["source"] in ("seedcam", "adcam") or (s.get("uses") or [""])[0] == "运镜参考":
        return "运镜"
    if s["source"] == "seedprompt":
        return "提示词例子"
    return "画面风格"


def ff(*a):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)


def make_media(s):
    """按 adapter 里的 preview 补预览，已有就跳过。返回看板用的媒体信息。"""
    sid, p = s["id"], s.get("preview") or {}
    if p.get("type") == "card":  # 借用另一张卡的预览（同一种运镜的开源示例），不另存文件
        return {k: f"media/{p['id']}.{ext}" for k, ext in (("video", "mp4"), ("poster", "jpg"))
                if (MEDIA / f"{p['id']}.{ext}").exists()}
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


def sync_own():
    """自家写的动效零件源文件在 tools/own_parts/（进仓库），同步一份到 sources/own/（插件从 sources/ 读原文）。"""
    import shutil
    own = ROOT / "tools" / "own_parts"
    if own.exists():
        for d in own.iterdir():
            if d.is_dir() and not d.name.startswith("_"):
                shutil.copytree(d, SRC / "own" / d.name, dirs_exist_ok=True)


def sync_refstyle():
    """参考片拆出的风格卡源文件在 tools/ref_styles/（进仓库），同步一份到 sources/refstyle/。2026-12-17 加。"""
    import shutil
    d0 = ROOT / "tools" / "ref_styles"
    if d0.exists():
        for d in d0.iterdir():
            if d.is_dir() and not d.name.startswith("_"):
                shutil.copytree(d, SRC / "refstyle" / d.name, dirs_exist_ok=True)


def sync_ownfilm():
    """自家片里定下来的样子：源文件在 tools/own_films/（进仓库），同步一份到 sources/ownfilm/。2026-12-28 加。"""
    import shutil
    d0 = ROOT / "tools" / "own_films"
    if d0.exists():
        for d in d0.iterdir():
            if d.is_dir() and not d.name.startswith("_"):
                shutil.copytree(d, SRC / "ownfilm" / d.name, dirs_exist_ok=True)


def used_of(s, u):
    """搜索结果和看板上那句「自家用过没有」。数从 tools/used.json 来（tools/scan_used.py 生成，手写的在 note），没有记录的按来源写。
    返回 (短标, 一句话)。短标只有五种：自家用过 / 自家练手片 / 自家做的没用过 / 记录里提到过 / 没试过。"""
    m = f"；做片记录里另提到过 {u['mentions']} 处" if u.get("mentions") else ""
    if s["source"] == "ownfilm":  # 2026-12-28：自家练手片的画面作用有限，单独一个标，搜索时不排前
        return "自家练手片", "自家练手片的画面，只供看个样子：不是经典范本，也不是拆好能直接拼的零件；" + u.get("note", "没有记录").removeprefix("自家用过：") + m
    if u.get("films"):
        t = f"自家用过：{u['films']} 条片 {u['shots']} 镜"
        if not u.get("seen"):
            t += "，没给用户看过"
        elif not u.get("flagged"):
            t += f"，用户看过 {u['seen']} 镜，没被点过问题"
        elif u.get("about_it"):
            t += f"，用户看过 {u['seen']} 镜，{u['flagged']} 镜被点过问题、有说到它的"
        else:
            t += f"，用户看过 {u['seen']} 镜，{u['flagged']} 镜被点过问题、点的不是它"
        return "自家用过", t
    if u.get("note"):
        return ("自家用过" if u["note"].startswith("自家用过") else "自家做的没用过"), u["note"] + m
    if u.get("mentions"):
        return "记录里提到过", f"做片记录里提到过 {u['mentions']} 处，没核是不是真用上了；没有用户看后的记录"
    if s["source"] == "refstyle":
        return "没试过", "参考片拆出来的，自家没试过"
    if s["source"] in ("adcam", "launchtpl"):
        return "没试过", "公司内部资料整理的，自家没有用过的记录"
    return "没试过", "开源的，自家没试过"


def main():
    sync_own()
    sync_refstyle()
    sync_ownfilm()
    uf = ROOT / "tools" / "used.json"
    used = json.loads(uf.read_text(encoding="utf-8")) if uf.exists() else {}
    src_info = {s["key"]: s for s in json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))["sources"]}
    styles, seen, problems, moved = [], set(), [], {}
    tags_file = ROOT / "tools" / "tags.json"
    tags = json.loads(tags_file.read_text(encoding="utf-8")) if tags_file.exists() else {}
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
            s["kind"] = kind_of(s)
            tg = tags.get(sid)
            if tg:
                s["kind"] = tg.get("kind") or s["kind"]
                s["uses"], s["sub"] = tg.get("uses", []), tg.get("sub", "")
            else:
                problems.append(f"{sid}: 没在 tools/tags.json 里分类（照 tools/分类规则.md 补）")
                s["uses"] = [u for u in s.get("uses", []) if u in USES][:2]
                s["sub"] = ""
            if s["kind"] not in ("画面风格", "脚本结构", "提示词例子"):  # 字幕、转场、运镜放在哪种片子上都行，「可放数字人」对它们没有区分度，只会让这个筛选变成一大堆
                s["can_avatar"] = False
            if s["kind"] == "运镜":
                moved[sid] = s["name_cn"]
                continue
            bad = [u for u in s["uses"] if u not in USES]
            if bad or len(s["uses"]) > 2 or (s["sub"] and s["sub"] not in SUBS.get(s["kind"], [])):
                problems.append(f"{sid}: 用途或细分不在清单里 {s['uses']} {s['sub']}")
            if s.get("method") not in METHODS:
                problems.append(f"{sid}: method 不对 {s.get('method')}")
            for path in [s.get("doc")] + list(s.get("files") or []):
                if path and not (SRC / path).exists():
                    problems.append(f"{sid}: 路径不存在 {path}")
            info = src_info.get(key, {})
            s["source_name"] = info.get("name", key)
            s["license"] = info.get("license", "")
            s["credit"] = info.get("credit", "")
            s["used_tag"], s["used"] = used_of(s, used.get(sid, {}))
            s["how_to_make"] = s.get("how_to_make") or HOW.get(key, "")  # 单张卡自己写了做法就用它的（如 own-title-rise-behind-product 是 Python 不是 HyperFrames）
            if "--no-media" not in sys.argv or (s.get("preview") or {}).get("type") == "card":
                s["media"] = make_media(s)
            else:
                s["media"] = {k: v for k, v in (("video", f"media/{sid}.mp4"), ("poster", f"media/{sid}.jpg"))
                              if (ROOT / "site" / v).exists()}
            styles.append(s)
    order = {k: i for i, k in enumerate(src_info)}
    styles.sort(key=lambda s: (order.get(s["source"], 99), s["id"]))
    # 合并重复的卡、给相近的卡互相指路（tools/merge.json，2026-12-31）
    mf = json.loads((ROOT / "tools" / "merge.json").read_text(encoding="utf-8"))
    by, redirect = {s["id"]: s for s in styles}, {}
    for head, cfg in mf["合"].items():
        c = by.get(head)
        for m in cfg["merge"]:
            v = by.get(m)
            if not c or not v or m in redirect or m == head:
                problems.append(f"merge.json: {head} 要并的 {m} 不对（主卡或旧卡不存在，或已被并）")
                continue
            redirect[m] = head
            c.setdefault("merged", []).append({"why": cfg["why"], **{k: v[k] for k in ("id", "name_cn", "name_en", "look_cn", "ad_tip_cn", "avatar_how_cn",
                                              "doc", "files", "preview_url", "upstream_url", "source", "source_name", "license", "credit", "used", "media") if v.get(k)}})
            c["aka"] = list(dict.fromkeys((c.get("aka") or []) + [v["name_cn"], v["name_en"], *(v.get("aka") or [])]))
            c["uses"] = list(dict.fromkeys(c["uses"] + v["uses"]))[:2]
    styles = [s for s in styles if s["id"] not in redirect]
    problems += sou.unify("图鉴", styles)
    for g in mf["相近"]:
        for i in g:
            if i not in by or i in redirect:
                problems.append(f"merge.json: 相近里的 {i} 不存在或已被并")
            else:
                by[i]["near"] = (by[i].get("near") or []) + [f"{j} {by[j]['name_cn']}" for j in g if j != i and j in by]
    (ROOT / "归运镜库.json").write_text(json.dumps(moved, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "catalog.json").write_text(json.dumps(styles, ensure_ascii=False, indent=1), encoding="utf-8")
    lite = [{k: s.get(k) for k in ("id", "name_cn", "name_en", "look_cn", "uses", "method", "pace", "can_avatar",
                                    "avatar_how_cn", "ad_tip_cn", "doc", "files", "upstream_url", "source",
                                    "source_name", "license", "credit", "media", "preview_url", "preview_note", "preview_badge",
                                    "kind", "sub", "ad_count", "mood", "prompt_en", "variants", "used_tag", "used", "aka", "merged", "near")} for s in styles]
    (ROOT / "site" / "catalog.js").write_text("window.CATALOG = " + json.dumps(lite, ensure_ascii=False) + ";\nwindow.REDIRECT = " + json.dumps(redirect) + ";\n",
                                              encoding="utf-8")
    print(f"{len(styles)} 种风格（另有 {len(redirect)} 张重复的并进了主卡）→ catalog.json、site/catalog.js")
    for p in problems[:40]:
        print("  问题：", p)
    if len(problems) > 40:
        print(f"  …还有 {len(problems) - 40} 个问题")


if __name__ == "__main__":
    main()
