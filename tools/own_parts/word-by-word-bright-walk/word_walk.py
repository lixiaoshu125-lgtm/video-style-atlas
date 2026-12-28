"""细体字逐词出、亮词从左走到右（最小可跑版）。只用 Pillow；装了 ffmpeg 就出 mp4，没装就出 PNG 序列。

用法：
  python word_walk.py                                          # 默认一句占位话，黑底，出 out.mp4
  python word_walk.py --text "Forged in one piece" --out a.mp4
  python word_walk.py --text "一体 成型 的 金属 机身"            # 中文：自己用空格分成几段，一段算一个「词」
  python word_walk.py --text "第一句话" --next "换 上来 的 第二句"   # 换字：旧字淡掉，新字从上方带模糊落下
  python word_walk.py --mode sweep                             # 整行先以暗灰出现，亮词再从左扫到右（Neon 看片的说法）
  python word_walk.py --bg 底图.png                             # 字压在一张底图上（产品微距），不给就是黑底
  python word_walk.py --sheet 五帧.jpg                          # 另存一张 5 帧拼图自查

画面（照 iPhone 17 Pro 发布片 4.73–6.7 秒等 9 处写的，1 条样本）：
  整句居中、细体；每 0.1 秒出一个词；刚出来的词最亮，后面的词出来时它变暗一档；全部出完后整句停在暗一档。
为什么不用 ffmpeg 的 drawtext：每个词宽度不一样，要自己量每个词的位置才能一个词一个颜色；Pillow 量字宽、逐词画最省事。
时间和亮度的数是起点：0.1 秒一个词是逐帧量的；亮和暗各是多少、渐变多长没量，是我们定的。
"""
import argparse, os, shutil, subprocess, sys
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter

FPS = 30
STEP = 0.10        # 每个词间隔（秒），参考片逐帧量的
FADE = 0.12        # 一个词从没有到最亮（秒），我们定的
DIM_AT = 0.18      # 一个词亮了多久以后开始变暗（秒），我们定的
DIM_LEN = 0.25     # 变暗用多久（秒），我们定的
BRIGHT, DIM = 255, 120   # 最亮、走过以后的灰度，我们定的
HOLD = 1.0         # 全部出完后停多久（秒）
SWAP_OUT, SWAP_IN, DROP, BLUR = 0.25, 0.35, 36, 10   # 换字：旧字淡出秒数、新字落下秒数、落多少像素、起始模糊半径


