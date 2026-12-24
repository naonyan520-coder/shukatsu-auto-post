"""写真背景の投稿（インスタ・TikTok共通）を作る。

表紙：自然な写真＋黒い帯に白い文字（顔に文字をかけない）。
中のページ：同じ写真をぼかした背景に、黒い帯の見出しと白い文字。
generator/posts/queue/*.json（v2 形式）をそのまま読み、各スライドの中身を写真スタイルに置きかえる。

使い方: python generator/make_photo_post.py <投稿.json> -o <出力フォルダ>
"""
import argparse, hashlib, json, re
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from fontTools.ttLib import TTFont

ROOT = Path(__file__).parent
FONT = ROOT / 'fonts' / 'NotoSansJP-VF.ttf'
PHOTOS = ROOT / 'photos'
W, H = 1080, 1350
_WT = {'Regular': 400, 'Medium': 500, 'Bold': 700}
_fc = {}
def F(size, w='Regular'):
    k = (size, w)
    if k not in _fc:
        f = ImageFont.truetype(str(FONT), size); f.set_variation_by_axes([_WT[w]]); _fc[k] = f
    return _fc[k]
CMAP = TTFont(str(FONT)).getBestCmap()
EMO = ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', 109) if Path('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf').exists() else None
_ec = {}
REC = []   # 飾りを付けるため、置いた見出し・一言の場所を記録する

def plain(s): return s.replace('*', '')

def emo_img(ch, size):
    k = (ch, size)
    if k not in _ec:
        t = Image.new('RGBA', (160, 160), (0, 0, 0, 0))
        if EMO: ImageDraw.Draw(t).text((10, 10), ch, font=EMO, embedded_color=True)
        bb = t.getbbox(); t = t.crop(bb) if bb else t
        r = size / max(t.size); _ec[k] = t.resize((max(1, round(t.width*r)), max(1, round(t.height*r))), Image.LANCZOS)
    return _ec[k]

def tokens(s):
    out = []; i = 0
    while i < len(s):
        ch = s[i]; nxt = s[i+1] if i+1 < len(s) else ''
        if ord(ch) in CMAP and ch not in '‼❌⭕☑✅' and nxt != '\ufe0f':
            out.append(('t', ch)); i += 1
        else:
            j = i+1
            while j < len(s) and (s[j] in '\ufe0f\u200d' or 0x1F3FB <= ord(s[j]) <= 0x1F3FF or s[j-1] == '\u200d'): j += 1
            if EMO: out.append(('e', s[i:j]))
            i = j
    return out

def tlen(d, s, f): return sum(d.textlength(c, font=f) if k == 't' else f.size*1.08 for k, c in tokens(s))

def draw_line(img, s, f, x, y, fill, shadow=False):
    d = ImageDraw.Draw(img)
    for k, c in tokens(s):
        if k == 't':
            if shadow: d.text((x+1, y+2), c, font=f, fill=(0, 0, 0))
            d.text((x, y), c, font=f, fill=fill); x += d.textlength(c, font=f)
        else:
            e = emo_img(c, int(f.size*0.98)); img.paste(e, (int(x+2), int(y+f.size*0.12)), e); x += f.size*1.08

def wrap(d, text, f, maxw):
    res = []
    for para in text.split('\n'):
        cur = ''
        for ch in para:
            if tlen(d, cur+ch, f) > maxw and cur:
                if ch in '、。」）！？ーっ…!': cur += ch; continue
                res.append(cur); cur = ch
            else: cur += ch
        res.append(cur)
    return res

# ---------- 部品（img が None なら高さだけ計る） ----------
def b_lines(img, d, text, f, y, fill='white', lh=1.32, maxw=960, align='c'):
    ls = wrap(d, plain(text), f, maxw); step = int(f.size*lh)
    bw = max([tlen(d, l, f) for l in ls] + [1])
    if img is not None:
        REC.append(('lines', ((W-bw)/2, y, (W+bw)/2, y+step*len(ls))))
        for l in ls:
            w = tlen(d, l, f); x = (W-w)/2 if align == 'c' else (W-bw)/2
            draw_line(img, l, f, x, y, fill, True); y += step
        return y
    return y + step*len(ls)

