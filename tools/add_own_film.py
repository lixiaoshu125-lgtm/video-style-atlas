"""把一张「自家片里定下来的样子」的草稿并进库：python -I -X utf8 tools/add_own_film.py <草稿文件夹> [<草稿文件夹>…]   （2026-12-28 加）
草稿文件夹里要有 卡.json、风格.md、preview.mp4 或 preview.jpg（格式见本文件末尾的说明）。
做三件事：拷到 tools/own_films/<slug>/，在 tools/adapters/ownfilm.json、tools/tags.json、tools/used.json 里各加一条。卡号 ownfilm-<slug>，已有的卡号只更新不换号。
并之前先查公开仓库不能有的字（客户、公司、真人的名字；名单在本机私有仓库里，不在这），查到就不并那一张。跑完再跑 build_catalog.py。"""
import json, re, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BANF = Path.home() / "repos" / "jiqiren-jiqun" / "流程" / "资源库十轮_第7轮_考题" / "公开仓库不能有的字.txt"   # 名单本身不能公开，放在本机的私有仓库里（一行，用 | 隔开）
if not BANF.exists():
    sys.exit(f"没找到名单 {BANF}：没法查草稿里有没有不能公开的名字，先别并。")
BAN = BANF.read_text(encoding="utf-8").strip()
ad = ROOT / "tools" / "adapters" / "ownfilm.json"
A = json.loads(ad.read_text(encoding="utf-8")) if ad.exists() else {"source": "ownfilm", "styles": []}
tags = json.loads((ROOT / "tools" / "tags.json").read_text(encoding="utf-8"))
used = json.loads((ROOT / "tools" / "used.json").read_text(encoding="utf-8"))
for d in map(Path, sys.argv[1:]):
    c = json.loads((d / "卡.json").read_text(encoding="utf-8"))
    md = (d / "风格.md").read_text(encoding="utf-8")
    bad = re.findall(BAN, json.dumps(c, ensure_ascii=False) + md, flags=re.I)
    if bad:
        print("没并：", d.name, "里有公开仓库不能放的字", set(bad)); continue
    slug, sid = c["slug"], "ownfilm-" + c["slug"]
    dst = ROOT / "tools" / "own_films" / slug
    dst.mkdir(parents=True, exist_ok=True)
    pv = "preview.mp4" if (d / "preview.mp4").exists() else "preview.jpg"
    shutil.copy2(d / pv, dst / pv)
    (dst / "风格.md").write_text(md, encoding="utf-8")
    kind = "动效零件" if c["kind"].startswith("动效零件") else "画面风格"
    e = {"id": sid, "name_cn": c["name_cn"], "name_en": c["name_en"], "look_cn": c["look_cn"], "uses": c.get("uses", [])[:2], "method": c["method"], "pace": c["pace"],
         "can_avatar": False, "avatar_how_cn": "", "ad_tip_cn": c["ad_tip_cn"], "doc": f"ownfilm/{slug}/风格.md", "files": [f"ownfilm/{slug}/风格.md", f"ownfilm/{slug}/{pv}"],
         "preview": {"type": "video" if pv.endswith("mp4") else "image", "path": f"ownfilm/{slug}/{pv}", "start": 0},
         "upstream_url": f"https://github.com/lixiaoshu125-lgtm/video-style-atlas/tree/main/tools/own_films/{slug}",
         "preview_badge": "自家片的画面", "preview_note": c["preview_note"] + "。产品和名字都是虚构的。", "how_to_make": c["how_to_make"], "aka": c.get("也叫", []), **({"part": True} if kind == "动效零件" else {})}
    A["styles"] = [x for x in A["styles"] if x["id"] != sid] + [e]
    tags[sid] = {"kind": kind, "sub": c["sub"], "uses": c.get("uses", [])[:2]}
    used.setdefault(sid, {})["note"] = "自家用过：" + c["used"].lstrip("自家").strip().rstrip("。")
    print("并了：", sid, c["name_cn"])
A["styles"].sort(key=lambda x: x["id"])
ad.write_text(json.dumps(A, ensure_ascii=False, indent=1), encoding="utf-8")
(ROOT / "tools" / "tags.json").write_bytes(("{\r\n" + ",\r\n".join(f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in tags.items()) + "\r\n}\r\n").encode("utf-8"))  # 一张卡一行，和原来的写法一样
(ROOT / "tools" / "used.json").write_text(json.dumps(dict(sorted(used.items())), ensure_ascii=False, indent=1), encoding="utf-8")
