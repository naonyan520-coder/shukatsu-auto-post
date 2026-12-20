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
    lines, cur, para = [], [], []
    def end_para():
        # 段落の最後の行が1〜3文字だけ（「か」「ます」など）にならないよう、前の行から文字を回す
        if len(para) >= 2 and 0 < len(para[-1]) <= 3 and len(para[-2]) > 8:
            n = 4 - len(para[-1])
            para[-1][:0] = para[-2][-n:]
            del para[-2][-n:]
        lines.extend(para)
        para.clear()
    for ch, col in parse_rich(text):
        if ch == "\n":
            para.append(cur)
            end_para()
            cur = []
            continue
        trial = "".join(c for c, _ in cur) + ch
        if cur and f.getlength(trial) > max_w and ch not in NO_LINE_START:
            para.append(cur)
            cur = []
        cur.append((ch, col))
    para.append(cur)
    end_para()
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
def wobble_line(pts, rnd, amp=1.5, steps=8):
    out = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        for i in range(steps):
            t = i / steps
            out.append((x1 + (x2 - x1) * t + rnd.uniform(-amp, amp), y1 + (y2 - y1) * t + rnd.uniform(-amp, amp)))
    out.append(pts[-1])
    return out


def stroke(d, pts, w, col=INK):
    d.line(pts, fill=col, width=w, joint="curve")
    r = w / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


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


# ---------------------------------------------------------------- イラスト
# 表情（mood）ごとに使う、ユーザーが描いたキャラの絵
MOOD_ART = {
    "normal": "girl_happy", "wave": "girl_happy", "happy": "girl_yatta",
    "worry": "girl_nayamu", "sad": "girl_naku", "zuun": "girl_zuun",
    "shock": "girl_odoroki", "idea": "girl_yaruki",
}


def chara(img, s, cx, cy, size, mood):
    """キャラを (cx, cy) を中心に size 四方に収めて置く。s["art"] があればそれを使う。"""
    art = s.get("art") or f"generator/assets/{MOOD_ART[s.get('mood', mood)]}.png"
    w = size
    if not art.startswith("placeholder:"):
        with Image.open(art) as im:
            if im.width > im.height * 1.2:  # 横長の場面イラストは横に広げる（右端はそろえる）
                w = size * 1.5
                if cx > W / 2:
                    cx -= (w - size) / 2
    paste_art(img, art, cx, cy, w, size)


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
    rows = [dict(r) for r in s["lines"]]
    for r in rows:  # 1行に収まるまで文字を小さくする
        while r["size"] > 60 and font(r["size"]).getlength(r["t"].replace("*", "")) > 860:
            r["size"] -= 5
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
    chara(img, s, 800, 1080, 360, "worry")
    return img


def slide_talk(s, seed):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    f = font(78)
    tw = f.getlength(s["title"])
    d.text((W / 2, 150), s["title"], font=f, fill=INK, anchor="mm")
    d.line((W / 2 - tw / 2, 215, W / 2 + tw / 2, 215), fill=BLUE, width=10)
    chara(img, s, 230, 520, 330, "sad")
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
    chara(img, s, W / 2, y + R * 1.3, R * 2.7, "worry")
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
    chara(img, s, 850, min(y + 420, 1150), 300, "idea")
    return img


CTA_DEFAULT = {
    "lead": "ひとりで悩まなくて大丈夫。",
    "main": "*無料*で就活の\n相談にのっています",
    "dm": "DMで「*相談*」と送ってね",
    "sub": "Googleミートでオンラインで話せます",
    "art": "generator/assets/girl_happy.png",
    "follow": "毎日20時に更新中！ *フォロー*してね",
}


def slide_cta(s, seed):
    s = {**CTA_DEFAULT, **s}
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
    if s.get("follow"):
        ff = font(44)
        tw = ff.getlength(s["follow"].replace("*", ""))
        d.rounded_rectangle((W / 2 - tw / 2 - 40, H - 150, W / 2 + tw / 2 + 40, H - 60), radius=45, fill=YELLOW)
        draw_rich(d, W / 2, H - 132, s["follow"], ff, 980, 0, align="center")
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
        paste_art(img, s["art"], W / 2, (top + H - 60) / 2, 860 if "scene_" in s["art"] or "item_" in s["art"] else 560, H - 60 - top)
    return img


