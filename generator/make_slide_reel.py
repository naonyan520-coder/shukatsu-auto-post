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

from make_carousel import INK, WHITE, font  # noqa: E402

W, H = 1080, 1920
ASSETS = Path(__file__).parent / "assets"
FIRST, EACH, END = 1.0, 3.0, 2.5  # 1枚目はすぐ切り替え、中身は読める長さに
SHOW = 3  # リールに入れる中身の枚数。長いと最後まで見られないので、続きは投稿へ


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


def end_card(rest, bg):
    """最後の1枚：続きは投稿で、保存してね"""
    from make_carousel import RED, paste_art, draw_rich
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 380, W - 60, 1300), radius=50, fill=WHITE)
    draw_rich(d, W / 2, 470, f"続きの*{rest}枚*は\nプロフィールの\n*投稿*で見てね", font(92), 900, 30, align="center")
    draw_rich(d, W / 2, 960, "*保存*しておくと\nあとで見返せるよ", font(70), 900, 24, align="center")
    paste_art(img, "generator/assets/girl_happy.png", W / 2, 1560, 420, 400)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slides", help="カルーセル画像（01.jpg〜）のフォルダ")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    files = sorted(p for p in Path(args.slides).glob("[0-9][0-9].jpg"))
    if len(files) < 2:
        raise SystemExit("カルーセル画像が見つかりません")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    lst = []
    rest = max(len(files) - 1 - SHOW, 0)
    files_all, files = files, files[:1 + SHOW]
    for i, f in enumerate(files):
        text = "28卒・27卒 就活生へ" if i == 0 else "保存してあとで見返してね"
        sl = Image.open(f).convert("RGB")
        im = frame(sl, text)
        p = out / f"f{i:02d}.jpg"
        im.save(p, quality=92)
        if i == 0:
            im.save(out / "cover.jpg", quality=92)
        lst.append(f"file '{p.name}'\nduration {FIRST if i == 0 else EACH}")
    total = FIRST + EACH * (len(files) - 1)
    if rest:
        p = out / "f99.jpg"
        end_card(rest, Image.open(files_all[0]).convert("RGB").getpixel((8, 8))).save(p, quality=92)
        lst.append(f"file '{p.name}'\nduration {END}")
        total += END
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
