"""命令行查视频风格图鉴（输出 JSON，和插件同一套搜法；插件看不到新卡或不可用时用）。
  python -I -X utf8 tools/search.py 黑底 硬件 发布片            关键词，空格分开
  python -I -X utf8 tools/search.py 大字 --kind 动效零件 --sub 文字动效   加筛选：--kind --sub --use --method --source --limit
  python -I -X utf8 tools/search.py --get own-title-rise-behind-product    取一张卡全文（含风格文档原文）
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp"))
import server  # noqa: E402  插件本体：search_styles / get_style（它已把输出设成 UTF-8）
a = sys.argv[1:]
if a[:1] == ["--get"] and len(a) > 1:
    print(json.dumps(server.get_style(a[1]), ensure_ascii=False, indent=1)); sys.exit()
kw, words, i = {}, [], 0
while i < len(a):
    if a[i].startswith("--") and a[i][2:] in ("kind", "sub", "use", "method", "source", "limit") and i + 1 < len(a):
        kw[a[i][2:]] = a[i + 1]; i += 2
    else:
        words.append(a[i]); i += 1
if not words and not kw:
    print(__doc__); sys.exit()
print(json.dumps(server.search_styles(query=" ".join(words), **kw), ensure_ascii=False, indent=1))
