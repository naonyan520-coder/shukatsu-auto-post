"""就活カルーセル投稿の画像を作る（1080x1350、白背景＋ゆるい手描き風キャラ）。

使い方:
    python generator/make_carousel.py generator/posts/sample_es.json -o output/carousel/sample_es

台本（JSON）の書き方は generator/posts/sample_es.json を参照。
文字の中で *ここ* と囲んだ部分は赤字になる。改行は \\n。
"""
import argparse
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1350
INK = (58, 58, 58)
RED = (208, 52, 44)
BLUE = (45, 85, 166)
LIGHT_BLUE = (96, 150, 220)
GRAY_BOX = (239, 239, 239)
YELLOW = (232, 212, 77)
CREAM = (251, 245, 220)
PINK = (246, 182, 182)
WHITE = (255, 255, 255)

FONT_DIR = Path(__file__).parent / "fonts"
_font_cache = {}


def font(size, weight="Black"):
    key = (size, weight)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(str(FONT_DIR / f"MPLUSRounded1c-{weight}.ttf"), size)
    return _font_cache[key]


# ---------------------------------------------------------------- rich text
NO_LINE_START = set("、。，．」』）)！？!?ーっゃゅょぁぃぅぇぉッャュョ…・ 　")


def parse_rich(text):
    """'普通*赤字*普通' -> [(char, color), ...]（改行は '\n'）"""
    out, red = [], False
    for ch in text:
        if ch == "*":
            red = not red
            continue
        out.append((ch, RED if red else INK))
    return out


def layout_rich(text, f, max_w):
    lines, cur = [], []
    for ch, col in parse_rich(text):
        if ch == "\n":
            lines.append(cur)
            cur = []
            continue
        trial = "".join(c for c, _ in cur) + ch
        if cur and f.getlength(trial) > max_w and ch not in NO_LINE_START:
            lines.append(cur)
            cur = []
        cur.append((ch, col))
    lines.append(cur)
    return lines


def rich_size(text, f, max_w, gap):
    lines = layout_rich(text, f, max_w)
    w = max((f.getlength("".join(c for c, _ in ln)) for ln in lines), default=0)
    h = len(lines) * f.size + (len(lines) - 1) * gap
    return w, h


def draw_rich(d, x, y, text, f, max_w, gap, align="left", base=INK):
    """x は align=left なら左端、center なら中央。戻り値は描いた高さ。"""
    lines = layout_rich(text, f, max_w)
    for i, ln in enumerate(lines):
        s = "".join(c for c, _ in ln)
        lw = f.getlength(s)
        cx = x - lw / 2 if align == "center" else x
        cy = y + i * (f.size + gap)
        for ch, col in ln:
            d.text((cx, cy), ch, font=f, fill=col if col != INK else base)
            cx += f.getlength(ch)
    return len(lines) * f.size + (len(lines) - 1) * gap


# ---------------------------------------------------------------- 手描き風の線
def wobble_ellipse(cx, cy, rx, ry, rnd, n=64, amp=0.025):
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    pts = []
    for i in range(n + 3):  # 少し重ねて描き始めと終わりをずらす（手描き感）
        t = 2 * math.pi * i / n
        k = 1 + amp * (math.sin(2 * t + ph[0]) + 0.6 * math.sin(3 * t + ph[1]) + 0.4 * math.sin(5 * t + ph[2]))
        pts.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
    return pts


def wobble_line(pts, rnd, amp=1.5, steps=8):
    out = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        for i in range(steps):
            t = i / steps
            out.append((x1 + (x2 - x1) * t + rnd.uniform(-amp, amp), y1 + (y2 - y1) * t + rnd.uniform(-amp, amp)))
    out.append(pts[-1])
    return out


def arc_pts(cx, cy, rx, ry, a0, a1, n=20):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def stroke(d, pts, w, col=INK):
    d.line(pts, fill=col, width=w, joint="curve")
    r = w / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def drop(d, x, y, s, col=LIGHT_BLUE):
    """しずく（涙・汗）"""
    d.polygon([(x, y - 1.6 * s), (x - 0.85 * s, y), (x + 0.85 * s, y)], fill=col)
    d.ellipse((x - s, y - 0.6 * s, x + s, y + 1.2 * s), fill=col)


