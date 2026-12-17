"""業界別「入ったら勝ち組！企業ランキング」リール（縦型動画・炎の効果音つき）を作る。

使い方:
    python generator/make_ranking.py generator/rankings/queue/01_shosha.json -o output/ranking/01_shosha

Aランクから順に1段ずつ公開 → 全体を表示 → 「どこ狙い？」の案内 の動画にする。
ランクの絵はユーザーが描いた rank_*.png（神・SSS・S・A）。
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
from fire_sfx import make_fire  # noqa: E402
from make_carousel import INK, RED, WHITE, draw_rich, font, paste_art  # noqa: E402

W, H = 1080, 1920
ASSETS = Path(__file__).parent / "assets"
BG = (255, 226, 92)
RANK = {  # ランク → (絵, 札の色)
    "GOD": ("rank_god", (205, 150, 20)),
    "SSS": ("rank_sss", (220, 60, 60)),
    "S": ("rank_s", (225, 165, 30)),
    "A": ("rank_a", (70, 120, 200)),
}
TOP, BOTTOM = 420, 1600  # 表の上端・下端（下はインスタの文字に隠れないように空ける）


def outlined(d, xy, text, f, fill, stroke=INK, width=10):
    d.text(xy, text, font=f, fill=fill, anchor="mm", stroke_width=width, stroke_fill=stroke)


def header(d, short, title="入ったら勝ち組！"):
    outlined(d, (W / 2, 140), title, font(96), RED, WHITE, 12)
    f = font(104)
    t = f"{short}企業ランキング"
    while f.getlength(t) > 1000:
        f = font(f.size - 6)
    outlined(d, (W / 2, 275), t, f, WHITE, INK, 12)
    d.text((W / 2, 375), "※独断と偏見です", font=font(34, "ExtraBold"), fill=INK, anchor="mm")


def chips_layout(names, f, max_w, gap=16, pad=20):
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
    left_w = 300
    for i, t in enumerate(tiers):
        y0 = TOP + i * rh
        y1 = y0 + rh - 16
        art, col = RANK[t["rank"]]
        d.rounded_rectangle((30, y0, 30 + left_w, y1), radius=30, fill=WHITE, outline=INK, width=5)
        paste_art(img, str(ASSETS / f"{art}.png"), 30 + left_w / 2, (y0 + y1) / 2, left_w - 24, y1 - y0 - 16)
        bx0, bx1 = 30 + left_w + 14, W - 30
        d.rounded_rectangle((bx0, y0, bx1, y1), radius=30, fill=WHITE, outline=INK, width=5)
        if i < len(tiers) - shown:
            outlined(d, ((bx0 + bx1) / 2, (y0 + y1) / 2), "？？？", font(110), (255, 236, 160), INK, 8)
            continue
        max_w = bx1 - bx0 - 40
        for size in range(60, 24, -2):
            f = font(size, "Black")
            chips, th = chips_layout(t["companies"], f, max_w)
            if th <= (y1 - y0) - 40 and max(c[3] for c in chips) <= max_w:
                break
        cy = y0 + ((y1 - y0) - th) / 2
        rows = {}
        for x, y, n, w in chips:
            rows.setdefault(y, []).append((x, n, w))
        for y, items in rows.items():
            rw = items[-1][0] + items[-1][2]
            ox = bx0 + 20 + (max_w - rw) / 2
            for x, n, w in items:
                X, Y = ox + x, cy + y
                d.rounded_rectangle((X, Y, X + w, Y + f.size + 20), radius=16, fill=col)
                d.text((X + w / 2, Y + (f.size + 20) / 2), n, font=f, fill=WHITE, anchor="mm")


def frame_table(data, shown):
    img = Image.new("RGB", (W, H), BG)
    header(ImageDraw.Draw(img), data["short"], data.get("title", "入ったら勝ち組！"))
    table(img, data, shown)
    return img


def frame_end(data):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    outlined(d, (W / 2, 250), "あなたはどこ狙い？", font(100), WHITE, INK, 12)
    outlined(d, (W / 2, 400), "コメントで教えて！", font(80), RED, WHITE, 10)
    d.rounded_rectangle((180, 520, W - 180, 1180), radius=60, fill=WHITE, outline=INK, width=6)
    paste_art(img, str(ASSETS / "rank_god.png"), W / 2, 850, 600, 600)
    d.rounded_rectangle((90, 1230, W - 90, 1480), radius=40, fill=WHITE, outline=INK, width=6)
    draw_rich(d, W / 2, 1265, "神ランクをめざすなら\nDMで「*相談*」と送ってね", font(60), 880, 24, align="center")
    return img


def caption(data):
    lines = [f"【{data.get('title', '入ったら勝ち組！')}】{data['short']}企業ランキング", "あなたはどこ狙い？コメントで教えて👀", ""]
    label = {"GOD": "神"}
    for t in data["tiers"]:
        lines.append(f"{label.get(t['rank'], t['rank'])}ランク：" + "、".join(t["companies"]))
    lines += [
        "",
        "※就活生の人気と入りにくさをもとにした独断と偏見です。会社の良しあしではありません。" if data.get("industry") != "ネタ" else "※SNSや就活生のウワサをもとにしたネタです。独断と偏見なので本気にしないでね。",
        "",
        "本気で狙いたい会社があるなら、DMで「相談」と送ってね💌",
        "就活の相談に無料でのっています（Googleミートでオンライン）",
        "",
        "#28卒 #就活 #就活生 #業界研究 #企業研究 #企業ランキング" + ("" if data.get("industry") == "ネタ" else f" #{data['short'].replace('・', ' #')}"),
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("post")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--silent", action="store_true", help="音なし（アプリで流行りの曲を付けて投稿する用）")
    args = ap.parse_args()
    data = json.load(open(args.post, encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    n = len(data["tiers"])
    frames = [(frame_table(data, k), 6.0 if k == n else 1.6) for k in range(1, n + 1)]
    frames.append((frame_end(data), 3.5))

    lst = []
    for i, (im, sec) in enumerate(frames, 1):
        p = out / f"{i:02d}.jpg"
        im.save(p, quality=92)
        lst.append(f"file '{p.name}'\nduration {sec}")
    lst.append(f"file '{len(frames):02d}.jpg'")
    (out / "frames.txt").write_text("\n".join(lst) + "\n")
    frames[n - 1][0].save(out / "cover.jpg", quality=92)  # 表紙は全体が見えるコマ
    (out / "caption.txt").write_text(caption(data), encoding="utf-8")

    total = sum(s for _, s in frames)
    # ランクが出るたびに「ごぉーっ」。上のランクほど大きく長く
    events, t = [], 0.0
    for k in range(n):
        strength = 0.45 + 0.55 * k / max(1, n - 1)
        events.append((t, strength, 5.0 if k == n - 1 else 1.5))
        t += frames[k][1]
    vargs = ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-profile:v", "high", "-crf", "20",
             "-preset", "veryfast", "-movflags", "+faststart", "-t", str(total), str(out / "reel.mp4")]
    if args.silent:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", str(out / "frames.txt"), "-an", *vargs], check=True)
        note = "音なし"
    else:
        sfx = out / "fire.m4a"
        make_fire(sfx, events, total)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", str(out / "frames.txt"), "-i", str(sfx), "-map", "0:v", "-map", "1:a",
                        "-c:a", "aac", "-b:a", "128k", *vargs], check=True)
        sfx.unlink()
        note = "炎の効果音つき"
    (out / "frames.txt").unlink()
    print(f"できました: {out / 'reel.mp4'}（{total:.1f}秒・{note}）")

if __name__ == "__main__":
    main()
