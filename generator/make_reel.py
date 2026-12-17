"""「今週締切の本選考まとめ」リール（縦型動画）を作る。

使い方:
    python generator/make_reel.py --start 2026-12-20 -o output/reel/2026-12-20

--start の日から7日分（日曜〜土曜）の締切を generator/deadlines/28sotsu.json から集めて、
1枚目（表紙）→ 日付ごとの一覧 → 最後（公式で確認＋相談の案内）の動画にする。
出力: reel.mp4 / cover.jpg / caption.txt / 各コマの画像
締切データがその週まで入っていないときは、エラーで止まる（データを足してもらうため）。
その週に締切がひとつもないときは、終了コード 3 で止まる（投稿しない）。
"""
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from make_carousel import BLUE, CREAM, INK, RED, WHITE, draw_rich, font, paste_art  # noqa: E402

W, H = 1080, 1920
GRAY = (120, 120, 120)
GREEN_BG = (220, 236, 214)
ASSETS = Path(__file__).parent / "assets"
DATA = Path(__file__).parent / "deadlines" / "28sotsu.json"
WD = "月火水木金土日"


def md(d):
    return f"{d.month}/{d.day}({WD[d.weekday()]})"


def cover(start, end, n_companies):
    img = Image.new("RGB", (W, H), GREEN_BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 180, W - 60, 1560), radius=80, fill=WHITE)
    f = font(44, "ExtraBold")
    label = "28卒・本選考"
    d.rounded_rectangle((130, 260, 130 + f.getlength(label) + 64, 334), radius=37, fill=INK)
    d.text((162, 297), label, font=f, fill=WHITE, anchor="lm")
    y = 400
    for t, size in (("今週締切の", 130), ("*本選考*", 190), ("まとめ", 130)):
        draw_rich(d, 130, y, t, font(size), 860, 0)
        y += size + 24
    f = font(64, "ExtraBold")
    rng = f"{md(start)} 〜 {md(end)}"
    tw = f.getlength(rng)
    d.rounded_rectangle((130, y + 30, 130 + tw + 70, y + 140), radius=55, fill=CREAM)
    d.text((165, y + 85), rng, font=f, fill=INK, anchor="lm")
    d.text((130, y + 190), f"全{n_companies}件", font=font(56, "ExtraBold"), fill=RED)
    paste_art(img, str(ASSETS / "girl_odoroki.png"), 800, 1280, 340, 340)
    d.text((W / 2, 1500), "保存して見のがさないでね", font=font(48, "ExtraBold"), fill=BLUE, anchor="mm")
    return img


def day_slide(day, items, art="girl_yaruki"):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    f = font(84)
    tw = f.getlength(f"{md(day)} 締切")
    d.rounded_rectangle((W / 2 - tw / 2 - 50, 200, W / 2 + tw / 2 + 50, 330), radius=65, fill=CREAM)
    draw_rich(d, W / 2, 222, f"*{md(day)}* 締切", f, 1000, 0, align="center")
    n = len(items)
    cs = 72 if n <= 3 else 60 if n <= 6 else 50
    ns = int(cs * 0.6)
    pad = 26
    hs = [pad * 2 + cs + (ns + 14 if it.get("n") else 0) for it in items]
    gap = 22
    total = sum(hs) + gap * (n - 1)
    show_art = total < 760
    bottom = 1180 if show_art else 1560
    y = 400 + max(0, (bottom - 400 - total) / 2)
    for it, h in zip(items, hs):
        d.rounded_rectangle((90, y, W - 90, y + h), radius=36, fill=(246, 246, 246))
        d.rounded_rectangle((90, y, 106, y + h), radius=8, fill=RED)
        c = it["c"]
        fc = font(cs, "ExtraBold")
        while fc.getlength(c) > W - 260 and fc.size > 34:
            fc = font(fc.size - 4, "ExtraBold")
        d.text((140, y + pad), c, font=fc, fill=INK)
        if it.get("n"):
            fn = font(ns, "Bold")
            t = it["n"]
            while fn.getlength(t) > W - 260 and fn.size > 26:
                fn = font(fn.size - 2, "Bold")
            d.text((142, y + pad + cs + 14), t, font=fn, fill=GRAY)
        y += h + gap
    if show_art:
        paste_art(img, str(ASSETS / f"{art}.png"), W / 2, 1400, 600, 380)
    return img