# ---------------------------------------------------------------- キャラクター
def draw_chara(img, cx, cy, R, mood="normal", seed=1):
    """頭の中心 (cx, cy)、頭の半径 R。オリジナルのゆるい就活生キャラ。"""
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img)
    lw = max(4, int(R * 0.07))

    # 体（青いスーツ）
    body = [(-0.95, 0.75), (-1.15, 1.75), (1.15, 1.75), (0.95, 0.75)]
    body = [(cx + x * R, cy + y * R) for x, y in body]
    d.polygon(body, fill=BLUE)
    stroke(d, wobble_line(body, rnd, amp=lw * 0.25), lw)
    # シャツの襟
    shirt = [(cx - 0.32 * R, cy + 0.78 * R), (cx, cy + 1.25 * R), (cx + 0.32 * R, cy + 0.78 * R)]
    d.polygon(shirt, fill=WHITE)
    stroke(d, wobble_line(shirt, rnd, amp=lw * 0.2), int(lw * 0.8))

    # 手を振る（wave）
    if mood in ("wave", "idea"):
        hx, hy = cx + 1.35 * R, cy + 0.25 * R
        stroke(d, wobble_line([(cx + 0.95 * R, cy + 0.95 * R), (hx, hy + 0.15 * R)], rnd, amp=lw * 0.2), int(lw * 1.6), BLUE)
        d.ellipse((hx - 0.2 * R, hy - 0.2 * R, hx + 0.2 * R, hy + 0.2 * R), fill=WHITE)
        stroke(d, wobble_ellipse(hx, hy, 0.2 * R, 0.2 * R, rnd, n=24), int(lw * 0.8))

    # 頭
    head = wobble_ellipse(cx, cy, R, R * 0.95, rnd)
    d.polygon(head, fill=WHITE)
    stroke(d, head, lw)
    # アホ毛と前髪
    stroke(d, wobble_line(arc_pts(cx + 0.18 * R, cy - 1.12 * R, 0.2 * R, 0.2 * R, 160, 400, 14), rnd, amp=0.5, steps=1), lw)
    for i in range(3):
        x0 = cx - 0.55 * R + i * 0.2 * R
        stroke(d, [(x0, cy - 0.7 * R), (x0 + 0.08 * R, cy - 0.5 * R)], int(lw * 0.8))

    ex, ey, es = 0.36 * R, 0.08 * R, 0.075 * R
    fw = int(lw * 0.85)
    if mood in ("happy", "wave", "idea"):
        for sx in (-1, 1):
            stroke(d, arc_pts(cx + sx * ex, cy + ey + 0.04 * R, 0.12 * R, 0.1 * R, 200, 340, 10), fw)
        mouth = arc_pts(cx, cy + 0.38 * R, 0.18 * R, 0.16 * R, 0, 180, 14)
        d.polygon(mouth + [(cx + 0.18 * R, cy + 0.38 * R)], fill=(214, 92, 92))
        stroke(d, mouth + [mouth[0]], fw)
        for sx in (-1, 1):
            px = cx + sx * 0.62 * R
            d.ellipse((px - 0.14 * R, cy + 0.25 * R, px + 0.14 * R, cy + 0.4 * R), fill=PINK)
    elif mood == "sad":
        for sx in (-1, 1):
            stroke(d, arc_pts(cx + sx * ex, cy + ey, 0.12 * R, 0.09 * R, 20, 160, 10), fw)
            stroke(d, [(cx + sx * 0.2 * R, cy - 0.2 * R), (cx + sx * 0.5 * R, cy - 0.3 * R)], fw)
        stroke(d, wobble_line([(cx - 0.12 * R, cy + 0.45 * R), (cx + 0.12 * R, cy + 0.45 * R)], rnd, amp=lw * 0.4), fw)
        drop(d, cx + 0.42 * R, cy + 0.35 * R, 0.1 * R)
    elif mood == "worry":
        for sx in (-1, 1):
            d.ellipse((cx + sx * ex - es, cy + ey - es, cx + sx * ex + es, cy + ey + es), fill=INK)
            stroke(d, [(cx + sx * 0.2 * R, cy - 0.18 * R), (cx + sx * 0.5 * R, cy - 0.28 * R)], fw)
        wav = [(cx - 0.2 * R + 0.4 * R * i / 12, cy + 0.42 * R + 0.04 * R * math.sin(i * 1.3)) for i in range(13)]
        stroke(d, wav, fw)
        drop(d, cx + 0.95 * R, cy - 0.2 * R, 0.13 * R)
    elif mood == "shock":
        for sx in (-1, 1):
            stroke(d, wobble_ellipse(cx + sx * ex, cy + ey, 0.1 * R, 0.1 * R, rnd, n=16), fw)
        stroke(d, wobble_ellipse(cx, cy + 0.42 * R, 0.07 * R, 0.09 * R, rnd, n=16), fw)
        for i in range(3):
            x0 = cx - 0.3 * R + i * 0.2 * R
            stroke(d, [(x0, cy - 0.45 * R), (x0, cy - 0.25 * R)], fw, LIGHT_BLUE)
    else:  # normal
        for sx in (-1, 1):
            d.ellipse((cx + sx * ex - es, cy + ey - es, cx + sx * ex + es, cy + ey + es), fill=INK)
        stroke(d, arc_pts(cx, cy + 0.3 * R, 0.13 * R, 0.1 * R, 20, 160, 10), fw)

    if mood == "idea":  # ひらめき「！」
        bx, by = cx + 0.95 * R, cy - 1.0 * R
        stroke(d, wobble_ellipse(bx, by, 0.28 * R, 0.28 * R, rnd, n=24), fw)
        f = font(int(0.4 * R))
        d.text((bx, by), "!", font=f, fill=RED, anchor="mm")


