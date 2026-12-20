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

from make_carousel import INK, RED, WHITE, draw_rich, font  # noqa: E402

W, H = 1080, 1920
ASSETS = Path(__file__).parent / "assets"
FIRST, EACH = 2.0, 3.0  # 1枚目は短く、2枚目以降は読める長さ
# 最初の3秒でスワイプされないように、1枚目は「問いかけ」を大きく出して、少しずつズームする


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


def opener(slide, hook):
    """1枚目：上に大きな問いかけ、下に表紙。"""
    bg = slide.getpixel((8, 8))
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    f = font(76)
    from make_carousel import layout_rich
    n = len(layout_rich(hook, f, 980))
    h = n * f.size + (n - 1) * 18
    y0 = (560 - h) / 2 + 10
    d.rounded_rectangle((20, y0 - 40, W - 20, y0 + h + 40), radius=40, fill=WHITE)
    draw_rich(d, W / 2, y0, hook, f, 980, 18, align="center")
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
        hook = json.load(open(args.post, encoding="utf-8"))["caption"].split("\n")[0].strip()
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
    (out / "frames.txt").write_text("\n".join(lst) + "\n")
    total = FIRST + EACH * (len(files) - 1)
    # 1枚目だけ少しずつズーム（動きがあるとスワイプされにくい）
    fps = 30
    zoom = f"zoompan=z='1+0.06*on/{int(FIRST * fps)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={fps}"
    lst0 = lst[1:]
    (out / "rest.txt").write_text("\n".join(lst0 + [f"file '{p.name}'"]) + "\n")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-framerate", str(fps), "-t", str(FIRST), "-i", str(out / "f00.jpg"),
        "-f", "concat", "-safe", "0", "-i", str(out / "rest.txt"),
        "-filter_complex",
        f"[0:v]scale={W * 2}:{H * 2},{zoom},trim=duration={FIRST},setsar=1,format=yuv420p[a];"
        f"[1:v]fps={fps},setsar=1,format=yuv420p[b];[a][b]concat=n=2:v=1:a=0[v]",
        "-map", "[v]", "-an",  # 音なし（ユーザーの希望）
        "-c:v", "libx264", "-profile:v", "high", "-crf", "20",
        "-movflags", "+faststart", "-t", str(total),
        str(out / "reel.mp4"),
    ], check=True)
    (out / "rest.txt").unlink()
    (out / "frames.txt").unlink()
    for p in out.glob("f[0-9][0-9].jpg"):
        p.unlink()
    print(f"できました: {out / 'reel.mp4'}（{total:.0f}秒・{len(files)}枚）")


if __name__ == "__main__":
    main()
