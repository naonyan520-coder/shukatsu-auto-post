"""カルーセルの画像から、同じ内容の縦型リール（音なし）を作る。

フォローしていない人にも届きやすいリールで、毎日の投稿を広げるため。
使い方:
    python generator/make_slide_reel.py posts/001_gakuchika-nai -o posts/001_gakuchika-nai/reel
出力: reel.mp4 / cover.jpg
"""
import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import json  # noqa: E402

from make_carousel import INK, WHITE, font  # noqa: E402

W, H = 1080, 1920
ASSETS = Path(__file__).parent / "assets"
FIRST, EACH = 2.0, 3.0  # 1枚目は短く、2枚目以降は読める長さ
# 最初の3秒でスワイプされないように、1枚目は「問いかけ」を大きく出す


def frame(slide, top_text):
    bg = slide.getpixel((8, 8))  # 表紙のふちの色に合わせる
    img = Image.new("RGB", (W, H), bg)
    img.paste(slide.resize((W, 1350)), (0, 285))
    d = ImageDraw.Draw(img)
    f = font(48)
    tw = f.getlength(top_text)
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 150, W / 2 + tw / 2 + 40, 240), radius=45, fill=INK)
    d.text((W / 2, 195), top_text, font=f, fill=WHITE, anchor="mm")
    return img


def wrap_hook(text, f, max_w):
    """言葉の途中で改行しないように、文節ごとに区切って行の長さをそろえる。"""
    try:
        import budoux
        parts = budoux.load_default_japanese_parser().parse(text)
    except ImportError:
        parts = list(text)
    merged = []  # 変な切れ目を直す：記号は前に、「という」は後ろの言葉にくっつける
    for ph in parts:
        if merged and ph[0] in "、。…！？」』）":
            merged[-1] += ph
        elif merged and ph.startswith("いう") and merged[-1].endswith("と"):
            merged[-1] = merged[-1][:-1]
            merged.append("と" + ph)
        elif merged and merged[-1] in ("という", "と言う"):
            merged[-1] += ph
        else:
            merged.append(ph)
    parts = [ph for ph in merged if ph]

    def greedy(limit):
        lines, cur = [], ""
        for ph in parts:
            if cur and f.getlength(cur + ph) > limit:
                lines.append(cur)
                cur = ph
            else:
                cur += ph
        return lines + [cur]

    n = len(greedy(max_w))
    target = f.getlength(text) / n
    for k in range(0, 40):  # 行数を増やさない範囲で、なるべく均等に
        lines = greedy(min(max_w, target * (1 + k * 0.03)))
        if len(lines) <= n:
            return lines
    return greedy(max_w)


def opener(slide, hook):
    """1枚目：上に大きな問いかけ、下に表紙。"""
    bg = slide.getpixel((8, 8))
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    size = 76
    while True:
        f = font(size)
        lines = wrap_hook(hook, f, 960)
        if all(f.getlength(ln) <= 960 for ln in lines) and len(lines) <= 3 or size <= 50:
            break
        size -= 4
    gap = 18
    h = len(lines) * f.size + (len(lines) - 1) * gap
    y0 = (560 - h) / 2 + 10
    d.rounded_rectangle((20, y0 - 40, W - 20, y0 + h + 40), radius=40, fill=WHITE)
    for i, ln in enumerate(lines):
        d.text((W / 2, y0 + i * (f.size + gap)), ln, font=f, fill=INK, anchor="mt")
    img.paste(slide.resize((W, 1350)), (0, 570))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slides", help="カルーセル画像（01.jpg〜）のフォルダ")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--post", help="投稿JSON（キャプションの1行目を1枚目の問いかけに使う）")
    args = ap.parse_args()
    hook = ""
    if args.post:
        d = json.load(open(args.post, encoding="utf-8"))
        hook = d.get("hook") or d["caption"].split("\n")[0].strip()  # 長いときは JSON の hook で短い問いかけを指定
    files = sorted(p for p in Path(args.slides).glob("[0-9][0-9].jpg"))
    if len(files) < 2:
        raise SystemExit("カルーセル画像が見つかりません")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    lst = []
    for i, f in enumerate(files):
        text = "28卒・27卒 就活生へ" if i == 0 else "保存してあとで見返してね"
        sl = Image.open(f).convert("RGB")
        im = opener(sl, hook) if i == 0 and hook else frame(sl, text)
        p = out / f"f{i:02d}.jpg"
        im.save(p, quality=92)
        if i == 0:
            im.save(out / "cover.jpg", quality=92)
        lst.append(f"file '{p.name}'\nduration {FIRST if i == 0 else EACH}")
    total = FIRST + EACH * (len(files) - 1)
    lst.append(f"file '{p.name}'")
    (out / "frames.txt").write_text("\n".join(lst) + "\n")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(out / "frames.txt"),
        "-vf", "fps=30,format=yuv420p", "-an",  # 音なし（ユーザーの希望）
        "-c:v", "libx264", "-profile:v", "high", "-crf", "20",
        "-movflags", "+faststart", "-t", str(total),
        str(out / "reel.mp4"),
    ], check=True)
    (out / "frames.txt").unlink()
    for p in out.glob("f[0-9][0-9].jpg"):
        p.unlink()
    print(f"できました: {out / 'reel.mp4'}（{total:.0f}秒・{len(files)}枚）")


if __name__ == "__main__":
    main()
