"""炎が「ごぉーーっ」と燃え上がる効果音を合成する（自作の音なので著作権の心配なし）。

make_fire(path, events, total)
    events: [(開始秒, 強さ0〜1, 長さ秒), ...]  ランクが出るたびに鳴らす
    total: 動画の長さ（秒）
"""
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100


def _band_noise(n, lo, hi, rng, tilt=1.0):
    """lo〜hi Hz の帯域のノイズ（低い音ほど強い）。"""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    mask = ((f > lo) & (f < hi)) / np.maximum(f, 1) ** (0.5 * tilt)
    x = np.fft.irfft(spec * mask, n)
    return x / (np.abs(x).max() + 1e-9)


def _roar(dur, strength, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    body = _band_noise(n, 40, 1400, rng, tilt=1.2)           # ごぉー の太い音
    hiss = _band_noise(n, 1500, 6000, rng, tilt=0.3) * 0.25  # しゅー の成分
    # ゆらぎ（炎のうねり）
    wob = 1 + 0.35 * np.sin(2 * np.pi * (3 + 2 * rng.random()) * t + rng.random() * 6)
    atk = min(0.25, dur / 4)
    env = np.minimum(1, t / atk) * np.exp(-np.maximum(0, t - atk) * (2.2 / dur))
    x = (body + hiss) * wob * env
    # ぱちぱち
    k = int(dur * 18 * strength)
    for p in rng.integers(0, n - 400, size=max(k, 1)):
        L = rng.integers(60, 300)
        x[p:p + L] += rng.standard_normal(L) * np.exp(-np.arange(L) / 40) * 0.25 * env[p]
    return x * strength


def make_fire(path, events, total, seed=7):
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    out = np.zeros(n)
    bed = _band_noise(n, 60, 900, rng, tilt=1.0) * 0.05  # うっすら燃え続ける音
    out += bed
    for start, strength, dur in events:
        s = int(start * SR)
        r = _roar(dur, strength, rng)
        e = min(n, s + len(r))
        out[s:e] += r[: e - s]
    fade = int(1.5 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    out = np.tanh(out / (np.percentile(np.abs(out), 99.5) + 1e-9) * 1.3)  # 音圧を上げてごぉーを太く
    out = out / (np.abs(out).max() + 1e-9) * 0.9
    wav = Path(path).with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "aac", "-b:a", "128k", str(path)], check=True)
    wav.unlink()


if __name__ == "__main__":
    make_fire("fire_test.m4a", [(0, 0.5, 1.3), (1.6, 0.6, 1.3), (3.2, 0.85, 2.0), (4.8, 1.0, 3.5)], 10)
    print("fire_test.m4a")
