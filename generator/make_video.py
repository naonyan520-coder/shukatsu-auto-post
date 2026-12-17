"""台本JSONから縦型動画（1080x1920, mp4）を作る。

使い方:
  python generator/make_video.py generator/scripts/sample_es.json -o output/sample.mp4

音声は VOICEVOX ENGINE（http://localhost:50021）で合成する。
--silent を付けると音声なしで、見た目の確認用動画を作る。
"""

import argparse
import json
import subprocess
import tempfile
import urllib.parse
import urllib.request
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
HERE = Path(__file__).resolve().parent
FONT_BOLD = HERE / "fonts" / "MPLUSRounded1c-ExtraBold.ttf"
FONT_REG = HERE / "fonts" / "MPLUSRounded1c-Bold.ttf"
CHARACTER = HERE / "assets" / "character.jpg"

NAVY = (14, 32, 64)
ACCENT = (255, 214, 64)
WHITE = (255, 255, 255)
INK = (24, 34, 54)
PAD_SECONDS = 0.35  # 各場面の後ろに入れる間


# ---------- 音声 ----------

def vv_request(base, path, params, body=None):
    url = f"{base}{path}?{urllib.parse.urlencode(params)}"
    data = json.dumps(body).encode() if body is not None else b""
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as res:
        return res.read()


def find_speaker_id(base, name, style="ノーマル"):
    with urllib.request.urlopen(f"{base}/speakers", timeout=60) as res:
        speakers = json.load(res)
    for sp in speakers:
        if sp["name"] == name:
            for st in sp["styles"]:
                if st["name"] == style:
                    return st["id"]
            return sp["styles"][0]["id"]
    raise SystemExit(f"VOICEVOXに話者「{name}」が見つかりません")


def synthesize(base, speaker_id, text, out_path):
    query = json.loads(vv_request(base, "/audio_query", {"text": text, "speaker": speaker_id}))
    query["speedScale"] = 1.15
    query["postPhonemeLength"] = PAD_SECONDS
    wav = vv_request(base, "/synthesis", {"speaker": speaker_id}, query)
    out_path.write_bytes(wav)


