"""试的新分法（2026-12-28，资源库十轮第 7 轮）：照「你要找什么 / 底是亮是暗 / 要讲的事」分，名字用大白话。
用法：python -I -X utf8 want_patch.py <图鉴的一份拷贝的根目录>
  给那份拷贝的 catalog.json 每张卡加三个字段（zhao 找什么、di 底色、shi 讲什么事），给 mcp/server.py 加三个筛选和 list_facets 里的三张表。
全是规则算的：zhao 由原来的类型 + 细分一对一改名再归成七大类；di 是预览封面的中位亮度（poster_luma.json，小于 70 算暗、大于 165 算亮）；shi 按卡上的字里有没有某些词。不改卡号、不改旧字段。
考赢了才并进仓库；没赢，这个文件留在 tools/归档/ 里，想再试照上面的用法在拷贝上跑。"""
import json, re, sys
from pathlib import Path
root = Path(sys.argv[1])
ZHAO = {
    ("画面风格", "真人出镜"): "整条片的样子 / 有人对着镜头讲",
    ("画面风格", "实拍写实"): "整条片的样子 / 像真的拍出来的",
    ("画面风格", "三维渲染"): "整条片的样子 / 三维做的产品和空间",
    ("画面风格", "界面演示"): "整条片的样子 / 软件界面当主角",
    ("画面风格", "排版大字"): "整条片的样子 / 满屏大字",
    ("画面风格", "图形动效"): "整条片的样子 / 图形图标动起来",
    ("画面风格", "数据图表"): "整条片的样子 / 图表和数字当主角",
    ("画面风格", "手绘插画"): "整条片的样子 / 画出来的（手绘、卡通）",
    ("画面风格", "复古质感"): "整条片的样子 / 老味道（胶片、像素、印刷）",
    ("画面风格", "抽象特效"): "整条片的样子 / 抽象的光、粒子、流体",
    ("动效零件", "文字动效"): "字怎么上屏 / 一句话、标题怎么出",
    ("动效零件", "字幕"): "字怎么上屏 / 跟着说话出的字幕",
    ("动效零件", "人名条标题条"): "字怎么上屏 / 人名条、角标",
    ("动效零件", "Logo演绎"): "字怎么上屏 / 片头片尾、落版",
    ("动效零件", "界面元素"): "界面上的小动作 / 点、弹、打字、窗口",
    ("动效零件", "数据图表"): "界面上的小动作 / 数字和图表长出来",
    ("动效零件", "标注高亮"): "画面上加点东西 / 圈出来、标重点",
    ("动效零件", "背景氛围"): "画面上加点东西 / 垫在后面的背景",
    ("动效零件", "镜头效果"): "画面上加点东西 / 晃、糊、闪这类效果",
    ("动效零件", "转场"): "两个画面怎么接 / 转场",
    ("运镜", "推拉变焦"): "镜头怎么动 / 推近、拉远",
    ("运镜", "摇移"): "镜头怎么动 / 左右上下扫过去",
    ("运镜", "环绕"): "镜头怎么动 / 绕着转",
    ("运镜", "跟拍"): "镜头怎么动 / 跟着走",
    ("运镜", "升降俯冲"): "镜头怎么动 / 升起来、俯下去",
    ("运镜", "固定与手持"): "镜头怎么动 / 不动，或者手拿着晃",
    ("运镜", "角度构图"): "镜头怎么动 / 从哪个角度拍",
    ("运镜", "叙事组合"): "镜头怎么动 / 几个动作连成一段",
    ("脚本结构", ""): "片子分几段 / 发布片的段落",
}
DARK = r"黑底|纯黑|近黑|深色|暗色|暗底|夜|黑色背景|深蓝|暗室|霓虹"
LIGHT = r"白底|浅色|米白|奶油|浅灰|暖白|纸底|亮底|明亮|白色背景|浅底|白天"
SHI = {
    "产品登场": r"登场|揭晓|亮相|揭示|reveal|hero",
    "讲一个数字": r"参数|规格|数字滚|计数|数字跳|大数字|count|stat|百分比",
    "一句话卖点": r"一句|卖点|标语|口号|statement|slogan|痛点",
    "演示怎么用": r"演示|操作|点击|上手|流程|demo|怎么用|教程",
    "前后对比": r"对比|前后|before|versus|并排",
    "开头抓人": r"开场|片头|开头|intro|hook|抓人",
    "收尾落版": r"收尾|结尾|落版|片尾|行动号召|cta|outro|lockup",
}
LUMA = json.loads((Path(__file__).resolve().parent / "poster_luma.json").read_text())
cat = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
for s in cat:
    s["zhao"] = ZHAO.get((s.get("kind"), s.get("sub") or ""), "")
    t = " ".join(str(s.get(k) or "") for k in ("name_cn", "look_cn", "ad_tip_cn", "name_en")).lower()
    d, l = re.search(DARK, t), re.search(LIGHT, t)
    v = LUMA.get(s["id"])   # 预览封面那一帧的中位亮度（0 黑 255 白），量出来的；没有封面的才按字判
    s["di"] = "" if s.get("kind") in ("运镜", "脚本结构") else ("暗底" if v < 70 else "亮底" if v > 165 else "不亮不暗") if v is not None else "暗底" if d and not l else "亮底" if l and not d else ""
    s["shi"] = [k for k, p in SHI.items() if re.search(p, t)]
