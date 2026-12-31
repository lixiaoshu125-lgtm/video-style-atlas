"""把看板打包成可以直接传 Vercel 的静态网站（公开版）。
用法：python -I -X utf8 tools/pack_site.py
产出：dist/video-style-atlas-site/（index.html 在根目录）和 dist/video-style-atlas-site.zip。dist/ 不进仓库。

公开版和本机版的区别：
- 不带 sources/（来源仓库原文）：Opuscar 文档是 CC BY-NC、不允许再分发，所以详情里「展开风格文档原文」和本地文件路径都隐藏，只留去原作的链接。
- 只带目录里用到的预览；Opuscar「像素小人录屏」那支（有 Anthropic 的 Clawd 形象）不带。
"""
import json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
OUT = ROOT / "dist" / "video-style-atlas-site"
NEVER = {"opuscar-living-screencast"}  # 预览里有第三方角色，公开版不带

README = """# 视频风格图鉴（网页版）

纯静态网站，没有后端、不用构建。

## 传到 Vercel
- 网页上：Vercel 后台 → Add New → Project → 把这个文件夹（解压后的 video-style-atlas-site）拖进去 → Framework 选 Other，Build Command 和 Output Directory 都留空 → Deploy。
- 命令行：在这个文件夹里运行 `npx vercel --prod`，问到设置时都用默认。

## 注意
- 部署后的网址默认谁都能打开。里面有公司内部资料整理的卡片（来源写着「公司内部」的那些），只想给团队看就在 Vercel 项目 Settings → Deployment Protection 里打开访问保护。
- 这是只读的公开版：卡片详情里不带来源仓库的原文（许可不允许再分发），点「在 GitHub 上看原作」去原作看。
- 要更新内容：在 video-style-atlas 仓库里改完后运行 `python -I -X utf8 tools/pack_site.py` 重新打包，再部署一次。
"""


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "media").mkdir(parents=True)
    cat = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))

    # 目录：去掉 NEVER 的预览
    js = (SITE / "catalog.js").read_text(encoding="utf-8")
    lite, end = json.JSONDecoder().raw_decode(js, js.index("[", js.index("=")))
    rest = js[end:].lstrip(";\n")  # window.REDIRECT：旧卡号转主卡
    used = set()
    for s in lite:
        if s["id"] in NEVER:
            s["media"] = {}
        for v in [*(s.get("media") or {}).values(), *(x for m in s.get("merged") or [] for x in (m.get("media") or {}).values())]:
            used.add(v)
    (OUT / "catalog.js").write_text("window.CATALOG = " + json.dumps(lite, ensure_ascii=False) + ";\n" + rest, encoding="utf-8")

    missing = 0
    for rel in sorted(used):
        src = SITE / rel
        if src.exists():
            shutil.copy2(src, OUT / rel)
        else:
            missing += 1
            print("预览文件不在：", rel)

    html = (SITE / "index.html").read_text(encoding="utf-8")
    html = html.replace('<script src="catalog.js"></script>',
                        '<script>window.ATLAS_PUBLIC = true;</script>\n<script src="catalog.js"></script>', 1)
    assert "ATLAS_PUBLIC = true" in html
    (OUT / "index.html").write_text(html, encoding="utf-8")
    (OUT / "vercel.json").write_text(json.dumps({
        "headers": [{"source": "/media/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=604800"}]}]
    }, indent=1), encoding="utf-8")
    (OUT / "README-部署.md").write_text(README, encoding="utf-8")

    z = shutil.make_archive(str(OUT), "zip", OUT.parent, OUT.name)
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"{len(lite)} 张卡，{len(used)} 个预览文件（缺 {missing}），共 {size / 1e6:.1f} MB → {OUT}")
    print(f"压缩包 {Path(z).stat().st_size / 1e6:.1f} MB → {z}")


if __name__ == "__main__":
    main()
