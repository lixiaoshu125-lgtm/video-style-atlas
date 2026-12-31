"""视频风格图鉴 MCP 插件（不依赖第三方包，标准输入输出 JSON-RPC）。

给 Claude / Codex / Antigravity 等 AI 客户端用：按用途搜风格、按卡号取完整做法（含上游风格文档原文）。
注册（Claude Code / Claude 桌面版 Code 页）：
  claude mcp add --scope user video-style-atlas -- python -I -X utf8 <本仓库>/mcp/server.py
"""
import io, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
ONLINE = "https://lixiaoshu125-lgtm.github.io/video-style-atlas/"  # 在线版，不用开本机服务，#卡号 直接跳到那张卡
sys.path.insert(0, str(ROOT / "tools"))
import sou  # noqa: E402  搜索词怎么配、搜不到怎么说（七个库共用的做法，2026-12-22）
sou.LIB = "图鉴"
DOC_LIMIT = 24000

sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n")

_cat = None


def catalog():
    global _cat
    if _cat is None:
        _cat = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    return _cat


def brief(s):
    return {
        "id": s["id"], "用过没": s.get("used") or "没有记录", "名字": s.get("name_cn"), "英文": s.get("name_en"), "长什么样": s.get("look_cn"),
        "用途": s.get("uses"), "做法": s.get("method"), "节奏": s.get("pace"),
        "能放数字人": s.get("can_avatar"), "来源": s.get("source_name"), "类型": s.get("kind"), "细分": s.get("sub"),
        **({"广告里出现次数": s["ad_count"]} if s.get("ad_count") is not None else {}),
        "看预览": f"{ONLINE}#{s['id']}",
    }


# 大白话说法 → 卡上实际写的词。搜左边的词，卡里有右边任何一个就算中（2026-12-28 加，来自查库测验里一条没中的说法）。
ALIAS = {
    "亮底": ("白底", "浅色", "米白", "奶油", "浅灰", "暖白", "纸底", "亮色"),
    "黑底": ("纯黑", "近黑", "深色", "暗色", "黑色背景", "暗底"),
    "落版": ("收尾", "结尾卡", "片尾", "结束卡", "lockup", "outro"),
    "字卡": ("标题卡", "大字", "文字卡", "title card"),
    "弹窗": ("通知", "toast"),
    "实拍": ("写实", "实景"),
    "手工": ("纸片", "剪纸", "积木", "手作"),
    "卡通": ("手绘", "插画"),
}


def _full(s):
    base = " ".join(str(s.get(k) or "") for k in ("id", "name_cn", "name_en", "look_cn", "ad_tip_cn", "avatar_how_cn", "uses", "sub", "prompt_en", "aka", "used_tag"))
    low = base.lower()
    also = [k for k, vs in ALIAS.items() if k not in base and any(v in low for v in vs)]
    return base + (" 也叫：" + " ".join(also) if also else "")


def _short(s):  # 单个字只在这里找：中英文名字
    return f"{s.get('name_cn') or ''} {s.get('name_en') or ''} {' '.join(s.get('aka') or [])}"   # aka＝这张卡别的叫法（大白话），和名字同一档


def score(s, words):
    hay = _full(s).lower()
    return sum(hay.count(w) for w in words if sou.hit(w, hay, _short(s).lower()))


