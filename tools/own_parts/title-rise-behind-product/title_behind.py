"""大字从产品背后升起、被产品挡住（最小可跑版）。只用 numpy + Pillow；装了 ffmpeg 就出 mp4，没装就出 PNG 序列。

用法：
  python title_behind.py                                  # 不给产品图：代码画一个圆角矩形当产品，出 out.mp4
  python title_behind.py --product 产品.png --word WARM    # 一张透明底产品 PNG（遮罩 = 它的透明通道）
  python title_behind.py --product 渲染帧文件夹 --word WARM # 透明底 PNG 序列（产品在转，遮罩逐帧跟着变）
  python title_behind.py --sheet 三帧.jpg                  # 另存一张 3 帧拼图，自己看一眼字是不是在产品后面

合成式子（每帧）：
  字层 = 把大字画在一张空的黑画布上
  结果 = max( 产品画面 , 字层 × (1 − 遮罩) × 字的透明度 )
遮罩 = 产品的透明通道（0 = 空，1 = 产品）。产品是硬边的刚体，所以一张图或渲染自带的透明通道就够，不用逐帧抠。

时间参数照 Heatstone 保温杯片第一镜（照原片整条做1/工作/render.py 的 shot1、精剪版v2/工作/cut_v2.py 的 shot1v），
按 1920×1080、30 帧/秒写；换分辨率时像素数按画面高等比缩。
"""
import argparse, os, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30
COPPER = ((255, 110, 30), (255, 200, 150))     # 字的上下渐变色（铜色），顶 → 底


def ease(t):   # 缓入缓出
    t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)


def eo(t):     # 缓出（先快后慢）
    t = min(1.0, max(0.0, t)); return 1 - (1 - t) ** 3


