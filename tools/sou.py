"""搜索词怎么配、搜不到怎么说（七个资源库共用这一份做法，每个库各拷一份 tools/sou.py，改了要同步）。2026-12-22 加。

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
import re
from collections import Counter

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


def rank(items, ws, full_fn, short_fn=None):
    """返回 (命中的 [(条目, 中了的词)], 每个词各中几条)。short_fn 不给时单字也在全文找（不推荐）。"""
    use = [w for w in ws if how(w) != "skip"]
    per = Counter()
    rows = []
    for e in items:
        f = full_fn(e).lower()
        s = (short_fn(e) if short_fn else f).lower()
        got = [w for w in use if hit(w, f, s)]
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
            if how(w) == "single":   # 单字本来就只在短字段里中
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
