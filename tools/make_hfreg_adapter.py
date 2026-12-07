"""把 HyperFrames 官方 registry 整理成 tools/adapters/hfreg.json。
输入：sources/_hf/all.json（registry 条目 + 官方预览地址，本脚本的上一步生成）和 sources/_hf/batch*_cn.json（子代理写的中文字段）。
用法：python -I -X utf8 tools/make_hfreg_adapter.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HF = ROOT / "sources" / "_hf"
USES = {"宣传广告", "产品发布", "品牌片", "数字人口播", "知识解说", "数据新闻", "社媒短片", "MV音乐",
        "游戏预告", "片头片尾", "艺术动画", "纪录叙事", "运镜参考"}


def main():
    raw = {x["name"]: x for x in json.loads((HF / "all.json").read_text(encoding="utf-8"))}
    cn = {}
    for f in sorted(HF.glob("batch*_cn.json")):
        for x in json.loads(f.read_text(encoding="utf-8")):
            cn[x["name"]] = x
    styles, missing = [], []
    for name, r in raw.items():
        c = cn.get(name)
        if not c:
            missing.append(name)
            continue
        kind = r["kind"]
        slug = r.get("family") or name
        base = f"hyperframes/registry/{kind}/{name}"
        s = {
            "id": f"hf-{slug}" if kind == "blocks" else f"hfpart-{slug}",
            "name_cn": c["name_cn"], "name_en": r.get("title") or name,
            "look_cn": c["look_cn"],
            "uses": [u for u in c.get("uses", []) if u in USES] or ["宣传广告"],
            "method": "代码渲染", "pace": c.get("pace") or "中",
            "can_avatar": bool(c.get("can_avatar")), "avatar_how_cn": c.get("avatar_how_cn") or "",
            "ad_tip_cn": c["ad_tip_cn"],
            "doc": r["html"], "files": [f"{base}/registry-item.json"],
            "preview": {"type": "none"},
            "preview_url": r.get("video") or "",
            "upstream_url": f"https://github.com/heygen-com/hyperframes/tree/main/registry/{kind}/{name}",
        }
        if kind == "components":
            s["part"] = True
        if len(r.get("variants") or []) > 1:
            s["variants"] = r["variants"]
            s["look_cn"] += f"（同系列共 {len(r['variants'])} 个变体）"
        styles.append(s)
    out = ROOT / "tools" / "adapters" / "hfreg.json"
    out.write_text(json.dumps({"source": "hfreg", "styles": styles}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(styles)} 条 → {out}；缺中文的 {len(missing)} 条：{missing[:10]}")


if __name__ == "__main__":
    main()