(root / "catalog.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf-8")
p = root / "mcp" / "server.py"
c = p.read_text(encoding="utf-8")
def rep(a, b):
    global c
    assert c.count(a) == 1, a
    c = c.replace(a, b)
rep('"类型": s.get("kind"), "细分": s.get("sub"),', '"类型": s.get("kind"), "细分": s.get("sub"), "找什么": s.get("zhao"), "底色": s.get("di") or "没写", "讲什么事": s.get("shi") or [],')
rep('def search_styles(query="", use="", method="", can_avatar=None, source="", kind="", sub="", limit=20):\n    C = catalog()\n',
    'def search_styles(query="", use="", method="", can_avatar=None, source="", kind="", sub="", limit=20, zhao="", di="", shi=""):\n    C = catalog()\n'
    '    if zhao or di or shi:  # 新分法的三个筛选：先筛再照旧搜\n'
    '        C = [s for s in C if (not zhao or zhao in (s.get("zhao") or "")) and (not di or s.get("di") == di) and (not shi or shi in (s.get("shi") or []))]\n'
    '        if not C:\n'
    '            return {"共找到": 0, "列出": [], "没找到": "zhao / di / shi 这几个筛选叠在一起一条都没有；能填什么看 list_facets 里的「找什么」「底色」「讲什么事」。"}\n'
    '        if not (query or use or method or source or kind or sub or can_avatar is not None):\n'
    '            show = C[:max(1, min(int(limit or 20), 60))]\n'
    '            return {"共找到": len(C), "总数说明": f"共 {len(C)} 条，这里给 {len(show)} 条", "说明": "没填搜索词，下面是这几个筛选留下的，自家用过的排前面。", "列出": [brief(s) for s in sorted(show if len(C) <= 60 else C, key=lambda s: s.get("used_tag") != "自家用过")[:len(show)]]}\n')
rep('"按细分": Counter', '"找什么（zhao，填斜杠前面的大类或后面的小类都行）": Counter(s.get("zhao") for s in c if s.get("zhao")).most_common(),\n            "底色（di）": Counter(s.get("di") for s in c if s.get("di")).most_common(),\n            "讲什么事（shi）": Counter(x for s in c for x in s.get("shi") or []).most_common(),\n            "按细分": Counter')
rep('"limit": {"type": "integer", "default": 20}}}},', '"zhao": {"type": "string", "description": "你要找什么（大白话分法）：整条片的样子 / 字怎么上屏 / 界面上的小动作 / 画面上加点东西 / 两个画面怎么接 / 镜头怎么动 / 片子分几段；也可以填小类，如『像真的拍出来的』『满屏大字』『片头片尾、落版』，小类清单看 list_facets"},\n         "di": {"type": "string", "enum": ["亮底", "暗底", "不亮不暗"], "description": "画面大面积是亮的还是暗的（按预览封面那一帧量的；运镜和脚本结构没有）"},\n         "shi": {"type": "string", "enum": ["产品登场", "讲一个数字", "一句话卖点", "演示怎么用", "前后对比", "开头抓人", "收尾落版"], "description": "这一段要讲什么事"},\n         "limit": {"type": "integer", "default": 20}}}},')
p.write_text(c, encoding="utf-8")
from collections import Counter
print(Counter(s["zhao"].split(" / ")[0] for s in cat).most_common()); print(Counter(s["di"] for s in cat).most_common()); print(Counter(x for s in cat for x in s["shi"]).most_common())