def slide_es(s, seed):
    """実物のES・回答例のページ：見出し → 紙のような枠の中に文章 → 下に一言メモ（任意）"""
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    y = 110
    if s.get("head"):
        draw_rich(d, 90, y, s["head"], font(56, "ExtraBold"), 900, 14, base=BLUE)
        y += rich_size(s["head"], font(56, "ExtraBold"), 900, 14)[1] + 50
    fs = font(s.get("size", 36), "Bold")
    _, th = rich_size(s["text"], fs, 820, 16)
    top = y + 30
    d.rounded_rectangle((70, top, W - 70, top + th + 110), radius=28, fill=(250, 250, 247), outline=(200, 200, 200), width=4)
    if s.get("tag"):
        ft = font(34, "ExtraBold")
        tw = ft.getlength(s["tag"])
        d.rounded_rectangle((110, top - 30, 110 + tw + 50, top + 30), radius=30, fill=INK)
        d.text((135, top), s["tag"], font=ft, fill=WHITE, anchor="lm")
    draw_rich(d, 110, top + 60, s["text"], fs, 820, 16)
    y = top + th + 110 + 50
    if s.get("memo"):
        fm = font(44)
        _, mh = rich_size(s["memo"], fm, 900, 16)
        d.rectangle((0, y - 25, W, y + mh + 25), fill=CREAM)
        draw_rich(d, 90, y, s["memo"], fm, 900, 16)
    return img


# ================================================================ v2 デザイン（2026-12-21〜）
# 参考：伸びている就活アカの「色背景の大きい表紙／1枚1ポイント＋絵＋吹き出し＋Point!／チェックリスト」
THEMES = {
    "pink": (248, 222, 228), "lavender": (232, 224, 243), "sky": (205, 232, 240),
    "mint": (214, 238, 224), "lemon": (252, 243, 205), "peach": (253, 228, 210),
}
MARKER = (255, 234, 100)
POINT_BG = (251, 243, 226)
SOFT_RED = (253, 236, 234)


def theme(s):
    return THEMES.get(s.get("theme", "pink"), THEMES["pink"])


def fit_font(text, max_w, size, weight="Black", min_size=40):
    t = text.replace("*", "")
    while size > min_size and font(size, weight).getlength(t) > max_w:
        size -= 4
    return font(size, weight)


def art_path(name):
    return name if "/" in name else f"generator/assets/{name}.png"


def notch_line(d, y, col=INK):
    d.line((60, y, W / 2 - 24, y), fill=col, width=4)
    d.line((W / 2 - 24, y, W / 2, y + 22, W / 2 + 24, y), fill=col, width=4, joint="curve")
    d.line((W / 2 + 24, y, W - 60, y), fill=col, width=4)


