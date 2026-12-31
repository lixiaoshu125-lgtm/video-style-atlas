"""搜索词怎么配、搜不到怎么说（各资源库共用）。2026-12-22 加。

**原件在 `repos\\ziyuanku-zongbiao\\sou.py`，各库 tools/ 里的是拷贝，别直接改；改原件后跑那边的 `同步.py`。**
2026-12-31 加：搜之前先过一遍总表 zongbiao.json（通用叫法、片种、卡号对应），结果变短，没搜到的词记进 ~/.claude/没搜到.jsonl。

规矩：
1. 搜索词按空格、逗号、顿号拆开，一个都不扔。
2. 单个汉字（「光」「猫」）只在名字、别名、标签这类短字段里找，不在全文里找——全文里「光」会中「光标」「曝光」。
   另外名字里也排掉几个明显不是那个意思的词（见 FALSE，如「光标」不算「光」）。
3. 单个字母或数字太短，不参与搜索，返回里写明。
4. 两个字以上：在全文里找（英文不分大小写）。
5. 多个词：先要全中；没有全中的，就给部分命中的，每条写「中了」哪几个词，最前面说明「没有一条全中」。
6. 一个词都没中、或者没填词也没填筛选：返回 0 条，写清哪个词没中，不拿全库凑。
7. 筛选词填了这个库里没有的值：不静悄悄返回 0，列出能填哪些词。
8. 总数报真的：「共 74 条，这里给 5 条」。
9. 排序：中的词多的在前；一样多时，词在名字里中的 > 在主要描述里中的 > 只在别的字段（片种、翻车点、提示词原文……）里中的（order）。
10. 否定写法不算命中：词前面紧挨着「无 / 无需 / 零 / 没有 / 不要 / 不需要 / 不加 / 不用 / 禁止 / 去掉 / 别」的（「无旁白」「禁止字幕」），那一处不算；同一张卡别处正常出现还算。
"""
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

SPLIT = r"[\s,，、;；/+＋。]+"
FALSE = {"光": ("光标",), "猫": ("猫头鹰", "天猫")}   # 单字在短字段里也不算命中的词：「光标」是鼠标指针，不是光；「猫头鹰」「天猫」不是猫


NEG = ("不需要", "无需", "没有", "不要", "不加", "不用", "不带", "禁止", "去掉", "无", "没", "别", "零")


def found(w, t):
    """w 在 t 里出现，且至少有一处前面不是否定词。"""
    i = t.find(w)
    while i >= 0:
        if not any(t[max(0, i - len(n)):i] == n for n in NEG):
            return True
        i = t.find(w, i + 1)
    return False


def words(q):
    return [w for w in re.split(SPLIT, str(q or "").lower()) if w]


def _cjk(ch):
    return "\u3400" <= ch <= "\u9fff"


def how(w):
    """single = 单个汉字，只在短字段找；skip = 单个字母数字，不参与；full = 全文找。"""
    if len(w) == 1:
        return "single" if _cjk(w) else "skip"
    return "full"


def hit(w, full, short):
    k = how(w)
    if k == "skip":
        return False
    if k == "single":
        s = short
        for f in FALSE.get(w, ()):
            s = s.replace(f, " ")
        return w in s
    return found(w, full)


# ---------- 总表（2026-12-31）：几个库当一个整体用 ----------
LIB = ""   # 每个库的搜索代码 import 后写上自己是谁：运镜 / 转场 / 组合 / 图鉴 / 爆款 / 声音
_ZB = None


def zb():
    global _ZB
    if _ZB is None:
        p = Path(__file__).resolve().parent / "zongbiao.json"
        _ZB = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"片种": {}, "改名": {}, "叫法": {}, "卡": {}, "卡名": {}}
    return _ZB


def genre(v):
    """片种的旧叫法 → 统一叫法；不是片种就原样还回去。"""
    return zb()["片种"].get(str(v).lower(), v)


def forms(w):
    """这个词还有哪些叫法（不含它自己）。片种的叫法每个库都用；手法的叫法只给没有逐卡对应的库用（图鉴、爆款、声音）。"""
    w = str(w).lower()
    g = zb()["片种"].get(w)
    if g:
        return [x for x in [g, *(k for k, v in zb()["片种"].items() if v == g)] if x.lower() != w]
    return [x for x in zb()["叫法"].get(w, []) if x != w] if LIB in ("图鉴", "爆款", "声音", "提示词") else []


