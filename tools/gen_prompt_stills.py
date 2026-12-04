"""给没有示例视频的视频模型提示词卡，各生一张同风格示意图（Runware 上的 Seedream 5.5，每张约几美分）。
用法：python -I -X utf8 tools/gen_prompt_stills.py [卡号 ...] [--all]
任务体在 sources/_gen/jobs/<id>.json（prompt、aspect_ratio），图存 sources/_gen/<id>.jpg，花费记进 sources/_gen/cost.jsonl。
密钥读用户环境变量 RUNWARE_API_KEY，不打印。
"""
import json, os, sys, time, uuid, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "sources" / "_gen"
MODEL = "bytedance:seedream@5.5"
SIZES = {"9:16": (1152, 2048), "16:9": (2048, 1152), "1:1": (1600, 1600)}


def key():
    k = os.environ.get("RUNWARE_API_KEY")
    if not k:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
            k = winreg.QueryValueEx(h, "RUNWARE_API_KEY")[0]
    return k


def call(tasks):
    req = urllib.request.Request("https://api.runware.ai/v1", data=json.dumps(tasks).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:400])


def one(sid):
    out = GEN / f"{sid}.jpg"
    if out.exists():
        return sid, "已有", 0
    body = json.loads((GEN / "jobs" / f"{sid}.json").read_text(encoding="utf-8"))
    w, h = SIZES.get(body.get("aspect_ratio"), SIZES["16:9"])
    task = {"taskType": "imageInference", "taskUUID": str(uuid.uuid4()), "model": MODEL,
            "positivePrompt": body["prompt"][:2900], "width": w, "height": h, "numberResults": 1,
            "outputType": "URL", "outputFormat": "JPG", "includeCost": True}
    res = None
    for attempt in range(2):
        try:
            res = call([task])
            break
        except RuntimeError as e:
            if attempt:
                return sid, f"失败 {e}", 0
            time.sleep(3)
    d = (res.get("data") or [{}])[0]
    if res.get("errors") or not d.get("imageURL"):
        return sid, f"失败 {str(res.get('errors'))[:300]}", 0
    urllib.request.urlretrieve(d["imageURL"], out)
    cost = d.get("cost") or 0
    with open(GEN / "cost.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "id": sid, "model": MODEL, "cost": cost,
                            "size": [w, h]}) + "\n")
    return sid, "好了", cost


def main():
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--all" in sys.argv:
        ids = sorted(p.stem for p in (GEN / "jobs").glob("*.json"))
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, ids))
    total = 0
    for sid, msg, cost in res:
        total += cost
        if msg != "好了":
            print(sid, msg)
    print(f"{sum(1 for r in res if r[1] == '好了')} 张新生成，花 {total:.3f} 美元；{sum(1 for r in res if r[1].startswith('失败'))} 张失败")


if __name__ == "__main__":
    main()