# ---------------------------------------------------------------- 吹き出し
def bubble(d, box, tail=None, lw=5, fill=WHITE):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=28, fill=fill, outline=INK, width=lw)
    if tail == "left":
        my = (y0 + y1) / 2
        pts = [(x0 + 2, my - 18), (x0 - 26, my), (x0 + 2, my + 18)]
    elif tail == "right":
        my = (y0 + y1) / 2
        pts = [(x1 - 2, my - 18), (x1 + 26, my), (x1 - 2, my + 18)]
    else:
        return
    d.polygon(pts, fill=fill)
    d.line(pts, fill=INK, width=lw, joint="curve")


def thought(d, box, lw=5):
    x0, y0, x1, y1 = box
    d.ellipse(box, fill=WHITE, outline=INK, width=lw)
    for i, r in enumerate((16, 11)):
        cx, cy = x0 + 40 - i * 34, y1 + 10 + i * 26
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WHITE, outline=INK, width=lw - 1)


# ---------------------------------------------------------------- イラスト
def paste_art(img, art, cx, cy, max_w, max_h):
    """art: 画像パス、または "placeholder:説明"（まだ絵がない場所の目印）。(cx, cy) は中心。"""
    d = ImageDraw.Draw(img)
    if art.startswith("placeholder:"):
        w, h = max_w, max_h
        box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        d.rounded_rectangle(box, radius=30, fill=(248, 248, 248), outline=(190, 190, 190), width=4)
        d.text((cx, cy), "ここに絵：\n" + art.split(":", 1)[1], font=font(36, "ExtraBold"),
               fill=(150, 150, 150), anchor="mm", align="center")
        return
    im = Image.open(Path(__file__).parent.parent / art).convert("RGBA")
    k = min(max_w / im.width, max_h / im.height)
    im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    img.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


# ---------------------------------------------------------------- スライド
def slide_cover(s, seed):
    img = Image.new("RGB", (W, H), tuple(s.get("bg", (214, 198, 224))))
    d = ImageDraw.Draw(img)
    m = 56
    d.rounded_rectangle((m, m, W - m, H - m), radius=80, fill=WHITE)
    # 上の小さいラベル
    if s.get("label"):
        f = font(40, "ExtraBold")
        tw = f.getlength(s["label"])
        d.rounded_rectangle((120, 130, 120 + tw + 60, 196), radius=33, fill=INK)
        d.text((150, 163), s["label"], font=f, fill=WHITE, anchor="lm")
    # タイトル（行ごとにサイズ指定）
    rows = s["lines"]
    total = sum(r["size"] for r in rows) + 20 * (len(rows) - 1)
    area = 640 if s.get("art") else 700
    y = 240 + (area - total) / 2
    for r in rows:
        draw_rich(d, 120, y, r["t"], font(r["size"]), 860, 0)
        y += r["size"] + 20
    if s.get("sub"):
        f = font(46, "ExtraBold")
        d.text((120, 1060), s["sub"], font=f, fill=INK)
        d.line((120, 1125, 120 + f.getlength(s["sub"]), 1125), fill=YELLOW, width=12)
    if s.get("art"):
        paste_art(img, s["art"], 800, 1080, 360, 330)
    else:
        draw_chara(img, 850, 1020, 95, s.get("mood", "worry"), seed)
    return img


