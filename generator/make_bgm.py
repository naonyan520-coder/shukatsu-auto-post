"""リール用のBGMを作る（自作の音なので著作権の心配なし）。

使い方:
    python generator/make_bgm.py   # generator/assets/bgm.m4a ができる（ffmpeg が必要）

ゆったりしたローファイ風：4つのコード（Fmaj7→Em7→Dm7→Cmaj7）をくり返し、
やわらかいキック・ハイハットを重ねる。長さ64秒。
"""
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 84
BEAT = 60 / BPM
BAR = BEAT * 4
BARS = 22  # 約63秒
rng = np.random.default_rng(7)


def note(freq, dur, amp=0.2):
    t = np.arange(int(SR * dur)) / SR
    # エレピ風：基音＋倍音、ゆっくり減衰
    wave_ = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(4 * np.pi * freq * t) + 0.12 * np.sin(6 * np.pi * freq * t)
    env = np.exp(-t * 1.6) * np.minimum(1, t * 80)
    return amp * wave_ * env


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


CHORDS = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]  # Fmaj7 Em7 Dm7 Cmaj7
MELODY = [72, None, 69, 67, None, 64, 67, None]  # 8分音符のゆるいフレーズ

total = np.zeros(int(SR * BAR * BARS) + SR * 3)


def add(sig, at):
    i = int(at * SR)
    total[i:i + len(sig)] += sig[: len(total) - i]


for b in range(BARS):
    t0 = b * BAR
    ch = CHORDS[b % 4]
    for k, n in enumerate(ch):
        add(note(midi(n), BAR * 1.1, 0.09), t0 + k * 0.012)
    add(note(midi(ch[0] - 12), BAR, 0.16), t0)  # ベース
    if b >= 2:
        for k, m in enumerate(MELODY):
            if m is not None and (b % 2 == 0 or k < 4):
                add(note(midi(m + (0 if b % 4 < 2 else -2)), BEAT * 0.9, 0.05), t0 + k * BEAT / 2)
    if b >= 1:
        for beat in range(4):
            tb = t0 + beat * BEAT
            if beat in (0, 2):  # キック
                t = np.arange(int(SR * 0.25)) / SR
                add(0.35 * np.sin(2 * np.pi * (55 + 60 * np.exp(-t * 30)) * t) * np.exp(-t * 14), tb)
            for half in (0, 0.5):  # ハイハット
                t = np.arange(int(SR * 0.05)) / SR
                add(0.025 * rng.standard_normal(len(t)) * np.exp(-t * 90), tb + half * BEAT)

# 最後はフェードアウト、全体を整える
fade = int(SR * 4)
total[-fade:] *= np.linspace(1, 0, fade)
total /= np.max(np.abs(total)) * 1.25
pcm = (total * 32767).astype(np.int16)

out_dir = Path(__file__).parent / "assets"
tmp = out_dir / "bgm.wav"
with wave.open(str(tmp), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-c:a", "aac", "-b:a", "128k", str(out_dir / "bgm.m4a")], check=True)
tmp.unlink()
print("できました:", out_dir / "bgm.m4a")