def cards(w, lib=None):
    """总表里这个词对应哪几张卡（只要某个库的，或全部）。"""
    c = zb()["卡"].get(str(w).lower(), [])
    return [x.split(":", 1)[1] for x in c if x.split(":", 1)[0] == lib] if lib else c


def is_card(w, e):
    return isinstance(e, dict) and e.get("id") in cards(w, LIB)


def in_text(x, t):
    """英文按整词对（pan 不算进 expand），中文按包含对。"""
    x = x.lower()
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(x) + r"(?![a-z0-9])", t)) if x.isascii() else found(x, t)


def unify(lib, items):
    """合库最后一步：按总表换成通用名（旧名进别名）、去掉挂错的别名、片种换成统一叫法。卡号不变。返回问题清单。"""
    ch, bad = dict(zb()["改名"].get(lib, {})), []
    for e in items:
        for k in ("genres", "uses"):
            if isinstance(e.get(k), list):
                e[k] = list(dict.fromkeys(genre(x) for x in e[k]))
        c = ch.pop(e["id"], None)
        if not c:
            continue
        key = "aka" if lib == "图鉴" else "aliases"
        old = [e.get("name_cn"), e.get("name_en")]
        e["name_cn"], e["name_en"] = c.get("cn") or old[0], c.get("en") or old[1]
        drop, seen, al = {x.lower() for x in c.get("drop", [])}, {str(e["name_cn"]).lower(), str(e["name_en"]).lower()}, []
        for a in old + list(e.get(key) or []):
            if a and a.lower() not in seen and a.lower() not in drop:
                seen.add(a.lower())
                al.append(a)
        if al or e.get(key):
            e[key] = al
        if c.get("type"):
            e["type"] = c["type"]
    if ch:
        bad.append(f"总表改名里有这个库没有的卡号：{'、'.join(ch)}")
    return bad


def fit(v, items, getter):
    """筛选词换成这个库真有的那个叫法（「宣传广告」「产品广告」都认）；换不了就原样还回去。"""
    if not v:
        return v
    have = set()
    for e in items:
        x = getter(e)
        have.update(str(y) for y in (x if isinstance(x, list) else [x]) if y)
    if str(v) in have:
        return v
    g = zb()["片种"].get(str(v).lower())
    return next((x for x in [g, *(k for k, t in zb()["片种"].items() if t == g)] if x in have), v) if g else v


# 搜索结果只给挑卡要看的几样（字段, 最多几个字）；全文用 get 取。0 = 不截
ROW = {
    "运镜": (("id", 0), ("名字", 0), ("怎么动", 48), ("别用", 40), ("验过没", 60)),
    "转场": (("id", 0), ("名字", 0), ("长什么样", 48), ("位置", 0), ("别用", 40), ("验过没", 60)),
    "组合": (("id", 0), ("name_cn", 0), ("oneliner", 60), ("duration", 0), ("状态", 60)),
    "图鉴": (("id", 0), ("名字", 0), ("细分", 0), ("长什么样", 48), ("做法", 0), ("用过没", 40)),
    "爆款": (("id", 0), ("片名", 40), ("品牌", 0), ("片种", 0), ("时长秒", 0), ("凭什么值得学", 60), ("看过片没有", 24), ("原片", 0),
           ("卡号", 0), ("片段", 0), ("景别", 0), ("运镜", 0), ("画面", 70), ("画面上的字", 40), ("声音", 40),
           ("学什么", 0), ("好在哪", 80), ("怎么照做", 80), ("段落", 0), ("内容", 70), ("复刻难度", 0), ("核对", 12), ("原片（跳到这一秒）", 0)),
    "提示词": (("id", 0), ("标题", 0), ("结论", 0), ("凭什么", 0), ("照着写会得到", 80), ("起作用的几句", 0), ("小心", 70)),
    "声音": (("一行", 0), ("授权", 0), ("一句话", 60), ("提示词", 80), ("试听直链", 0), ("为什么否", 60)),
}
GET = {"运镜": "get_move", "转场": "get_fx", "组合": "get_combo", "图鉴": "get_style", "爆款": "get_video", "声音": "get_sound", "提示词": "get_prompt"}
SITE = {"运镜": "camera-move-library", "转场": "transition-fx-library", "组合": "combo-effects-library", "图鉴": "video-style-atlas", "爆款": "baokuan-video-library"}
MISS = Path(os.path.expanduser("~")) / ".claude" / "没搜到.jsonl"