def slide_talk(s, seed):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    f = font(78)
    tw = f.getlength(s["title"])
    d.text((W / 2, 150), s["title"], font=f, fill=INK, anchor="mm")
    d.line((W / 2 - tw / 2, 215, W / 2 + tw / 2, 215), fill=BLUE, width=10)
    draw_chara(img, 230, 470, 110, s.get("mood", "sad"), seed)
    fb = font(52, "ExtraBold")
    y = 290
    for i, t in enumerate(s["bubbles"]):
        bw, bh = rich_size(t, fb, 500, 14)
        x0 = 440 + (i % 2) * 40
        bubble(d, (x0, y, x0 + bw + 70, y + bh + 60), tail="left")
        draw_rich(d, x0 + 35, y + 30, t, fb, 500, 14)
        y += bh + 100
    draw_rich(d, 100, max(y + 40, 820), s["text"], font(64), 880, 22)
    return img


def slide_point(s, seed):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    fh, fb, fn = font(76), font(58), font(38, "ExtraBold")
    _, hh = rich_size(s["heading"], fh, 860, 16)
    _, bh = rich_size(s["box"], fb, 820, 20)
    nh = rich_size(s["note"], fn, 820, 10)[1] + 30 if s.get("note") else 0
    R = 120
    block = 110 + (hh + 80) + 40 + int(R * 2.75) + 40 + (bh + nh + 100)
    y = (H - block) / 2
    d.text((W / 2, y + 45), s["no"], font=font(92), fill=INK, anchor="mm")
    y += 110
    d.rectangle((70, y, W - 70, y + hh + 80), fill=GRAY_BOX)
    draw_rich(d, W / 2, y + 40, s["heading"], fh, 860, 16, align="center")
    y += hh + 80 + 40
    draw_chara(img, W / 2, y + R * 1.05, R, s.get("mood", "worry"), seed)
    y += int(R * 2.75) + 40
    d.rounded_rectangle((70, y, W - 70, y + bh + nh + 100), radius=36, fill=WHITE, outline=YELLOW, width=8)
    draw_rich(d, W / 2, y + 50, s["box"], fb, 820, 20, align="center")
    if s.get("note"):
        draw_rich(d, W / 2, y + 50 + bh + 30, s["note"], fn, 820, 10, align="center")
    return img


def slide_check(s, seed):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    rnd = random.Random(seed)
    f = font(80)
    d.text((W / 2, 150), s["title"], font=f, fill=INK, anchor="mm")
    tw = f.getlength(s["title"])
    d.line((W / 2 - tw / 2, 215, W / 2 + tw / 2, 215), fill=BLUE, width=10)
    fi = font(54)
    y = 310
    for t in s["items"]:
        d.rounded_rectangle((110, y, 170, y + 60), radius=10, outline=INK, width=6)
        stroke(d, wobble_line([(120, y + 28), (140, y + 52), (185, y - 8)], rnd, amp=1, steps=4), 9, RED)
        h = draw_rich(d, 210, y + 2, t, fi, 760, 12)
        y += max(h, 60) + 55
    d.rectangle((0, y + 20, W, y + 170), fill=CREAM)
    draw_rich(d, W / 2, y + 60, s["footer"], font(56), 900, 12, align="center")
    draw_chara(img, 860, min(y + 400, 1140), 85, "idea", seed)
    return img