def search_styles(query="", use="", method="", can_avatar=None, source="", kind="", sub="", limit=20):
    C = catalog() if kind == "提示词例子" or source == "seedprompt" else [s for s in catalog() if s.get("kind") != "提示词例子"]
    if kind == "运镜":
        return {"共找到": 0, "列出": [], "说明": "运镜不在风格图鉴里了，去运镜库查：camera-move-library 的 search_moves。"}
    use = sou.fit(use, C, lambda s: s.get("uses"))
    f = {k: v for k, v in {"kind": kind, "sub": sub, "use": use, "method": method, "source": source}.items() if v}
    get = {"kind": lambda s: s.get("kind"), "sub": lambda s: s.get("sub"), "use": lambda s: s.get("uses") or [], "method": lambda s: s.get("method"),
           "source": lambda s: s.get("source")}
    for k, v in f.items():  # 筛选词填错：列出能填的
        if k == "source" and any(v in (s.get("source_name") or "") for s in C):
            continue
        bad = sou.check_filter(k, v, C, get[k], "eq")
        if bad:
            return {"共找到": 0, "列出": [], **bad}
    words = sou.words(query)
    if not words and not f and can_avatar is None:
        return sou.nothing(words, len(C))
    items = C
    if kind:
        items = [s for s in items if s.get("kind") == kind]
    if sub:
        items = [s for s in items if s.get("sub") == sub]
    if use:
        items = [s for s in items if use in (s.get("uses") or [])]
    if method:
        items = [s for s in items if s.get("method") == method]
    if source:
        items = [s for s in items if s.get("source") == source or source in (s.get("source_name") or "")]
    if can_avatar is not None:
        items = [s for s in items if bool(s.get("can_avatar")) == bool(can_avatar)]
        f["can_avatar"] = can_avatar
    fdesc = "、".join(f"{k}={v}" for k, v in f.items())
    info, got, wh = {}, {}, {}
    if not items:
        info["没找到"] = f"筛选条件（{fdesc}）叠在一起一条都没有。"
    elif words:
        scope = len(items)
        rows, per = sou.rank(items, words, _full, _short)
        rows, all_hit = sou.pick(rows, words)
        tiers = lambda s: [_short(s), " ".join([s.get("look_cn") or "", " ".join(s.get("uses") or []), s.get("sub") or "", s.get("ad_tip_cn") or ""])]
        rows = sou.order(rows, tiers, tie=lambda s: 0 if s.get("used_tag") == "自家用过" else 1)  # 名字里中的在前，再是长什么样 / 用途；一样时自家用过的在前（自家练手片的画面 ownfilm 不算，不排前）
        wh = {s["id"]: sou.snip(_full(s), g, [_short(s), " ".join([s.get("look_cn") or "", " ".join(s.get("uses") or []), s.get("sub") or ""])]) for s, g in rows}  # 只要返回里看得到的字段没有这个词，就摘出在哪中的
        items = [s for s, _ in rows]   # 2026-12-22 改：没有命中就是 0 条，不再拿过滤后的全部凑数
        got = {s["id"]: g for s, g in rows}
        info.update(sou.notes(words, per, all_hit, len(rows), scope, f"筛选（{fdesc}）留下的" if fdesc else "风格图鉴"))
        if not rows:
            info["没找到"] = "没有命中：图鉴里没有和这些词相关的风格，不要拿不相干的卡顶。可以换个说法（画面长什么样、用途），或只用 use / kind 筛选自己翻。"
    else:
        info["说明"] = f"没填搜索词，下面是筛选条件（{fdesc}）留下的全部，按库里顺序，不是匹配排序。"
    structs = []
    if not kind:  # 脚本结构（分几段、每段干什么）不和画面风格混排，单独给几条可配的
        structs = [s for s in items if s.get("kind") == "脚本结构"][:3]
        items = [s for s in items if s.get("kind") != "脚本结构"]
    limit = max(1, min(int(limit or 20), 60))
    show = items[:limit]
    out = {"共找到": len(items), "总数说明": sou.total_line(len(items), len(show)) if items else "0 条", **info,
           "列出": [{**brief(s), **({"中了": got[s["id"]]} if info.get("注意") else {}), **({"在哪中的": wh[s["id"]]} if wh.get(s["id"]) else {})} for s in show]}
    if structs:
        out["可配的脚本结构"] = [brief(s) for s in structs]
    out["下一步"] = ("挑中后用 get_style(id) 取完整做法；把候选的「看预览」链接给用户看再拍板。"
                  "做发布片 / 宣传片时，画面风格卡配一张脚本结构卡（kind=脚本结构），镜头怎么动去运镜库（search_moves）。" if show
                  else "图鉴里没有就照实告诉用户没有，别拿不相干的卡顶；list_facets 看有哪些用途、类型。")
    return out