def pill(d, x, y, text, f, fill=RED, col=WHITE, center=False):
    tw = f.getlength(text)
    if center:
        x -= (tw + 56) / 2
    d.rounded_rectangle((x, y, x + tw + 56, y + f.size + 28), radius=(f.size + 28) // 2, fill=fill)
    d.text((x + 28, y + 14), text, font=f, fill=col)
    return tw + 56


def slide_v2cover(s, seed):
    """色背景＋白い角丸カード＋特大の見出し（行ごとに色・マーカー指定）＋キャラ"""
    img = Image.new("RGB", (W, H), theme(s))
    d = ImageDraw.Draw(img)
    pill(d, W / 2, 60, s.get("label", "28卒・27卒 必見"), font(42, "Black"), fill=INK, center=True)
    d.rounded_rectangle((50, 160, W - 50, 1190), radius=70, fill=WHITE)
    rows = []
    for r in s["lines"]:
        f = fit_font(r["t"], r.get("w", 880), r.get("size", 170))
        rows.append((r, f))
    gap = 26
    area = s.get("area", 800)
    total = sum(f.size for _, f in rows) + gap * (len(rows) - 1)
    if total > area:  # 入りきらなければ全体を縮める
        k = (area - gap * (len(rows) - 1)) / (total - gap * (len(rows) - 1))
        rows = [(r, font(int(f.size * k), "Black")) for r, f in rows]
        total = sum(f.size for _, f in rows) + gap * (len(rows) - 1)
    y = 210 + (area - total) / 2
    for r, f in rows:
        tw = f.getlength(r["t"])
        x = W / 2 - tw / 2 if s.get("center", True) else 110
        if r.get("hl"):
            d.rectangle((x - 10, y + f.size * 0.55, x + tw + 10, y + f.size * 1.08), fill=MARKER)
        col = RED if r.get("c") == "red" else (BLUE if r.get("c") == "blue" else INK)
        d.text((x, y), r["t"], font=f, fill=col)
        y += f.size + gap
    if s.get("sub"):
        draw_rich(d, 110, 1060, s["sub"], font(46, "ExtraBold"), 600, 10)
    paste_art(img, art_path(s.get("art", "girl_yaruki")), 860, 1100, 360, 300)
    draw_rich(d, W / 2, 1240, s.get("foot", "保存して*あとで見返してね*"), font(48, "Black"), 1000, 0, align="center")
    return img


def slide_v2point(s, seed):
    """見出し → 区切り線 → 絵 → 吹き出し（目線） → Point!（具体例）。下からそろえて余白を絵に回す"""
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    y = 70
    if s.get("no"):
        pill(d, W / 2, y, s["no"], font(40, "Black"), fill=RED, center=True)
        y += 100
    fh = font(s.get("hsize", 68), "Black")
    y += draw_rich(d, W / 2, y, s["heading"], fh, 960, 16, align="center") + 36
    notch_line(d, y)
    top = y + 40
    # 下から：Point! ボックス
    fp = font(s.get("psize", 42), "ExtraBold")
    _, ph = rich_size(s["point"], fp, 900, 14)
    pb = H - 60
    pt = pb - ph - 120
    d.rounded_rectangle((50, pt, W - 50, pb), radius=24, fill=POINT_BG)
    d.text((W / 2, pt + 40), s.get("ptitle", "Point!"), font=font(44, "Black"), fill=RED, anchor="mm")
    tw = font(44, "Black").getlength(s.get("ptitle", "Point!"))
    d.line((W / 2 - tw / 2, pt + 70, W / 2 + tw / 2, pt + 70), fill=RED, width=3)
    d.line((W / 2 - tw / 2, pt + 77, W / 2 + tw / 2, pt + 77), fill=RED, width=3)
    draw_rich(d, W / 2, pt + 95, s["point"], fp, 900, 14, align="center")
    # 吹き出し
    bt = pt
    if s.get("voice"):
        fv = font(s.get("vsize", 44), "ExtraBold")
        _, vh = rich_size(s["voice"], fv, 820, 12)
        bb = pt - 30
        bt = bb - vh - 70
        d.rounded_rectangle((60 + 4, bt + 6, W - 60 + 4, bb + 6), radius=20, fill=(225, 225, 225))
        d.rounded_rectangle((60, bt, W - 60, bb), radius=20, fill=WHITE, outline=(205, 205, 205), width=3)
        draw_rich(d, W / 2, bt + 35, s["voice"], fv, 820, 12, align="center")
        pill(d, 50, bt - 44, s.get("vtag", "面接官はここを見てる"), font(34, "Black"))
        bt -= 50
    # 残りに絵
    ah = bt - top - 20
    if s.get("art") and ah > 120:
        paste_art(img, art_path(s["art"]), W / 2, top + ah / 2, 640, ah)
    return img


def slide_v2list(s, seed):
    """色背景のチェックリスト：見出し（左にキャラ）＋白いカードに □ 項目＋下にひと言"""
    img = Image.new("RGB", (W, H), theme(s))
    d = ImageDraw.Draw(img)
    has_art = bool(s.get("art"))
    ft = fit_font(s["title"], 760 if has_art else 960, s.get("tsize", 84))
    tx = 250 if has_art else 60
    tw = (W - 60 - tx)
    _, th = rich_size(s["title"], ft, tw, 8)
    draw_rich(d, tx + tw / 2, 70, s["title"], ft, tw, 8, align="center")
    if has_art:
        paste_art(img, art_path(s["art"]), 140, 70 + th / 2, 210, max(th + 30, 190))
    items = s["items"]
    ff = font(50, "Black")
    fh = rich_size(s["footer"], ff, 960, 12)[1] + 70 if s.get("footer") else 0
    ct = max(70 + th + 40, 230)
    avail = H - 50 - ct - fh
    for size in range(s.get("isize", 60), 30, -2):  # 入る中でいちばん大きい文字にする
        fi = font(size, "ExtraBold")
        ih = [rich_size(t, fi, 800, 8)[1] for t in items]
        gap = int(size * 0.75)
        chh = sum(ih) + gap * (len(items) - 1) + 90
        if chh <= avail:
            break
    d.rounded_rectangle((50, ct, W - 50, ct + chh), radius=26, fill=WHITE, outline=tuple(max(c - 40, 0) for c in theme(s)), width=4)
    y = ct + 45
    bs = int(fi.size * 0.8)
    for t, h in zip(items, ih):
        d.rectangle((92, y + fi.size * 0.15, 92 + bs, y + fi.size * 0.15 + bs), outline=INK, width=4)
        draw_rich(d, 92 + bs + 30, y, t, fi, 800, 8)
        y += h + gap
    if s.get("footer"):
        fy = ct + chh + (H - ct - chh - fh + 70) / 2 - 10
        draw_rich(d, W / 2, fy, s["footer"], ff, 960, 12, align="center")
    return img


def slide_v2compare(s, seed):
    """NG → OK の書きかえ。上に見出し、下に「なぜ？」。中身は上下中央にそろえる"""
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    y = 70
    if s.get("no"):
        pill(d, W / 2, y, s["no"], font(40, "Black"), fill=INK, center=True)
        y += 100
    y += draw_rich(d, W / 2, y, s["heading"], font(s.get("hsize", 68), "Black"), 960, 14, align="center") + 36
    notch_line(d, y)
    y += 40
    for size in range(s.get("size", 48), 30, -2):  # はみ出すなら文字を小さくする
        fx = font(size, "ExtraBold")
        fw = font(min(42, size - 4), "ExtraBold")
        _, nh = rich_size(s["ng"], fx, 860, 16)
        _, oh = rich_size(s["ok"], fx, 860, 16)
        wh = rich_size(s["why"], fw, 900, 14)[1] + 120 if s.get("why") else 0
        block = (nh + 100) + 110 + (oh + 100) + (60 + wh if wh else 0)
        if y + 30 + block <= H - 40:
            break
    y += max((H - 50 - y - block) / 2, 30)
    d.rounded_rectangle((50, y, W - 50, y + nh + 100), radius=24, fill=(238, 238, 238))
    pill(d, 70, y - 28, "NG", font(40, "Black"), fill=(120, 120, 120))
    draw_rich(d, 100, y + 55, s["ng"], fx, 860, 16, base=(110, 110, 110))
    y += nh + 100 + 25
    d.polygon([(W / 2 - 55, y), (W / 2 + 55, y), (W / 2, y + 60)], fill=RED)
    y += 85
    d.rounded_rectangle((50, y, W - 50, y + oh + 100), radius=24, fill=SOFT_RED, outline=RED, width=5)
    pill(d, 70, y - 28, "OK", font(40, "Black"))
    draw_rich(d, 100, y + 55, s["ok"], fx, 860, 16)
    y += oh + 100 + 60
    if wh:
        d.rounded_rectangle((50, y, W - 50, y + wh), radius=24, fill=POINT_BG)
        d.text((W / 2, y + 42), "なぜ？", font=font(44, "Black"), fill=RED, anchor="mm")
        draw_rich(d, W / 2, y + 85, s["why"], fw, 900, 14, align="center")
    return img


def slide_v2es(s, seed):
    """実物の文章を見せるページ：色背景＋見出し＋白いカード（入る最大の文字サイズ）＋下にひと言"""
    img = Image.new("RGB", (W, H), theme(s))
    d = ImageDraw.Draw(img)
    ft = fit_font(s["head"], 960, 66)
    d.text((W / 2, 70 + ft.size / 2), s["head"].replace("*", ""), font=ft, fill=INK, anchor="mm")
    ct = 70 + ft.size + 60
    ff = font(48, "Black")
    fh = rich_size(s["memo"], ff, 960, 12)[1] + 80 if s.get("memo") else 0
    avail = H - 50 - ct - fh
    for size in range(46, 22, -1):
        fx = font(size, "Bold")
        _, th = rich_size(s["text"], fx, 860, int(size * 0.55))
        if th + 110 <= avail:
            break
    d.rounded_rectangle((50, ct, W - 50, ct + th + 110), radius=26, fill=WHITE, outline=tuple(max(c - 40, 0) for c in theme(s)), width=4)
    if s.get("tag"):
        pill(d, 80, ct - 30, s["tag"], font(36, "Black"), fill=INK)
    draw_rich(d, 110, ct + 60, s["text"], fx, 860, int(fx.size * 0.55))
    if s.get("memo"):
        draw_rich(d, W / 2, ct + th + 110 + (H - ct - th - 110 - fh + 80) / 2 - 10, s["memo"], ff, 960, 12, align="center")
    return img


def slide_v2cta(s, seed):
    """最後の1枚：プロフィール風カード＋フォロー＆DM相談の呼びかけ"""
    img = Image.new("RGB", (W, H), (252, 246, 232))
    d = ImageDraw.Draw(img)
    d.text((W / 2, 110), s.get("head", "＼ 就活は「準備」したもん勝ち！ ／"), font=fit_font(s.get("head", "＼ 就活は「準備」したもん勝ち！ ／"), 980, 60), fill=INK, anchor="mm")
    # 六角形のバナー
    y0, y1 = 190, 470
    pts = [(40, (y0 + y1) / 2), (110, y0), (W - 110, y0), (W - 40, (y0 + y1) / 2), (W - 110, y1), (110, y1)]
    d.polygon([(x + 8, y + 10) for x, y in pts], fill=INK)
    d.polygon(pts, fill=WHITE, outline=INK, width=8)
    draw_rich(d, W / 2, y0 + 55, s.get("banner", "見返すだけで\n*選考の準備*が進む！"), font(76, "Black"), 900, 24, align="center")
    # プロフィール風カード
    cy = 540
    d.rounded_rectangle((130, cy, W - 130, cy + 420), radius=18, fill=WHITE, outline=(225, 225, 225), width=3)
    d.ellipse((165, cy + 35, 335, cy + 205), fill=(250, 238, 232), outline=(235, 120, 150), width=6)
    paste_art(img, "generator/assets/girl_happy.png", 250, cy + 122, 140, 150)
    d.text((370, cy + 60), "@whiteshukatsu", font=font(42, "Black"), fill=INK)
    for i, t in enumerate(["ガクチカなしでもホワイト企業10社内定", "ES・面接の「型」を毎日更新中", "DMで無料の就活相談やってます"]):
        d.text((370, cy + 125 + i * 44), t, font=font(28, "Bold"), fill=INK)
    bx0, by0, bx1, by1 = 170, cy + 300, 560, cy + 380
    d.rounded_rectangle((bx0 - 8, by0 - 8, bx1 + 8, by1 + 8), radius=20, outline=RED, width=6)
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=14, fill=(76, 98, 240))
    d.text(((bx0 + bx1) / 2, (by0 + by1) / 2), "フォロー", font=font(40, "Black"), fill=WHITE, anchor="mm")
    d.rounded_rectangle((590, by0, W - 170, by1), radius=14, fill=(236, 236, 240))
    d.text(((590 + W - 170) / 2, (by0 + by1) / 2), "メッセージ", font=font(38, "Black"), fill=INK, anchor="mm")
    draw_rich(d, W / 2, 1010, s.get("main", "今すぐ*フォロー*して\n年明けの選考に備えよう"), font(66, "Black"), 980, 18, align="center")
    fd = font(46, "Black")
    msg = s.get("dm", "迷ったらDMで「*相談*」と送ってね（無料）")
    tw = fd.getlength(msg.replace("*", ""))
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 1205, W / 2 + tw / 2 + 40, 1295), radius=45, fill=MARKER)
    draw_rich(d, W / 2, 1225, msg, fd, 1000, 0, align="center")
    return img