def wav_seconds(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


# ---------- 画像 ----------

def font(path, size):
    return ImageFont.truetype(str(path), size)


def wrap(draw, text, fnt, max_width):
    """日本語を1文字ずつ見て、幅に収まるように改行する（明示の\\nも尊重）。"""
    lines = []
    for para in text.split("\n"):
        line = ""
        for ch in para:
            if draw.textlength(line + ch, font=fnt) > max_width and line:
                lines.append(line)
                line = ch
            else:
                line += ch
        lines.append(line)
    return lines


def draw_lines(draw, lines, fnt, x_center, y, fill, spacing=1.35, stroke=0, stroke_fill=None):
    size = fnt.size
    for line in lines:
        draw.text((x_center, y), line, font=fnt, fill=fill, anchor="ma",
                  stroke_width=stroke, stroke_fill=stroke_fill)
        y += int(size * spacing)
    return y


def background():
    img = Image.new("RGB", (W, H), NAVY)
    top, bottom = (16, 44, 92), (30, 120, 150)
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(W):
            px[x, y] = c
    return img


def character_layer():
    """イラストの上半身を下部に配置する。"""
    src = Image.open(CHARACTER).convert("RGB")
    sw, sh = src.size
    crop = src.crop((0, int(sh * 0.08), sw, int(sh * 0.08) + int(sw * 0.95)))
    target_w = W
    crop = crop.resize((target_w, int(crop.height * target_w / crop.width)), Image.LANCZOS)
    # 上端をなじませるマスク
    mask = Image.new("L", crop.size, 255)
    md = ImageDraw.Draw(mask)
    fade = 180
    for y in range(fade):
        md.line([(0, y), (crop.width, y)], fill=int(255 * y / fade))
    return crop, mask


def render_frame(script, seg, index, total, base_img, char_img, char_mask, credit):
    img = base_img.copy()
    img.paste(char_img, (0, H - char_img.height), char_mask)
    d = ImageDraw.Draw(img)

    # ラベル
    label_font = font(FONT_BOLD, 40)
    label = script.get("label", "")
    if label:
        lw = d.textlength(label, font=label_font)
        x0, y0 = (W - lw) / 2 - 32, 150
        d.rounded_rectangle([x0, y0, x0 + lw + 64, y0 + 70], radius=35, fill=ACCENT)
        d.text((W / 2, y0 + 12), label, font=label_font, fill=INK, anchor="ma")

    # タイトル
    title_font = font(FONT_BOLD, 76)
    lines = wrap(d, script["title"], title_font, W - 120)
    y = draw_lines(d, lines, title_font, W / 2, 250, WHITE, stroke=6, stroke_fill=NAVY)

    # カード
    card_top = y + 40
    head_font = font(FONT_BOLD, 64)
    body_font = font(FONT_REG, 46)
    inner_w = W - 200
    head_lines = wrap(d, seg["heading"], head_font, inner_w)
    body_lines = wrap(d, seg["body"], body_font, inner_w) if seg.get("body") else []
    card_h = 70 + len(head_lines) * int(64 * 1.35)
    if body_lines:
        card_h += 30 + len(body_lines) * int(46 * 1.5)
    card_h += 50

    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle([70, card_top + 14, W - 70, card_top + card_h + 14], radius=40, fill=120)
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    img.paste((0, 0, 0), (0, 0), shadow)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([70, card_top, W - 70, card_top + card_h], radius=40, fill=WHITE)

    y = draw_lines(d, head_lines, head_font, W / 2, card_top + 60, INK)
    if body_lines:
        d.line([(160, y + 6), (W - 160, y + 6)], fill=ACCENT, width=6)
        draw_lines(d, body_lines, body_font, W / 2, y + 36, INK, spacing=1.5)

    # 進行ドット
    dot_y = card_top + card_h + 50
    for i in range(total):
        cx = W / 2 + (i - (total - 1) / 2) * 44
        r = 12 if i == index else 8
        d.ellipse([cx - r, dot_y - r, cx + r, dot_y + r], fill=ACCENT if i == index else (255, 255, 255, 140))

    # クレジット（VOICEVOXの利用規約で必要）
    if credit:
        cf = font(FONT_REG, 30)
        d.text((W - 40, 60), credit, font=cf, fill=WHITE, anchor="ra", stroke_width=3, stroke_fill=NAVY)
    return img


# ---------- 合成 ----------

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("-o", "--out", default="output/video.mp4")
    ap.add_argument("--voicevox", default="http://localhost:50021")
    ap.add_argument("--silent", action="store_true", help="音声なしで見た目だけ確認する")
    args = ap.parse_args()

    script = json.loads(Path(args.script).read_text(encoding="utf-8"))
    segs = script["segments"]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    speaker = script.get("speaker", "春日部つむぎ")
    credit = "" if args.silent else f"VOICEVOX:{speaker}"
    speaker_id = None if args.silent else find_speaker_id(args.voicevox, speaker)

    base_img = background()
    char_img, char_mask = character_layer()

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        parts = []
        for i, seg in enumerate(segs):
            png = tmp / f"{i:02d}.png"
            render_frame(script, seg, i, len(segs), base_img, char_img, char_mask, credit).save(png)
            wav = tmp / f"{i:02d}.wav"
            if args.silent:
                secs = max(2.5, len(seg["narration"]) * 0.13)
                run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{secs:.2f}", str(wav)])
            else:
                synthesize(args.voicevox, speaker_id, seg["narration"], wav)
            secs = wav_seconds(wav)
            part = tmp / f"{i:02d}.mp4"
            run(["ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(png), "-i", str(wav),
                 "-t", f"{secs:.3f}", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", str(part)])
            parts.append(part)
            print(f"場面{i + 1}: {secs:.1f}秒")

        listfile = tmp / "list.txt"
        listfile.write_text("".join(f"file '{p}'\n" for p in parts))
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listfile), "-c", "copy",
             "-movflags", "+faststart", str(out)])
    print(f"完成: {out}")


if __name__ == "__main__":
    main()