def get_style(id, include_doc=True):
    s = next((x for x in catalog() if x["id"] == id), None)
    old = None
    if not s:  # 被并进主卡的旧卡号
        s = next((x for x in catalog() if any(v["id"] == id for v in x.get("merged") or [])), None)
        old = s and f"{id} 已并进 {s['id']}，它那份代码在 merged 里"
    if not s:
        p = ROOT / "归运镜库.json"
        if p.exists() and id in json.loads(p.read_text(encoding="utf-8")):
            return {"这张在运镜库": id, "怎么取": f"camera-move-library 的 get_move('{id}')"}
        cands = [x["id"] for x in catalog() if id.lower() in x["id"].lower() or id in (x.get("name_cn") or "")]
        return {"错误": f"没有卡号 {id}", "可能是": cands[:10]}
    out = {**({"旧卡号": old} if old else {}), **{k: v for k, v in s.items() if k != "media"}}
    if s.get("merged"):
        out["merged"] = [{**{k: x for k, x in v.items() if k != "media"}, "本地文件": [str(SRC / f) for f in [v.get("doc"), *(v.get("files") or [])] if f]} for v in s["merged"]]
    out["看预览"] = f"{ONLINE}#{s['id']}"
    out["本地文件"] = {"文档": str(SRC / s["doc"]) if s.get("doc") else None,
                     "关键文件": [str(SRC / f) for f in s.get("files") or []]}
    if include_doc and s.get("source") == "seedprompt":
        out["风格文档原文"] = "（这是一条视频模型提示词，见 prompt_en；按用户主题替换主体、产品、场景后用）"
    elif include_doc and s.get("doc"):
        p = SRC / s["doc"]
        if p.exists():
            text = p.read_text(encoding="utf-8", errors="replace")
            out["风格文档原文"] = text[:DOC_LIMIT] + (f"\n…（截断，全文 {len(text)} 字，读本地文件）" if len(text) > DOC_LIMIT else "")
        else:
            out["风格文档原文"] = "本地没有这个文件：先运行 tools/fetch_sources.py 拉取来源仓库。"
    out["做片规矩"] = ("1) 只学风格的做法，构图、角色、文案按用户的主题重新设计，不照搬演示片内容；"
                   "2) 先出静图或 3–4 秒小样给用户看，认可再做整条；"
                   "3) 用视频模型（花钱）的一律先报哪几段、多少钱，等用户同意；"
                   "4) 成片里不要出现上游作者的品牌、角色（如 Clawd）和第三方商标。")
    return out


def list_facets():
    from collections import Counter
    c = catalog()
    return {"总数": len(c),
            "按用途": Counter(u for s in c for u in s.get("uses") or []).most_common(),
            "按做法": Counter(s.get("method") for s in c).most_common(),
            "按来源": Counter(s.get("source_name") for s in c).most_common(),
            "按类型": Counter(s.get("kind") for s in c).most_common(),
            "按用过没": Counter(s.get("used_tag") for s in c).most_common(),
            "按细分": Counter(f"{s.get('kind')}·{s.get('sub')}" for s in c if s.get("sub")).most_common(),
            "能放数字人": sum(1 for s in c if s.get("can_avatar")),
            "在线看": ONLINE}


def mix_styles(ids, plan=""):
    """混搭：返回几张卡的要点，方便 AI 组合（A 的字、B 的色、C 的动效）。"""
    got = []
    for i in ids or []:
        s = next((x for x in catalog() if x["id"] == i), None)
        if s:
            got.append({"id": i, "名字": s.get("name_cn"), "长什么样": s.get("look_cn"),
                        "广告用法": s.get("ad_tip_cn"), "做法": s.get("method"), "文档": str(SRC / s["doc"]) if s.get("doc") else None})
    return {"混搭的卡": got, "用户的分配": plan or "（没说，就按前半段 / 后半段，或字 / 色 / 动效分配，并先问用户）",
            "提醒": "做法不同（代码渲染 vs 视频模型）的卡混搭时，通常用代码做字幕、版式、动效层，视频模型出实拍感画面，最后合成。先出 30 秒样片。"}


