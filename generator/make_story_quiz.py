"""毎朝のストーリー用「SPI言語クイズ」の画像を2枚（問題・答え）作る。

使い方:
    python generator/make_story_quiz.py 1 -o output/story/1
    （数字は generator/quiz/spi_gengo.json の no）
出力: q.jpg（問題）/ a.jpg（答えと解説）/ s.jpg（クイズスタンプ用：問題だけで、真ん中をスタンプ用に空ける）
      sticker.txt（スタンプに入れる選択肢と正解）
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from make_carousel import BLUE, CREAM, INK, RED, WHITE, draw_rich, font, paste_art  # noqa: E402

W, H = 1080, 1920
ASSETS = Path(__file__).parent / "assets"
DATA = Path(__file__).parent / "quiz" / "spi_gengo.json"
BG = (220, 236, 214)
GRAY = (120, 120, 120)


def base(q, label):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((50, 230, W - 50, 1640), radius=70, fill=WHITE)
    f = font(46, "ExtraBold")
    t = f"SPI言語クイズ　{label}"
    tw = f.getlength(t)
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 170, W / 2 + tw / 2 + 40, 270), radius=50, fill=INK)
    d.text((W / 2, 220), t, font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 330), q["type"], font=font(40, "ExtraBold"), fill=BLUE, anchor="mm")
    return img, d


def question(q):
    img, d = base(q, f"No.{q['no']}")
    y = 400 + draw_rich(d, W / 2, 400, q["q"], font(66), 900, 20, align="center") + 50
    for k, c in zip("ABCD", q["choices"]):
        lines = c.count("\n") + 1
        h = 84 + 60 * lines
        d.rounded_rectangle((110, y, W - 110, y + h), radius=30, fill=CREAM)
        d.ellipse((140, y + h / 2 - 38, 216, y + h / 2 + 38), fill=INK)
        d.text((178, y + h / 2), k, font=font(48), fill=WHITE, anchor="mm")
        d.multiline_text((250, y + h / 2), c, font=font(54, "ExtraBold"), fill=INK, anchor="lm", spacing=12)
        y += h + 34
    paste_art(img, str(ASSETS / "girl_pc_shinken.png"), W / 2, 1520, 360, 220)
    d.text((W / 2, 1720), "答えは次のストーリーで →", font=font(54), fill=RED, anchor="mm")
    return img


def answer(q):
    img, d = base(q, f"No.{q['no']} の答え")
    i = "ABCD".index(q["answer"])
    d.text((W / 2, 470), f"正解は {q['answer']}！", font=font(120), fill=RED, anchor="mm")
    c = q["choices"][i]
    lines = c.count("\n") + 1
    h = 70 + 56 * lines
    d.rounded_rectangle((110, 580, W - 110, 580 + h), radius=30, fill=(255, 232, 232), outline=RED, width=6)
    d.multiline_text((W / 2, 580 + h / 2), c, font=font(52), fill=INK, anchor="mm", spacing=12, align="center")
    y = 580 + h + 60
    d.text((120, y), "かいせつ", font=font(44), fill=BLUE)
    draw_rich(d, 120, y + 70, q["exp"], font(46, "ExtraBold"), 840, 20)
    paste_art(img, str(ASSETS / "girl_yatta.png"), W / 2, 1420, 360, 300)
    d.text((W / 2, 1720), "わからないところは DMで「相談」してね", font=font(42, "ExtraBold"), fill=INK, anchor="mm")
    return img


def sticker(q):
    img, d = base(q, f"No.{q['no']}")
    draw_rich(d, W / 2, 420, q["q"], font(64), 900, 24, align="center")
    paste_art(img, str(ASSETS / "girl_pc_shinken.png"), W / 2, 1480, 380, 240)
    d.text((W / 2, 1720), "タップして答えてね！", font=font(58), fill=RED, anchor="mm")
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("no", type=int)
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    qs = {q["no"]: q for q in json.load(open(DATA, encoding="utf-8"))}
    q = qs[args.no]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    question(q).save(out / "q.jpg", quality=92)
    answer(q).save(out / "a.jpg", quality=92)
    sticker(q).save(out / "s.jpg", quality=92)
    lines = [f"{k}：{c.replace(chr(10), '')}" for k, c in zip("ABCD", q["choices"])]
    (out / "sticker.txt").write_text(
        "\n".join(lines) + f"\n\n正解：{q['answer']}（{q['choices']['ABCD'.index(q['answer'])].replace(chr(10), '')}）"
        + f"\n\nかいせつ：{q['exp'].replace('*', '')}\n", encoding="utf-8")
    print(f"できました: {out}（No.{q['no']} {q['type']}）")


if __name__ == "__main__":
    main()
