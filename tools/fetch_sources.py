"""按 sources.json 把开源风格库浅克隆到 sources/（已有就 git pull）。新电脑第一次用先跑这个。
用法：python -I -X utf8 tools/fetch_sources.py
"""
import json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
SRC.mkdir(exist_ok=True)
for s in json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))["sources"]:
    if not s.get("dir") or s.get("internal"):  # 公司内部站不是仓库，下面单独取
        continue
    d = SRC / s["dir"]
    if d.exists():
        print("更新", s["repo"])
        subprocess.run(["git", "-C", str(d), "pull", "--ff-only", "-q"])
    else:
        print("克隆", s["repo"])
        if s.get("sparse"):  # 大仓库只拉需要的目录
            subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", f"https://github.com/{s['repo']}.git", str(d)])
            subprocess.run(["git", "-C", str(d), "sparse-checkout", "set", *s["sparse"]])
        else:
            subprocess.run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{s['repo']}.git", str(d)])
import runpy
runpy.run_path(str(ROOT / "tools" / "internal_sources.py"), run_name="__main__")
print("好了。再跑 tools/make_previews.py opuscar（下演示片剪预览）和 tools/build_catalog.py。")