TOOLS = [
    {"name": "search_styles",
     "description": "在视频风格图鉴里搜风格（800 多种，分四类：动效零件＝字幕样式、光标、转场、高亮等叠加小效果；画面风格＝整片长什么样，如代码做片风格、发布片、数字人口播包装；脚本结构＝发布片分几段、每段干什么；提示词例子＝150 条开源提示词，点名 kind 才出）。镜头怎么动不在这里，去运镜库。按主题关键词、用途、类型过滤，返回真实总数、卡号、中文名、长什么样、在线预览链接；没有命中就是 0 条（不凑数），单个字只在名字里找，筛选词填错会列出能填的。做片前先用它挑 3–5 个画面风格候选给用户看预览，发布片再配一张脚本结构。",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "主题或画面关键词，中英文都行，如『玻璃 产品 科技感』『水墨』『新闻主播』"},
         "use": {"type": "string", "description": "做哪种片子：产品宣传片（宣传广告）/ 产品发布片 / 品牌片 / 数字人口播 / 解说片 / 数据新闻 / 社媒短片 / MV音乐 / 游戏预告 / 片头片尾 / 艺术动画 / 纪录叙事；旧叫法也认。每张卡只挂 0–2 个最主要的用途；字幕、人名条这类通用零件多半不挂用途，用 kind=动效零件 + sub 找"},
         "method": {"type": "string", "enum": ["代码渲染", "视频模型", "数字人包装", "混合"]},
         "can_avatar": {"type": "boolean", "description": "只要能放数字人的风格"},
         "kind": {"type": "string", "enum": ["画面风格", "动效零件", "脚本结构", "提示词例子"], "description": "只看某一类（动效零件＝字幕样式、光标、转场、高亮、人名条这类能叠在任何画面上的小效果）；不填时脚本结构单独列在「可配的脚本结构」"},
         "sub": {"type": "string", "description": "细分（先定 kind）。画面风格：真人出镜/实拍写实/三维渲染/界面演示/排版大字/图形动效/数据图表/手绘插画/复古质感/抽象特效；动效零件：字幕/文字动效/人名条标题条/标注高亮/数据图表/界面元素/背景氛围/转场/Logo演绎/镜头效果"},
         "source": {"type": "string", "description": "来源短名：opuscar / mg / huashu / launches / htmlvideo / koubo / seedprompt / launchtpl（公司 launch 脚本结构）/ hfreg（HyperFrames 官方模板：画面块 + 动效零件）/ ownfilm（自家片里定下来的样子）/ own（自家写的动效零件）"},
         "limit": {"type": "integer", "default": 20}}}},
    {"name": "get_style",
     "description": "按卡号取一种风格的完整做法：画面描述、广告用法、怎么放数字人、本地文件路径、怎么照着做片、许可，以及上游风格文档原文。用户说了卡名或你选定风格后调用，然后照文档按用户主题出片。",
     "inputSchema": {"type": "object", "required": ["id"], "properties": {
         "id": {"type": "string", "description": "卡号，如 opuscar-glass-product"},
         "include_doc": {"type": "boolean", "default": True}}}},
    {"name": "list_facets",
     "description": "列出图鉴里有哪些用途、做法、来源，各有多少种，以及看板地址。",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "mix_styles",
     "description": "混搭几种风格（如 A 的文字、B 的配色、C 的动效，或前半段 A 后半段 B），返回各卡要点和组合提醒。",
     "inputSchema": {"type": "object", "required": ["ids"], "properties": {
         "ids": {"type": "array", "items": {"type": "string"}},
         "plan": {"type": "string", "description": "怎么分配，如『A 的字、B 的色、C 的动效』"}}}},
]
FUNCS = {"search_styles": search_styles, "get_style": get_style, "list_facets": list_facets, "mix_styles": mix_styles}


def reply(id_, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": id_}
    if error:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(req):
    m, id_ = req.get("method"), req.get("id")
    if id_ is None:  # 通知，不回
        return
    if m == "initialize":
        ver = (req.get("params") or {}).get("protocolVersion") or "2025-06-18"
        reply(id_, {"protocolVersion": ver, "capabilities": {"tools": {}},
                    "serverInfo": {"name": "video-style-atlas", "version": "1.0.0"},
                    "instructions": "视频风格图鉴：做宣传广告、产品发布片、数字人视频时，先 search_styles 挑候选给用户看预览，选定后 get_style 取完整做法照着做。每条结果的「用过没」写着自家片用过没有、用户看过没有；多数卡是开源模板、自家没试过，库里没有对口的就照实说没有。标「自家练手片」的只供看个样子，不当范本、不直接拿来拼。"})
    elif m == "ping":
        reply(id_, {})
    elif m == "tools/list":
        reply(id_, {"tools": TOOLS})
    elif m == "tools/call":
        p = req.get("params") or {}
        fn = FUNCS.get(p.get("name"))
        if not fn:
            reply(id_, error={"code": -32602, "message": f"没有这个工具：{p.get('name')}"})
            return
        try:
            a = p.get("arguments") or {}
            res = fn(**a)
            if p.get("name") == "search_styles":
                res = sou.finish(res, a.get("query", ""))
            reply(id_, {"content": [{"type": "text", "text": sou.dump(res)}]})
        except Exception as e:  # 工具出错也要回给客户端
            reply(id_, {"content": [{"type": "text", "text": f"出错：{e}"}], "isError": True})
    elif m in ("resources/list", "prompts/list"):
        reply(id_, {"resources": []} if m == "resources/list" else {"prompts": []})
    else:
        reply(id_, error={"code": -32601, "message": f"不支持 {m}"})


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            reply(None, error={"code": -32700, "message": "不是 JSON"})
            continue
        handle(req)


if __name__ == "__main__":
    main()