def slide_v2company(s, seed):
    """企業カード：上にタブ（01〜05）、白いノートに会社カード3枚、下にキャラのひと言"""
    bg = theme(s)
    dark = tuple(max(c - 90, 0) for c in bg)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    tabs, cur = s.get("tabs", 5), s.get("tab", 1)
    tw = 150
    x0 = (W - tabs * (tw + 8)) / 2
    for i in range(tabs):
        on = (i + 1 == cur)
        d.rounded_rectangle((x0 + i * (tw + 8), 40 if on else 52, x0 + i * (tw + 8) + tw, 110), radius=12,
                            fill=POINT_BG if on else tuple(max(c - 40, 0) for c in bg))
        d.text((x0 + i * (tw + 8) + tw / 2, 80), f"{i + 1:02d}", font=font(40, "Black"),
               fill=INK if on else WHITE, anchor="mm")
    d.rounded_rectangle((30, 100, W - 30, 1110), radius=24, fill=POINT_BG)
    for yy in range(150, 1080, 62):  # ノートのリング
        d.rounded_rectangle((18, yy, 62, yy + 22), radius=11, fill=dark)
    y = 140
    for c in s["companies"]:
        ch = 290
        d.rounded_rectangle((90, y, W - 70, y + ch), radius=18, fill=WHITE, outline=dark, width=4)
        d.rounded_rectangle((90, y, W - 70, y + 86), radius=18, fill=dark)
        d.rectangle((90, y + 60, W - 70, y + 86), fill=dark)
        pw = pill(d, 112, y + 14, c["tag"], font(30, "Black"), fill=WHITE, col=dark)
        d.text((112 + pw + 20, y + 43), c["name"], font=fit_font(c["name"], W - 70 - 112 - pw - 40, 52), fill=WHITE, anchor="lm")
        fl, fv, fu = font(30, "Black"), font(66, "Black"), font(30, "ExtraBold")
        row = y + 115
        for k, (lab, val, unit) in enumerate(c["stats"][:2]):
            x = 112 + k * 440
            d.rounded_rectangle((x, row, x + 170, row + 52), radius=10, fill=SOFT_RED)
            d.text((x + 85, row + 26), lab, font=fl, fill=RED, anchor="mm")
            d.text((x + 190, row + 30), val, font=fv, fill=INK, anchor="lm")
            d.text((x + 194 + fv.getlength(val), row + 40), unit, font=fu, fill=INK, anchor="lm")
        row += 95
        d.rounded_rectangle((112, row, 282, row + 52), radius=10, fill=MARKER)
        d.text((197, row + 26), "ポイント", font=fl, fill=INK, anchor="mm")
        d.text((300, row + 26), c["point"], font=fit_font(c["point"], W - 70 - 320, 38, "ExtraBold", 26), fill=INK, anchor="lm")
        y += ch + 25
    if s.get("src"):
        d.text((W - 60, 1085), s["src"], font=font(24, "ExtraBold"), fill=(150, 150, 150), anchor="rm")
    paste_art(img, art_path(s.get("art", "girl_happy")), W - 140, 1235, 220, 210)
    draw_rich(d, 60, 1150, s.get("say", ""), font(40, "Black"), 800, 10)
    return img


SLIDES = {"v2company": slide_v2company, "story": slide_story, "cover": slide_cover, "talk": slide_talk, "point": slide_point, "check": slide_check, "cta": slide_cta, "es": slide_es,
          "v2cover": slide_v2cover, "v2point": slide_v2point, "v2list": slide_v2list,
          "v2compare": slide_v2compare, "v2es": slide_v2es, "v2cta": slide_v2cta}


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
        s = {**post.get("style", {}), **s}  # 投稿全体の色（theme）など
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