def b_strip(img, d, text, y, size):
    text = plain(text)
    if '\n' not in text:   # 1行に入るまで小さくし、だめなら区切りのいい所で2行に
        while size > 36 and tlen(d, text, F(size)) > 900: size -= 2
        if tlen(d, text, F(size)) > 900:
            mid = len(text)//2; cut = None
            for off in range(len(text)//2):
                for c in (mid+off, mid-off):
                    if 0 < c < len(text) and (text[c-1] in ' 、。！？」）' or text[c] in '「（'): cut = c; break
                if cut: break
            cut = cut or mid; text = text[:cut].rstrip() + '\n' + text[cut:].lstrip()
    f = F(size); ls = wrap(d, text, f, 900); step = int(size*1.36)
    bw = max(tlen(d, l, f) for l in ls) + 44; h = step*len(ls) + 18
    if img is not None:
        x0 = (W-bw)/2; ImageDraw.Draw(img).rectangle((x0, y, x0+bw, y+h), fill=(10, 10, 10))
        REC.append(('strip', (x0, y, x0+bw, y+h)))
        ty = y+10
        for l in ls: draw_line(img, l, f, (W-tlen(d, l, f))/2, ty, 'white'); ty += step
    return y+h

def b_card(img, d, text, y, size, head=None):
    """白いメモ用紙（ESの例文や企業データ）。"""
    f = F(size); fh = F(size+4, 'Bold'); x0, x1 = 110, W-110; pad = 40
    ls = wrap(d, plain(text), f, x1-x0-2*pad); step = int(size*1.6)
    h = pad*2 + step*len(ls) + (int(fh.size*1.8) if head else 0)
    if img is not None:
        dd = ImageDraw.Draw(img); dd.rectangle((x0, y, x1, y+h), fill='white')
        ty = y+pad
        if head:
            dd.text((x0+pad, ty), plain(head), font=fh, fill=(30, 30, 30)); ty += int(fh.size*1.8)
        for l in ls: draw_line(img, l, f, x0+pad, ty, (50, 50, 50)); ty += step
    return y+h

def b_company(img, d, c, y):
    x0, x1 = 110, W-110; h = 150
    if img is not None:
        dd = ImageDraw.Draw(img); dd.rectangle((x0, y, x1, y+h), fill='white')
        dd.text((x0+30, y+18), f"{c['no']}  {c['name']}", font=F(40, 'Bold'), fill=(25, 25, 25))
        tag = c.get('tag', ''); dd.text((x1-30-dd.textlength(tag, font=F(26)), y+28), tag, font=F(26), fill=(120, 120, 120))
        dd.text((x0+30, y+78), f"平均年収 {c['pay']}万円　勤続 {c['years']}年", font=F(32, 'Medium'), fill=(200, 40, 70))
        dd.text((x0+30, y+118), c.get('sub', ''), font=F(22), fill=(110, 110, 110))
    return y+h

# ---------- スライドの中身を部品の並びにする ----------
def blocks_for(s, caption_hook):
    t = s.get('type'); B = []
    if t in ('v2cover', 'cover'):
        parts = [plain(l['t']) for l in s.get('lines', [])]
        best = None   # 元の改行位置で2行に分け、長さがそろう分け方を選ぶ
        for k in range(1, max(2, len(parts))):
            a, b = ''.join(parts[:k]), ''.join(parts[k:])
            if best is None or abs(len(a)-len(b)) < abs(len(best[0])-len(best[1])): best = (a, b)
        title = '\n'.join(x for x in best if x)
        B.append(('strip', title, 56))
        if s.get('label'): B.append(('cap', f"＼＼{plain(s['label'])}！／／", 30))
        if s.get('sub'): B.append(('cap', plain(s['sub']).replace('\n', ' '), 28))
    elif t == 'v2list':
        B.append(('strip', s['title'], 44)); B.append(('gap', 24))
        B.append(('list', '\n'.join('・'+plain(i) for i in s['items']), 34))
        if s.get('footer'): B.append(('gap', 16)); B.append(('cap', s['footer'], 30))
    elif t == 'v2point':
        if s.get('no') and not re.fullmatch(r'\d+', str(s['no'])): B.append(('cap', f"＼ {plain(s['no'])} ／", 28))
        B.append(('strip', plain(s['heading']).replace('\n', ' '), 44)); B.append(('gap', 20))
        if s.get('voice'): B.append(('cap', s['voice'], 30)); B.append(('gap', 10))
        if s.get('point'): B.append(('list', s['point'], 34))
    elif t == 'v2compare':
        B.append(('strip', plain(s['heading']).replace('\n', ' '), 44)); B.append(('gap', 24))
        B.append(('text', '❌ ' + plain(s['ng']), 34)); B.append(('gap', 8))
        B.append(('text', '⭕ ' + plain(s['ok']), 34)); B.append(('gap', 16))
        if s.get('why'): B.append(('cap', s['why'], 30))
    elif t == 'v2es':
        if s.get('tag'): B.append(('cap', f"＼ {plain(s['tag'])} ／", 28))
        B.append(('strip', s.get('head', ''), 42)); B.append(('gap', 16))
        B.append(('card', s['text'], 28, None))
        if s.get('memo'): B.append(('gap', 12)); B.append(('cap', s['memo'], 30))
    elif t == 'v2company':
        B.append(('strip', plain(s.get('head', '')) + (f"（{s['label']}）" if s.get('label') else ''), 42)); B.append(('gap', 20))
        for c in s['companies']: B.append(('company', c)); B.append(('gap', 14))
        if s.get('say'): B.append(('cap', s['say'], 30))
        if s.get('src'): B.append(('gap', 34)); B.append(('src', s['src'], 20))
    elif t in ('v2cta', 'cta'):
        B.append(('strip', '迷ったらDMで「相談」って送ってね🤍', 42)); B.append(('gap', 30))
        B.append(('text', 'ES・面接・自己分析、なんでもOK\n無料で、オンライン（Googleミート）で\n一緒に考えるよ', 36))
        B.append(('gap', 30)); B.append(('cap', '@whiteshukatsu をフォローすると\n毎日の投稿で選考の準備が進むよ', 30))
    else:   # 古い形式：見出しと本文だけ拾う
        head = s.get('title') or s.get('heading') or s.get('head') or ''
        body = s.get('box') or s.get('text') or '\n'.join(s.get('items', [])) or '\n'.join(p if isinstance(p, str) else p['t'] for p in s.get('paras', []))
        if head: B.append(('strip', plain(head).replace('\n', ' '), 44)); B.append(('gap', 20))
        if body: B.append(('text', body, 34))
    return B

def layout(img, B, y, scale):
    d = ImageDraw.Draw(img if img is not None else Image.new('RGB', (W, H)))
    for b in B:
        k = b[0]
        if k == 'gap': y += int(b[1]*scale); continue
        sz = max(18, int(b[2]*scale)) if len(b) > 2 and isinstance(b[2], int) else None
        if img is not None and k in ('cap', 'text', 'list'): REC.append(('kind', k))
        if k == 'strip': y = b_strip(img, d, b[1], y, min(sz, b[2])) + 14
        elif k == 'cap': y = b_lines(img, d, b[1], F(sz), y) + 10
        elif k == 'text': y = b_lines(img, d, b[1], F(sz), y, lh=1.4) + 10
        elif k == 'src': y = b_lines(img, d, b[1], F(sz), y) + 6
        elif k == 'list':   # 1項目が折り返さない大きさまで小さくする
            while sz > 26 and any(len(wrap(d, plain(t), F(sz), 940)) > 1 for t in b[1].split('\n')): sz -= 1
            y = b_lines(img, d, b[1], F(sz), y, lh=1.45, align='b', maxw=940) + 10
        elif k == 'card': y = b_card(img, d, b[1], y, sz, b[3]) + 10
        elif k == 'company': y = b_company(img, d, b[1], y)
    return y


# ---------- ペン書き風のピンクの飾り ----------
import math, random
PENS = [(255, 128, 170, 235), (255, 214, 90, 235), (120, 200, 255, 235), (130, 225, 190, 235), (190, 160, 255, 235)]   # ピンク・黄色・水色・ミント・ラベンダー
PEN = [PENS[0]]
def _pen(dr, pts, w):
    c = PEN[0]
    dr.line([(x*2, y*2) for x, y in pts], fill=c, width=w*2, joint='curve')
    for x, y in (pts[0], pts[-1]): dr.ellipse((x*2-w, y*2-w, x*2+w, y*2+w), fill=c)
def ink(rnd, k):
    PEN[0] = PENS[(k + rnd.randrange(len(PENS))) % len(PENS)] if k >= 0 else PENS[0]

def pen_oval(dr, box, rnd, pad=26):
    x0, y0, x1, y1 = box; cx, cy = (x0+x1)/2, (y0+y1)/2; rx, ry = (x1-x0)/2+pad, (y1-y0)/2+pad*0.8
    a0 = rnd.uniform(0, 1); pts = []
    for i in range(70):   # 1周と少し、少しずつずれる手書きの丸
        t = a0 + i/60*2*math.pi; k = 1 + 0.035*math.sin(3*t+a0) + i*0.0012
        pts.append((cx + rx*k*math.cos(t), cy + ry*k*math.sin(t)))
    _pen(dr, pts, 5)

def pen_under(dr, box, rnd):
    x0, y0, x1, y1 = box; y = y1+12; pts = []
    for i in range(41):
        x = x0-10 + (x1-x0+20)*i/40; pts.append((x, y + 4*math.sin(i/3.5) + i*0.12))
    _pen(dr, pts, 4)

def pen_heart(dr, cx, cy, r):
    pts = []
    for i in range(61):
        t = i/60*2*math.pi
        pts.append((cx + r*math.sin(t)**3, cy - r*(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))/16))
    _pen(dr, pts, 4)