def end_slide():
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    draw_rich(d, W / 2, 260, "締切は変わることがあるので\n*必ず公式の採用ページ*で\n確認してね", font(64), 960, 26, align="center")
    paste_art(img, str(ASSETS / "scene_online_mensetsu.png"), W / 2, 880, 700, 440)
    d.rectangle((0, 1150, W, 1400), fill=CREAM)
    draw_rich(d, W / 2, 1185, "ESや面接の相談、\n*無料*でのっています", font(70), 980, 24, align="center")
    f = font(60)
    t = "DMで「相談」と送ってね"
    tw = f.getlength(t.replace("*", ""))
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 1440, W / 2 + tw / 2 + 40, 1550), radius=24, outline=INK, width=5, fill=WHITE)
    draw_rich(d, W / 2, 1465, "DMで「*相談*」と送ってね", f, 1000, 0, align="center")
    return img


def caption(start, end, days):
    lines = [f"【28卒】今週締切の本選考まとめ（{md(start)}〜{md(end)}）", ""]
    for day, items in days:
        names = "、".join(it["c"] + (f"（{it['n']}）" if it.get("n") else "") for it in items)
        lines.append(f"▼{md(day)}")
        lines.append(names)
        lines.append("")
    lines += [
        "※締切は変わることがあります。必ず各社の公式の採用ページで確認してください。",
        "",
        "ESや面接で悩んでいたら、DMで「相談」と送ってね💌",
        "就活の相談に無料でのっています（Googleミートでオンライン）",
        "",
        "#28卒 #就活 #就活生 #本選考 #締切 #ES #就活スケジュール",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True, help="YYYY-MM-DD（この日から7日分）")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    data = json.load(open(DATA, encoding="utf-8"))
    start = dt.date.fromisoformat(args.start)
    end = start + dt.timedelta(days=6)
    if end > dt.date.fromisoformat(data["covered_until"]):
        raise SystemExit(f"締切データが {data['covered_until']} までしかありません。{end} までの締切を追加してください")
    days = []
    for i in range(7):
        day = start + dt.timedelta(days=i)
        if day.isoformat() in data["days"]:
            days.append((day, data["days"][day.isoformat()]))
    if not days:
        print("この週に締切はありません。投稿しません")
        sys.exit(3)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    n = sum(len(v) for _, v in days)
    frames = [(cover(start, end, n), 3.0)]
    arts = ["girl_pc_shinken", "item_es", "girl_yaruki", "girl_pc_happy", "scene_mensetsu_aseru", "girl_happy", "scene_shudan_mensetsu"]
    for k, (day, items) in enumerate(days):
        frames.append((day_slide(day, items, arts[k % len(arts)]), min(6.5, 2.2 + 0.45 * len(items))))
    frames.append((end_slide(), 3.5))

    lst = []
    for i, (im, sec) in enumerate(frames, 1):
        p = out / f"{i:02d}.jpg"
        im.save(p, quality=92)
        lst.append(f"file '{p.name}'\nduration {sec}")
    lst.append(f"file '{len(frames):02d}.jpg'")  # concat の最後のコマを表示するため
    (out / "frames.txt").write_text("\n".join(lst) + "\n")
    frames[0][0].save(out / "cover.jpg", quality=92)
    (out / "caption.txt").write_text(caption(start, end, days), encoding="utf-8")

    total = sum(s for _, s in frames)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(out / "frames.txt"),
        "-i", str(ASSETS / "bgm.m4a"),
        "-filter_complex", f"[0:v]fps=30,format=yuv420p[v];[1:a]atrim=0:{total},afade=t=out:st={total - 2}:d=2[a]",
        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-profile:v", "high", "-crf", "20",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-t", str(total),
        str(out / "reel.mp4"),
    ], check=True)
    (out / "frames.txt").unlink()
    print(f"できました: {out / 'reel.mp4'}（{total:.1f}秒、{len(days)}日分・{n}件）")


if __name__ == "__main__":
    main()