def _cut(v, n):
    return v[:n].rstrip() + "…" if n and isinstance(v, str) and len(v) > n else v


def slim(row):
    r = {k: _cut(row[k], n) for k, n in ROW[LIB] if row.get(k) not in (None, "", [])}
    r.update({k: row[k] for k in ("中了", "在哪中的") if row.get(k)})
    return r


def finish(out, query=""):
    """插件交出去之前最后一道：别的库有没有、没搜到的记一笔、每条只留挑卡要看的。"""
    if not isinstance(out, dict) or "列出" not in out:
        return out
    ws = [w for w in words(query) if how(w) != "skip"]
    n = out.get("共找到", out.get("共找到片段", 0))
    miss = re.findall("「(.+?)」", str(out.get("没中的词") or "").split("在", 1)[0]) if n else ws
    other = [c for w in ws if not cards(w, LIB) for c in cards(w) if not c.startswith(LIB + ":")]
    other = sorted(dict.fromkeys(other), key=lambda c: c.startswith("图鉴:"))[:4]
    if other:
        out["别的库有"] = [f"{c} {zb()['卡名'].get(c, '')}".strip() for c in other]
    if miss and not os.environ.get("SOU_NOLOG"):
        try:
            with open(MISS, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M"), "库": LIB, "没中": {w: [c for c in cards(w) if not c.startswith(LIB + ":")][:3] for w in miss}, "整句": str(query)[:120], "搜到": n}, ensure_ascii=False) + "\n")
        except OSError:
            pass
    for k, v in out.items():
        if isinstance(v, list) and v and isinstance(v[0], dict) and (k in ("列出", "可配的脚本结构") or k.startswith("相关反例")):
            out[k] = [slim(x) for x in v]
        elif k == "放宽一个条件后":
            out[k] = [{**x, "列出": [slim(y) for y in x.get("列出", [])[:4]]} for x in v]
    if n:
        out["下一步"] = f"这里只有挑卡用的几样，选中后用 {GET[LIB]} 取全文再动手。" + (f"给用户看：https://lixiaoshu125-lgtm.github.io/{SITE[LIB]}/#卡号" if LIB in SITE else "")
    return out


def dump(out):
    """交给 AI 的文字：不排版、不缩进，省字。"""
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"))


def rank(items, ws, full_fn, short_fn=None):
    """返回 (命中的 [(条目, 中了的词)], 每个词各中几条)。short_fn 不给时单字也在全文找（不推荐）。"""
    use = [w for w in ws if how(w) != "skip"]
    per = Counter()
    rows = []
    also = {w: forms(w) for w in use}
    for e in items:
        f = full_fn(e).lower()
        s = (short_fn(e) if short_fn else f).lower()
        got = [w for w in use if hit(w, f, s) or is_card(w, e) or any(in_text(x, f) for x in also[w])]
        for w in got:
            per[w] += 1
        if got:
            rows.append((e, got))
    return rows, per


def pick(rows, ws):
    """全中的有就只要全中的；没有就要部分命中的（中得多的在前，同样多保持原顺序）。返回 (rows, 是否全中)。"""
    use = [w for w in ws if how(w) != "skip"]
    full = [r for r in rows if len(r[1]) == len(use)]
    if full:
        return full, True
    return sorted(rows, key=lambda r: -len(r[1])), False


def order(rows, tiers_fn, tie=None):
    """rows=[(条目, 中了的词)]；tiers_fn(条目) 返回从重要到次要的几段文字（如 [名字, 主要描述]），没列进去的字段算最后一档。
    每个词按它出现的最靠前那一档给分（第 1 档 3 分、第 2 档 2 分、其余 1 分）。tie(条目) 是同分时的次序（越小越前）。"""
    def sc(r):
        e, got = r
        ts = [str(t or "").lower() for t in tiers_fn(e)]
        total = 0
        for w in got:
            if how(w) == "single" or is_card(w, e):   # 单字本来就只在短字段里中；总表点名对应的卡当名字中的算
                total += 3
                continue
            total += next((3 - i for i, t in enumerate(ts[:2]) if w in t), 1)
        return total
    return sorted(rows, key=lambda r: (-len(r[1]), -sc(r), tie(r[0]) if tie else 0))


def flat(o):
    """把一张卡（字典 / 列表）摊平成「值 / 值 / 值」，不带字段名和网址，给 snip 摘字用。"""
    if isinstance(o, dict):
        return " / ".join(x for x in (flat(v) for v in o.values()) if x)
    if isinstance(o, list):
        return " / ".join(x for x in (flat(v) for v in o) if x)
    t = str(o if o is not None else "")
    return "" if t.startswith("http") or t in ("True", "False") else t


def snip(full, got, tiers):
    """词不在名字、主要描述里，只在别的字段里中时，摘出那一小段给人看「在哪中的」（前后各 14 个字）；都在前面几档里就返回空。"""
    f = str(full or "")
    fl = f.lower()
    ts = " ".join(str(t or "") for t in tiers).lower()
    out = []
    for w in got:
        if how(w) == "single" or w in ts:
            continue
        i = fl.find(w)
        if i < 0:
            continue
        a, b = max(0, i - 14), min(len(f), i + len(w) + 14)
        seg = re.sub(r'[{}\[\]"]|\\n', " ", f[a:b])
        out.append(("…" if a else "") + re.sub(r"\s+", " ", seg).strip() + ("…" if b < len(f) else ""))
    return "；".join(out[:2])


def notes(ws, per, all_hit, n_rows, n_scope, scope_desc=""):
    """拼「搜索说明」：单字怎么找的、哪些词没参与、哪些词没中、是不是部分命中。"""
    out = {}
    single = [w for w in ws if how(w) == "single"]
    skip = [w for w in ws if how(w) == "skip"]
    if single:
        out["单字怎么找的"] = f"「{'」「'.join(single)}」是单个字，只在名字、别名、标签里找（全文里单字容易乱中，如「光」中「光标」「曝光」）。要更准就换成两个字以上的词。"
    if skip:
        out["没参与搜索的词"] = f"「{'」「'.join(skip)}」太短（单个字母或数字），没参与搜索。"
    miss = [w for w in ws if how(w) != "skip" and not per.get(w)]
    if miss:
        out["没中的词"] = f"「{'」「'.join(miss)}」在{scope_desc or '这个库'}（{n_scope} 条）里一条都没中。"
    if n_rows and not all_hit and len([w for w in ws if how(w) != "skip"]) > 1:
        out["注意"] = "没有一条同时中全部词，下面是只中了一部分的，每条看「中了」。"
    return out


def nothing(ws, total):
    """没填词也没填筛选。"""
    return {"共找到": 0, "列出": [], "说明": f"没填搜索词，也没填筛选条件，所以不返回结果（库里共 {total} 条，不拿全库凑）。先用 list_facets 看有哪些分类，或填词再搜。"}


def none_found(ws, per, filt_desc, n_scope):
    msg = "没有命中，库里没有这个。"
    if filt_desc:
        msg = f"在筛选条件（{filt_desc}）留下的 {n_scope} 条里没有命中。"
    return msg


def check_filter(name, value, items, getter, mode="eq"):
    """筛选词在整个库里一条都对不上 → 返回提示（列出能填的词）；对得上返回 None。
    getter(e) 返回这个字段的值（字符串或列表）；mode=eq 整等，in 是包含。"""
    if value in (None, ""):
        return None
    vals = Counter()
    ok = 0
    for e in items:
        v = getter(e)
        vs = v if isinstance(v, list) else [v]
        vs = [str(x) for x in vs if x not in (None, "")]
        vals.update(vs)
        if any((x == str(value)) if mode == "eq" else (str(value) in x) for x in vs):
            ok += 1
    if ok:
        return None
    return {"筛选词不认": f"{name}={value}：这个库里没有这个叫法，一条都对不上（不是没有相关的，是词填错了）。",
            f"{name} 能填": [f"{k}（{n}）" for k, n in vals.most_common(60)]}


def total_line(total, shown):
    return f"共 {total} 条，这里给 {shown} 条" if total > shown else f"共 {total} 条，全部列出"