def pen_spark(dr, cx, cy, r):
    for a in (0, math.pi/2):
        _pen(dr, [(cx - r*math.cos(a), cy - r*math.sin(a)), (cx + r*math.cos(a), cy + r*math.sin(a))], 3)
    _pen(dr, [(cx-r*0.45, cy-r*0.45), (cx+r*0.45, cy+r*0.45)], 2); _pen(dr, [(cx-r*0.45, cy+r*0.45), (cx+r*0.45, cy-r*0.45)], 2)

def pen_arrow(dr, x, y0, y1):
    pts = [(x + 8*math.sin(i/4), y0 + (y1-y0)*i/20) for i in range(21)]
    _pen(dr, pts, 4); _pen(dr, [(x-16, y1-20), pts[-1], (x+16, y1-18)], 4)

def decorate(img, rec, cover, seed):
    rnd = random.Random(seed); base = seed
    lay = Image.new('RGBA', (W*2, H*2), (0, 0, 0, 0)); dr = ImageDraw.Draw(lay)
    boxes = []; kind = None
    for r in rec:
        if r[0] == 'kind': kind = r[1]; continue
        boxes.append((r[0], kind, r[1])); kind = None
    strips = [b for t, k, b in boxes if t == 'strip']
    caps = [b for t, k, b in boxes if t == 'lines' and k == 'cap']
    if strips:
        x0, y0, x1, y1 = strips[0]
        ink(rnd, base+1); pen_spark(dr, x1+34, y0+6, 20); ink(rnd, base+2); pen_spark(dr, x1+64, y0+40, 11)   # 見出しのはしにキラキラ
        ink(rnd, base+3)
        if not cover: pen_heart(dr, x0-46, y0+(y1-y0)/2, 26)
    if cover:
        if caps: ink(rnd, -1); pen_oval(dr, caps[0], rnd, pad=22)                     # 「28卒必見！」を丸で囲む
    else:
        if strips: ink(rnd, base+4); pen_under(dr, strips[0], rnd)                         # 見出しの下に手書きの線
        caps = [c for c in caps if c[3]-c[1] > 30 and (c not in caps[-1:] or len(caps) == 1 or c[3]-c[1] > 40)]
        if caps:
            last = max(caps, key=lambda c: (c[3]-c[1], c[1]))
            ink(rnd, -1); pen_oval(dr, last, rnd)                                      # いちばん大事な一言を丸で囲む
            others = [b for t, k, b in boxes if b[3] <= last[1]]
            if False: pen_arrow(dr, last[2]+40, others[-1][3]+8, last[1]-14)
        bottom = max(b[3] for t, k, b in boxes) if boxes else 0
        if bottom < H-190: ink(rnd, base+5); pen_heart(dr, W-150, H-130, 34); ink(rnd, base+6); pen_spark(dr, W-215, H-185, 15)
        top = min(b[1] for t, k, b in boxes) if boxes else H
        if top > 230: ink(rnd, base+7); pen_heart(dr, 130, 150, 24); ink(rnd, base+8); pen_spark(dr, 190, 105, 12)
    lay = lay.resize((W, H), Image.LANCZOS)
    out = img.convert('RGBA'); out.alpha_composite(lay); return out.convert('RGB')