def clamp(x): return min(1.0, max(0.0, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3


def font(size, path=None):
    for p in [path, r"C:\Windows\Fonts\msyhl.ttc", r"C:\Windows\Fonts\segoeuil.ttf", "/System/Library/Fonts/PingFang.ttc", "DejaVuSans.ttf"]:
        if p and (os.path.exists(p) or not os.path.isabs(p)):
            try: return ImageFont.truetype(p, size)
            except OSError: pass
    return ImageFont.load_default()


def layout(words, f, W, y):
    """量每个词的宽度，整句居中，返回每个词的左上角 x。"""
    sp = f.getlength(" ")
    ws = [f.getlength(w) for w in words]
    total = sum(ws) + sp * (len(words) - 1)
    x, xs = (W - total) / 2, []
    for w in ws:
        xs.append(x); x += w + sp
    return xs, total


def word_level(i, t, mode):
    """第 i 个词在 t 秒的灰度（0 = 还没出）。"""
    t0 = i * STEP
    if mode == "sweep":                      # 整行先暗灰出现（0.3 秒淡入），亮词再扫过去
        base = DIM * ease(t / 0.3)
        lit = ease((t - 0.3 - t0) / FADE) * (1 - ease((t - 0.3 - t0 - DIM_AT) / DIM_LEN))
        return base + (BRIGHT - DIM) * lit * (1 if t > 0.3 else 0)
    a = ease((t - t0) / FADE)                # appear：逐词出
    d = ease((t - t0 - DIM_AT) / DIM_LEN)
    return a * (BRIGHT - (BRIGHT - DIM) * d)


def line_layer(words, f, W, H, y, t, mode):
    im = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    xs, _ = layout(words, f, W, y)
    for i, (w, x) in enumerate(zip(words, xs)):
        v = int(word_level(i, t, mode))
        if v > 0: dr.text((x, y), w, font=f, fill=v, anchor="lm")
    return im


def frame(t, a, f, bg):
    W, H = a.size
    y = int(H * a.y)
    w1 = a.text.split()
    t1 = len(w1) * STEP + FADE + DIM_AT + DIM_LEN + HOLD      # 第一句结束
    layer = line_layer(w1, f, W, H, y, min(t, t1), a.mode)
    if a.next and t > t1:
        u = t - t1
        layer = layer.point(lambda p, k=1 - ease(u / SWAP_OUT): int(p * k))          # 旧字淡掉
        w2 = a.next.split()
        k = eo(u / SWAP_IN)                                                           # 新字从上方落下，带模糊
        new = line_layer(w2, f, W, H, y - int(DROP * (1 - k)), max(0.0, u - 0.05), a.mode)
        if k < 1: new = new.filter(ImageFilter.GaussianBlur(BLUR * (1 - k)))
        layer = ImageChops.lighter(layer, new)
    out = bg.copy()
    white = Image.new("RGB", (W, H), (255, 255, 255))
    out.paste(white, (0, 0), layer)
    return out


def total_dur(a):
    d = len(a.text.split()) * STEP + FADE + DIM_AT + DIM_LEN + HOLD
    if a.next: d += len(a.next.split()) * STEP + FADE + DIM_AT + DIM_LEN + HOLD + 0.05
    return d + (0.3 if a.mode == "sweep" else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="Forged from a single block")
    ap.add_argument("--next", default="")
    ap.add_argument("--mode", choices=["appear", "sweep"], default="appear")
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--font-size", type=int, default=0, help="不写 = 画面高的 7%")
    ap.add_argument("--font", default="")
    ap.add_argument("--y", type=float, default=0.5, help="字的竖直位置（0 顶 1 底）")
    ap.add_argument("--bg", default="")
    ap.add_argument("--out", default="out.mp4")
    ap.add_argument("--sheet", default="")
    a = ap.parse_args()
    a.size = tuple(int(v) for v in a.size.lower().split("x"))
    W, H = a.size
    f = font(a.font_size or int(H * 0.07), a.font or None)
    bg = Image.open(a.bg).convert("RGB").resize((W, H)) if a.bg else Image.new("RGB", (W, H), (0, 0, 0))
    _, total = layout(a.text.split(), f, W, 0)
    if total > W * 0.92: print(f"提醒：这句字宽 {total:.0f} 像素，超过画面宽的 92%，会贴边，改小 --font-size 或拆成两句")
    dur = total_dur(a); n = int(round(dur * FPS))
    if a.sheet:
        ts = [dur * i / 4 * 0.999 for i in range(5)] if not a.next else [0.15, 0.35, 0.9, total_dur(argparse.Namespace(text=a.text, next="", mode=a.mode)) + 0.12, dur - 0.2]
        ims = [frame(t, a, f, bg).resize((W // 2, H // 2)) for t in ts]
        sh = Image.new("RGB", (W // 2, (H // 2) * 5)); [sh.paste(im, (0, i * (H // 2))) for i, im in enumerate(ims)]
        sh.save(a.sheet, quality=88); print("拼图", a.sheet, "时间点", [round(t, 2) for t in ts])
    if shutil.which("ffmpeg") and a.out.endswith(".mp4"):
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
        for i in range(n): ff.stdin.write(frame(i / FPS, a, f, bg).tobytes())
        ff.stdin.close(); ff.wait(); print(f"出了 {a.out}：{n} 帧，{dur:.2f} 秒，{W}x{H}")
    else:
        d = os.path.splitext(a.out)[0]; os.makedirs(d, exist_ok=True)
        for i in range(n): frame(i / FPS, a, f, bg).save(os.path.join(d, f"{i:04d}.png"))
        print(f"没找到 ffmpeg，出了 PNG 序列 {d}/（{n} 帧）")


if __name__ == "__main__":
    main()
