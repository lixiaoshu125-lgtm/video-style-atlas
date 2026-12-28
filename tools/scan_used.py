"""每张卡「自家用过没有」从哪来：python -I -X utf8 tools/scan_used.py   （2026-12-28 加）
读本机做片仓库（私有）的两样东西，只把数写进 tools/used.json（进本仓库、公开），片名和用户的话不写：
  1. jiqiren-jiqun/流程/数据/卡战绩.csv：哪张卡用在几条片几镜、用户看过几镜、那几镜被点过没有（核过的）。
  2. jiqiren-jiqun/做片/ 里提到这个卡号几处（只说明记录里写过，没核是不是真用上了）。
没有那个仓库的电脑上不用跑，used.json 照旧能用。跑完再跑 build_catalog.py。"""
import csv, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
JQ = Path.home() / "repos" / "jiqiren-jiqun"
ids = [s["id"] for s in json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))]
out = {}
for r in csv.DictReader(open(JQ / "流程" / "数据" / "卡战绩.csv", encoding="utf-8-sig")):
    if r["卡号"] in ids and int(r["用在几条片"] or 0):
        out[r["卡号"]] = {"films": int(r["用在几条片"]), "shots": int(r["用过几镜"]), "seen": int(r["他看过的镜"] or 0),
                        "flagged": int(r["被点的镜"] or 0), "about_it": int(r["有关_是"] or 0) + int(r["有关_沾边"] or 0)}
(ROOT / "tools" / "_ids.tmp").write_text("\n".join(ids), encoding="utf-8")
g = subprocess.run(["git", "-C", str(JQ), "grep", "-ohwF", "-f", str(ROOT / "tools" / "_ids.tmp"), "--", "做片"], capture_output=True, text=True, encoding="utf-8").stdout.split()
(ROOT / "tools" / "_ids.tmp").unlink()
for i in set(g):
    out.setdefault(i, {})["mentions"] = g.count(i)
old = json.loads((ROOT / "tools" / "used.json").read_text(encoding="utf-8")) if (ROOT / "tools" / "used.json").exists() else {}
for i, v in old.items():   # 手写的那一句（note）留着
    if v.get("note"):
        out.setdefault(i, {})["note"] = v["note"]
(ROOT / "tools" / "used.json").write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False, indent=1), encoding="utf-8")
print(len(out), "张卡有记录；核过用上的", sum(1 for v in out.values() if v.get("films")))