def load_photo(path, blur=0, dark=1.0):
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    s = max(W/im.width, H/im.height); im = im.resize((round(im.width*s), round(im.height*s)), Image.LANCZOS)
    x = (im.width-W)//2; y = (im.height-H)//2; im = im.crop((x, y, x+W, y+H))
    if blur: im = im.filter(ImageFilter.GaussianBlur(blur))
    return ImageEnhance.Brightness(im).enhance(dark)

def pick_photo(post_path):
    """予約の並び順で表紙の写真を順番に回す（続けて同じ写真にならないように）。"""
    meta = json.load(open(PHOTOS/'photos.json'))['photos']
    covers = [p for p in meta if p['cover']]
    p = Path(post_path); names = sorted(x.name for x in p.parent.glob('*.json'))
    n = names.index(p.name) if p.name in names else int(hashlib.md5(p.name.encode()).hexdigest(), 16)
    return covers[n % len(covers)]

def render(post_path, out):
    post = json.load(open(post_path)); out = Path(out); out.mkdir(parents=True, exist_ok=True)
    for old in out.glob('*.jpg'): old.unlink()
    ph = pick_photo(post_path); src = PHOTOS/ph['file']
    cover = load_photo(src); inner = load_photo(src, blur=30, dark=0.72)
    files = []
    for i, s in enumerate(post['slides'][:10]):
        B = blocks_for(s, post.get('caption', ''))
        REC.clear()
        if s.get('type') in ('v2cover', 'cover'):
            img = cover.copy(); layout(img, B, ph['cover_top'], 1.0)
            img = decorate(img, REC, True, i)
        else:
            scale = 1.35
            while scale > 0.55 and layout(None, B, 0, scale) > H-120: scale -= 0.05
            hgt = layout(None, B, 0, scale)
            img = inner.copy(); layout(img, B, max(70, (H-hgt)//2), scale)
            img = decorate(img, REC, False, i)
        p = out/f'{i+1:02d}.jpg'; img.save(p, quality=92); files.append(p)
    return files

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('post'); ap.add_argument('-o', '--out', required=True)
    a = ap.parse_args()
    for f in render(a.post, a.out): print(f)
