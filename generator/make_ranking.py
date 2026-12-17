"""業界別「入ったら勝ち組！企業ランキング」リール（縦型動画）を作る。

使い方:
    python generator/make_ranking.py generator/rankings/queue/01_shosha.json -o output/ranking/01_shosha

表紙 → Bランクから順に1段ずつ公開 → 全体を表示 → 相談の案内 の動画にする。
会社のロゴは商標なので使わず、社名を文字で並べる。
出力: reel.mp4 / cover.jpg / caption.txt / 各コマの画像
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from make_carousel import BLUE, CREAM, INK, RED, WHITE, draw_rich, font, paste_art  # noqa: E402

W, H = 1080, 1920
ASSETS = Path(__file__).parent / "assets"
GRAY = (120, 120, 120)
RANK_COLOR = {
    "GOD": (214, 160, 20), "SSS": (214, 64, 64), "SS": (235, 128, 40),
    "S": (60, 120, 200), "A": (70, 160, 110), "B": (130, 130, 130),
}
TOP, BOTTOM = 470, 1580  # 表の上端・下端（下はインスタの文字に隠れないように空ける）
DISCLAIMER = "※就活生の人気と入りにくさをもとにした独断の目安です"


def header(d, short):
    d.text((W / 2, 150), "入ったら勝ち組！", font=font(84), fill=INK, anchor="mm")
    f = font(96)
    t = f"*{short}*企業ランキング"
    while f.getlength(t.replace("*", "")) > 1000:
        f = font(f.size - 6)
    draw_rich(d, W / 2, 230, t, f, 1040, 0, align="center")
    d.text((W / 2, 400), DISCLAIMER, font=font(30, "Bold"), fill=GRAY, anchor="mm")


def chips_layout(names, f, max_w, gap=18, pad=22):
    """社名の札を左から並べる。戻り値は [(x, y, name)] と全体の高さ。"""
    x = y = 0
    out = []
    h = f.size + pad
    for n in names:
        w = f.getlength(n) + pad * 2
        if x and x + w > max_w:
            x, y = 0, y + h + gap
        out.append((x, y, n, w))
        x += w + gap
    return out, y + h


def table(img, data, shown):
    """shown: 表示するランクの数（下から）。残りは「？？？」で隠す。"""
    d = ImageDraw.Draw(img)
    tiers = data["tiers"]
    rh = (BOTTOM - TOP) / len(tiers)
    left_w = 230
    for i, t in enumerate(tiers):
        y0 = TOP + i * rh
        y1 = y0 + rh - 10
        col = RANK_COLOR[t["rank"]]
        d.rounded_rectangle((40, y0, 40 + left_w, y1), radius=24, fill=col)
        fr = font(76 if len(t["rank"]) <= 2 else 64)
        d.text((40 + left_w / 2, (y0 + y1) / 2), t["rank"], font=fr, fill=WHITE, anchor="mm")
        bx0, bx1 = 40 + left_w + 14, W - 40
        d.rounded_rectangle((bx0, y0, bx1, y1), radius=24, fill=(247, 247, 247))
        visible = i >= len(tiers) - shown
        if not visible:
            d.text(((bx0 + bx1) / 2, (y0 + y1) / 2), "？？？", font=font(72), fill=(200, 200, 200), anchor="mm")
            continue
        max_w = bx1 - bx0 - 40
        for size in range(56, 24, -2):
            f = font(size, "ExtraBold")
            chips, th = chips_layout(t["companies"], f, max_w)
            if th <= (y1 - y0) - 30:
                break
        cy = y0 + ((y1 - y0) - th) / 2
        # 行ごとに中央寄せ
        rows = {}
        for x, y, n, w in chips:
            rows.setdefault(y, []).append((x, n, w))
        for y, items in rows.items():
            rw = items[-1][0] + items[-1][2]
            ox = bx0 + 20 + (max_w - rw) / 2
            for x, n, w in items:
                X, Y = ox + x, cy + y
                d.rounded_rectangle((X, Y, X + w, Y + f.size + 22), radius=14, fill=WHITE, outline=col, width=4)
                d.text((X + w / 2, Y + (f.size + 22) / 2), n, font=f, fill=INK, anchor="mm")


def frame_table(data, shown):
    img = Image.new("RGB", (W, H), WHITE)
    header(ImageDraw.Draw(img), data["short"])
    table(img, data, shown)
    return img


def frame_cover(data):
    img = Image.new("RGB", (W, H), (236, 226, 246))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 180, W - 60, 1560), radius=80, fill=WHITE)
    f = font(44, "ExtraBold")
    label = f"{data['industry']}業界"
    d.rounded_rectangle((130, 260, 130 + f.getlength(label) + 64, 334), radius=37, fill=INK)
    d.text((162, 297), label, font=f, fill=WHITE, anchor="lm")
    y = 410
    for t, size in (("入ったら", 120), ("*勝ち組！*", 170), (f"{data['short']}", 120), ("企業ランキング", 110)):
        f = font(size)
        while f.getlength(t.replace("*", "")) > 860:
            f = font(f.size - 6)
        draw_rich(d, 130, y, t, f, 860, 0)
        y += f.size + 26
    paste_art(img, str(ASSETS / "scene_shudan_mensetsu.png"), W / 2, 1300, 760, 360)
    d.text((W / 2, 1500), "最後まで見てね", font=font(48, "ExtraBold"), fill=BLUE, anchor="mm")
    return img


def frame_end(data):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    draw_rich(d, W / 2, 230, data["point"], font(48), 1020, 22, align="center")
    paste_art(img, str(ASSETS / "scene_online_mensetsu.png"), W / 2, 830, 700, 440)
    d.rectangle((0, 1110, W, 1360), fill=CREAM)
    draw_rich(d, W / 2, 1145, "ランクより「自分に合うか」。\n*無料*で一緒に考えます", font(64), 980, 24, align="center")
    f = font(60)
    t = "DMで「相談」と送ってね"
    tw = f.getlength(t)
    d.rounded_rectangle((W / 2 - tw / 2 - 40, 1410, W / 2 + tw / 2 + 40, 1520), radius=24, outline=INK, width=5, fill=WHITE)
    draw_rich(d, W / 2, 1435, "DMで「*相談*」と送ってね", f, 1000, 0, align="center")
    return img


def caption(data):
    lines = [f"【入ったら勝ち組！】{data['short']}企業ランキング", ""]
    for t in data["tiers"]:
        lines.append(f"{t['rank']}：" + "、".join(t["companies"]))
    lines += [
        "",
        DISCLAIMER + "。会社の良しあしではありません。",
        "",
        data["point"].replace("\n", ""),
        "",
        "どの会社が自分に合うか迷ったら、DMで「相談」と送ってね💌",
        "就活の相談に無料でのっています（Googleミートでオンライン）",
        "",
        f"#28卒 #就活 #就活生 #業界研究 #企業研究 #{data['short'].replace('・', ' #')} #企業ランキング",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("post")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    data = json.load(open(args.post, encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    n = len(data["tiers"])
    frames = [(frame_cover(data), 2.5)]
    for k in range(1, n + 1):
        frames.append((frame_table(data, k), 5.5 if k == n else 1.7))
    frames.append((frame_end(data), 4.0))

    lst = []
    for i, (im, sec) in enumerate(frames, 1):
        p = out / f"{i:02d}.jpg"
        im.save(p, quality=92)
        lst.append(f"file '{p.name}'\nduration {sec}")
    lst.append(f"file '{len(frames):02d}.jpg'")
    (out / "frames.txt").write_text("\n".join(lst) + "\n")
    frames[n][0].save(out / "cover.jpg", quality=92)  # 表紙は全体が見えるコマにする
    (out / "caption.txt").write_text(caption(data), encoding="utf-8")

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
    print(f"できました: {out / 'reel.mp4'}（{total:.1f}秒）")


if __name__ == "__main__":
    main()
