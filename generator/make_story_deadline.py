"""お昼のストーリー用「今日が締切の会社」の画像を1枚作る。

使い方:
    python generator/make_story_deadline.py 2026-12-20 -o output/story_deadline/2026-12-20
締切データは generator/deadlines/28sotsu.json。その日の締切がなければ終了コード3で終わる。
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from make_carousel import CREAM, INK, RED, WHITE, font, paste_art  # noqa: E402

W, H = 1080, 1920
ASSETS = Path(__file__).parent / "assets"
DATA = Path(__file__).parent / "deadlines" / "28sotsu.json"
BG = (255, 226, 92)
GRAY = (120, 120, 120)
WEEK = "月火水木金土日"


def render(day, items):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((50, 230, W - 50, 1700), radius=70, fill=WHITE)
    f = font(46, "ExtraBold")
    t = "28卒 本選考"
    tw = f.getlength(t)
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 170, W / 2 + tw / 2 + 40, 270), radius=50, fill=INK)
    d.text((W / 2, 220), t, font=f, fill=WHITE, anchor="mm")
    d.text((W / 2, 380), f"{day.month}/{day.day}（{WEEK[day.weekday()]}）", font=font(70), fill=INK, anchor="mm")
    d.text((W / 2, 490), "今日が締切！", font=font(110), fill=RED, anchor="mm")
    n = len(items)
    top, bottom = 590, 1330 if n <= 5 else 1600
    gap = 20
    h = min(120, (bottom - top - gap * (n - 1)) / n)
    size = 56 if h >= 110 else 46 if h >= 90 else 40
    y = top
    for it in items:
        d.rounded_rectangle((110, y, W - 110, y + h), radius=28, fill=CREAM)
        name = it["c"]
        fs = size
        while font(fs).getlength(name) > 800 and fs > 28:
            fs -= 2
        if it.get("n"):
            d.text((W / 2, y + h * 0.38), name, font=font(fs), fill=INK, anchor="mm")
            d.text((W / 2, y + h * 0.75), it["n"], font=font(max(26, int(fs * 0.55)), "ExtraBold"), fill=GRAY, anchor="mm")
        else:
            d.text((W / 2, y + h / 2), name, font=font(fs), fill=INK, anchor="mm")
        y += h + gap
    room = 1610 - y
    if room > 200:
        ah = min(room - 40, 480)
        paste_art(img, str(ASSETS / "scene_mensetsu_aseru.png"), W / 2, y + room / 2 - 10, ah * 2.2, ah)
    d.text((W / 2, 1650), "※締切は変わることがあります。公式の採用ページで確認してね", font=font(30, "ExtraBold"), fill=GRAY, anchor="mm")
    d.text((W / 2, 1790), "出し忘れてない？ 今日中に提出しよう！", font=font(50), fill=INK, anchor="mm")
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", help="YYYY-MM-DD")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    data = json.load(open(DATA, encoding="utf-8"))
    if args.date > data["covered_until"]:
        print(f"締切データは {data['covered_until']} までです。次の月の締切一覧を追加してください")
        sys.exit(1)
    items = data["days"].get(args.date)
    if not items:
        print(f"{args.date} の締切はありません")
        sys.exit(3)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    render(dt.date.fromisoformat(args.date), items).save(out / "d.jpg", quality=92)
    print(f"できました: {out}（{len(items)}社）")


if __name__ == "__main__":
    main()