def lin(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def find_font(name):
    for p in (name, "C:/Windows/Fonts/" + name, "/Library/Fonts/Arial Black.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if p and os.path.exists(p):
            return p
    sys.exit(f"找不到字体 {name}，用 --font 给一个 ttf 路径")


def text_layer(word, font_path, cap_h, grad=COPPER, stretch=1.12):
    """返回 (rgb, alpha)：一块只装得下这个词的小图。cap_h = 大写字母的高度（像素）。"""
    f = ImageFont.truetype(font_path, int(cap_h / 0.716))       # 0.716 = Arial Black 大写字高 / 字号
    bb = f.getbbox(word); tw, th = bb[2] - bb[0] + 20, bb[3] - bb[1] + 20
    m = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(m).text((10 - bb[0], 10 - bb[1]), word, font=f, fill=255)
    if stretch != 1.0:
        m = m.resize((int(tw * stretch), th), Image.LANCZOS)     # 横向拉宽 12%
    a = np.asarray(m, np.float32) / 255
    t = np.linspace(0, 1, a.shape[0])[:, None, None]
    rgb = np.array(grad[0], np.float32) * (1 - t) + np.array(grad[1], np.float32) * t
    return np.broadcast_to(rgb, a.shape + (3,)).copy(), a


def put(canvas, layer, cx, cy):
    """把字贴到画布上，(cx, cy) 是字块中心。"""
    rgb, a = layer; H, W = canvas.shape[:2]; h, w = a.shape
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb:
        return canvas
    aa = a[ya - y0:yb - y0, xa - x0:xb - x0, None]
    canvas[ya:yb, xa:xb] = canvas[ya:yb, xa:xb] * (1 - aa) + rgb[ya - y0:yb - y0, xa - x0:xb - x0] * aa
    return canvas


def shift_y(img, dy):
    """整张图往下移 dy 像素（可以是小数，露出来的地方补 0）。"""
    def s(n):
        out = np.zeros_like(img)
        if n >= 0: out[n:] = img[:img.shape[0] - n] if n else img
        else: out[:n] = img[-n:]
        return out
    n = int(np.floor(dy)); f = dy - n
    return s(n) if f < 1e-4 else s(n) * (1 - f) + s(n + 1) * f


def load_rgba(path, W, H, scale_h):
    """读一张透明底 PNG → (压到黑底上的颜色, 遮罩)，都是整幅画布大小。
    图和画布一样大（渲染帧）就原样用；否则缩到 scale_h×画面高，左右居中、贴着画面上沿放（之后统一再对位）。"""
    im = Image.open(path).convert("RGBA")
    if im.size != (W, H):
        if abs(im.size[0] / im.size[1] - W / H) < 0.01:
            im = im.resize((W, H), Image.LANCZOS)
        else:
            k = scale_h * H / im.size[1]
            im = im.resize((max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k))), Image.LANCZOS)
            full = Image.new("RGBA", (W, H), (0, 0, 0, 0)); full.paste(im, ((W - im.size[0]) // 2, 0)); im = full
    x = np.asarray(im, np.float32); a = x[..., 3] / 255
    return x[..., :3] * a[..., None], a


def demo_product(W, H):
    """没给产品图时，画一个带高光的圆角矩形当产品。"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    w, h = int(0.30 * W), int(1.1 * H); x0 = (W - w) // 2
    d.rounded_rectangle((x0, 0, x0 + w, h), radius=int(0.06 * W), fill=(58, 60, 66, 255))
    d.rounded_rectangle((x0 + int(0.06 * w), int(0.02 * H), x0 + int(0.16 * w), h), radius=20, fill=(120, 124, 132, 255))
    d.rounded_rectangle((x0 + int(0.30 * w), int(0.20 * H), x0 + int(0.70 * w), int(0.36 * H)), radius=24, fill=(18, 18, 20, 255))
    x = np.asarray(im, np.float32); a = x[..., 3] / 255
    return x[..., :3] * a[..., None], a


def top_row(mask, thr=0.5):
    """遮罩里产品最高的那一行（只看画面中间一条）。"""
    W = mask.shape[1]; rows = np.where(mask[:, W // 2 - W // 10: W // 2 + W // 10].max(1) > thr)[0]
    return int(rows.min()) if len(rows) else 0


def main():
    ap = argparse.ArgumentParser(description="大字从产品背后升起、被产品挡住")
    ap.add_argument("--product", help="透明底产品 PNG，或一个装 PNG 序列的文件夹；不给就画一个圆角矩形")
    ap.add_argument("--word", default="WARM")
    ap.add_argument("--out", default="out.mp4", help="输出 mp4；没装 ffmpeg 时改存成同名文件夹里的 PNG 序列")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--seconds", type=float, default=3.0, help="总长；动作在前 2.3 秒做完，后面停住")
    ap.add_argument("--font", default="ariblk.ttf")
    ap.add_argument("--scale-h", type=float, default=0.86, help="单张产品图缩到画面高的几成（和画布同尺寸的图不缩）")
    ap.add_argument("--top", type=float, default=0.315, help="产品停稳后，顶边落在画面高的几成处")
    ap.add_argument("--sink", type=float, default=190, help="产品下沉多少像素（按 1080 高写）")
    ap.add_argument("--rise", type=float, default=90, help="字上升多少像素（按 1080 高写）")
    ap.add_argument("--text-y", type=float, default=0.23, help="字停稳后中心在画面高的几成处")
    ap.add_argument("--cap-h", type=float, default=0.19, help="大写字母高占画面高的几成")
    ap.add_argument("--sheet", help="另存一张 3 帧拼图（第 1.5 / 1.9 / 最后一帧），用来检查遮挡")
    a = ap.parse_args()
    W, H = (int(v) for v in a.size.lower().split("x")); k = H / 1080
    n = int(round(a.seconds * FPS))

    # 产品帧：一张图 / 一个序列 / 代码画的
    if not a.product:
        frames = None; still = demo_product(W, H)
    elif os.path.isdir(a.product):
        frames = sorted(os.path.join(a.product, f) for f in os.listdir(a.product) if f.lower().endswith(".png"))
        still = load_rgba(frames[-1], W, H, a.scale_h)
    else:
        frames = None; still = load_rgba(a.product, W, H, a.scale_h)
    # 对位：以「停稳那一帧」的产品顶边为准，算出整体要挪多少，保证最后落在 --top 的位置。
    # 三维渲染出来的产品和片里别的镜头的静图位置常常差几像素到几十像素，就靠这一步对齐（原代码里的 DY0）。
    dy0 = a.top * H - a.sink * k - top_row(still[1])

    layer = text_layer(a.word, find_font(a.font), int(a.cap_h * H))

    def frame(i):
        t = i / FPS
        rgb, m = load_rgba(frames[min(i, len(frames) - 1)], W, H, a.scale_h) if frames else still
        dy = dy0 + a.sink * k * ease(lin(t, 0.9, 2.0))           # 产品 0.9→2.0 秒下沉 190px，缓入缓出
        rgb, m = shift_y(rgb, dy), shift_y(m, dy)
        g = 0.18 + 0.82 * eo(lin(t, 0.0, 1.5))                   # 产品 0→1.5 秒由暗变亮
        rgb = rgb * (g ** 1.6)
        alpha = ease(lin(t, 1.3, 2.3))                           # 字的透明度 1.3→2.3 秒 0→1
        rise = (1 - eo(lin(t, 1.3, 2.3))) * a.rise * k           # 字 1.3→2.3 秒上升 90px，缓出
        text = put(np.zeros((H, W, 3), np.float32), layer, W / 2, a.text_y * H + rise)
        text = text * (1 - m[..., None]) * alpha                 # 产品挡住的地方不出字
        return np.clip(np.maximum(rgb, text), 0, 255).astype(np.uint8)

    if a.sheet:
        ids = [int(1.5 * FPS), int(1.9 * FPS), n - 1]
        Image.fromarray(np.concatenate([frame(i) for i in ids], 1)).resize((W, H // 3), Image.LANCZOS).save(a.sheet, quality=90)
        print("拼图", a.sheet, "帧", ids)
    ff = shutil.which("ffmpeg")
    if ff:
        p = subprocess.Popen([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                              "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", a.out], stdin=subprocess.PIPE)
        for i in range(n):
            p.stdin.write(frame(i).tobytes())
        p.stdin.close(); p.wait(); print("出片", a.out, n, "帧")
    else:
        d = os.path.splitext(a.out)[0]; os.makedirs(d, exist_ok=True)
        for i in range(n):
            Image.fromarray(frame(i)).save(os.path.join(d, f"{i:04d}.png"))
        print("没找到 ffmpeg，PNG 序列在", d)


if __name__ == "__main__":
    main()