def slide_cta(s, seed):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    draw_rich(d, W / 2, 110, s["lead"], font(58, "ExtraBold"), 950, 10, align="center")
    # 本人写真（未設定なら枠だけ）
    cx, cy, r = W / 2, 400, 170
    if s.get("art"):
        paste_art(img, s["art"], cx, cy, 2 * r + 80, 2 * r + 40)
    elif s.get("photo"):
        ph = Image.open(s["photo"]).convert("RGB")
        side = int(min(ph.size) * s.get("photo_zoom", 0.8))  # 中央を大きめに切り出す
        top = int(ph.height * s.get("photo_top", 0.06))
        ph = ph.crop(((ph.width - side) // 2, top, (ph.width + side) // 2, top + side)).resize((2 * r, 2 * r), Image.LANCZOS)
        mask = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 2 * r, 2 * r), fill=255)
        img.paste(ph, (int(cx - r), int(cy - r)), mask)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=INK, width=6)
    else:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=GRAY_BOX, outline=INK, width=6)
        d.text((cx, cy), "ここに\n本人の写真", font=font(40, "ExtraBold"), fill=(150, 150, 150), anchor="mm", align="center")
    if s.get("name"):
        d.text((cx, cy + r + 50), s["name"], font=font(44, "ExtraBold"), fill=INK, anchor="mm")
    y = cy + r + 110
    d.rectangle((0, y, W, y + 250), fill=CREAM)
    draw_rich(d, W / 2, y + 45, s["main"], font(70), 950, 20, align="center")
    y += 300
    fd = font(60)
    tw = fd.getlength(s["dm"].replace("*", ""))
    bubble(d, (W / 2 - tw / 2 - 50, y, W / 2 + tw / 2 + 50, y + 120))
    draw_rich(d, W / 2, y + 28, s["dm"], fd, 950, 0, align="center")
    if s.get("sub"):
        draw_rich(d, W / 2, y + 160, s["sub"], font(38, "ExtraBold"), 950, 10, align="center")
    if not s.get("art"):
        draw_chara(img, 140, 1220, 60, "wave", seed)
    return img


def slide_story(s, seed):
    """体験談の1ページ：見出し（任意）→ 文章の段落 → 下に絵"""
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    y = 120
    if s.get("head"):
        f = font(56, "ExtraBold")
        d.text((90, y), s["head"], font=f, fill=BLUE)
        y += 110
    fs = font(s.get("size", 64))
    for para in s["paras"]:
        if isinstance(para, dict) and para.get("band"):  # 帯（強調の段落）
            _, ph = rich_size(para["t"], fs, 900, 20)
            d.rectangle((0, y - 30, W, y + ph + 30), fill=CREAM)
            draw_rich(d, 90, y, para["t"], fs, 900, 20)
            y += ph + 90
        else:
            y += draw_rich(d, 90, y, para, fs, 900, 20) + 60
    if s.get("art"):
        top = max(y, 760)
        paste_art(img, s["art"], W / 2, (top + H - 60) / 2, 560, H - 60 - top)
    return img


SLIDES = {"story": slide_story, "cover": slide_cover, "talk": slide_talk, "point": slide_point, "check": slide_check, "cta": slide_cta}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("post")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--photo", help="最後の1枚の丸枠に入れる画像（本人写真やアイコン）")
    args = ap.parse_args()
    post = json.loads(Path(args.post).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, s in enumerate(post["slides"], 1):
        if s["type"] == "cta" and args.photo:
            s["photo"] = args.photo
            s.setdefault("photo_zoom", 1.0)
            s.setdefault("photo_top", 0.0)
        img = SLIDES[s["type"]](s, seed=i)
        p = out / f"{i:02d}.jpg"
        img.save(p, quality=92)
        paths.append(p)
    # 確認用の一覧画像
    cols = 4
    rows = math.ceil(len(paths) / cols)
    tw, th = 360, 450
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 20, rows * th + (rows + 1) * 20), (30, 30, 30))
    for i, p in enumerate(paths):
        im = Image.open(p).resize((tw, th))
        sheet.paste(im, (20 + (i % cols) * (tw + 20), 20 + (i // cols) * (th + 20)))
    sheet.save(out / "overview.jpg", quality=88)
    print(f"{len(paths)} slides -> {out}")


if __name__ == "__main__":
    main()
