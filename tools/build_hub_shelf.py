#!/usr/bin/env python3
"""Render the LIVE hub homepage /index.html — a 'tape shelf' (VHS cassettes as navigation)
from entries.json. v2: DOM/CSS 3D cassettes driven by a small damped-spring engine (vanilla JS, rAF,
transform/opacity only, no libraries, no WebGL) + generated material textures in assets/shelf/
(generated below on first run if missing).

Usage: python3 tools/build_hub_shelf.py [--textures] [--preview]
  default    -> writes the root index.html (the live homepage, ./ paths) and turns hub-preview/index.html
                into a small redirect to ../ (one source of truth).
  --preview  -> instead writes the old noindex preview build to hub-preview/index.html (../ paths);
                the root index.html is not touched.
  --textures -> regenerate the material textures.
Normally you do not run this directly: tools/build_hub.py (the standard pipeline step) runs it after
writing the classic list to classic/index.html. New entries: add them to entries.json and run
tools/build_hub.py; covers are discovered automatically from each sub-page's og:image (or images/cover.*, cover.*).

Spine / preview fields in entries.json (see also the note at the top of tools/build_hub.py):
  spine    REQUIRED for new entries. Short Chinese topic printed vertically on the cassette spine: what the
           post is ABOUT, concrete subject first, <= ~10 Chinese characters (Latin letters count ~0.6 each).
           e.g. '火柴人视频导演 Skill', '纯代码 3D 小岛游戏', '开源 ChatGPT 提示词库'. No author names,
           no hooks/questions, no trailing '…'. Missing -> derived from the title (with a warning).
  summary  REQUIRED for new entries. One line (<= ~28 characters) shown in the hover card under the title.
           Missing -> first clause of desc (with a warning).
  shelf    optional: force the shelf ("按类别" row + filter chip) of an entry. One of the ids in SHELVES below
           (projects / essays / howto / works / sites / more). Normally NOT needed: the shelf follows `kind`.
  kind     optional (but it decides the shelf), 2-3 chars, what the thing is: 项目 / 长文 / 教程 / 画廊 / 站点 / 作品 / 合集 / 课程 /
           笔记 / 工具 / 产品 / 论文 / 资讯 / 提示词. Missing -> derived from type.
  by       optional, short credit in small type on the spine (e.g. '@voidJan', 'Anthropic').
           Missing -> first @handle in source, else the GitHub owner, else the first segment of source."""
import json, os, sys, html, hashlib, colorsys, re
from urllib.parse import urlsplit
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = '--preview' in sys.argv
P = '../' if PREVIEW else './'  # page -> site root
OUT_DIR = os.path.join(ROOT, 'hub-preview') if PREVIEW else ROOT
URL = 'https://breakdimbo.github.io/zh-blog-mirrors/'
REMOVAL = 'https://github.com/BreakDimbo/zh-blog-mirrors/issues/new?title=Removal%20request'
esc = html.escape
E = sorted(json.load(open(os.path.join(ROOT, 'entries.json'), encoding='utf-8')),
           key=lambda x: (x['date'], x['slug']), reverse=True)

# muted, warm, desaturated spine colours per type (unknown types fall back to the hashed palette)
# each type owns a small family of related tones (one pale 'bone' spine for rhythm), like a real collection
TYPE_COL = {'导读': ['#4d5340', '#5f6450', '#3d4840', '#d5cbb4'],
            '全文镜像': ['#6a3a2f', '#7a4a3a', '#552f29', '#d9cdb5'],
            '翻译': ['#34424d', '#45535c', '#2c3740', '#d2cbbb'],
            '画廊': ['#93703f', '#a2824f', '#7c5d35', '#ddd0b2'],
            '评述': ['#cdc2ab', '#5b4a3c', '#bfb197']}
SPARE = [['#5b4a3c', '#6d5a46', '#d3c8b2'], ['#3f4a43', '#4a3f4c', '#d0c6b1']]

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

def shade(hexcol, seed):
    r, g, b = (int(hexcol[i:i+2], 16) / 255 for i in (1, 3, 5))
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    l = min(.86, max(.14, l + ((seed % 13) - 6) * 0.011))
    s = max(0, s * (0.82 + (seed % 7) * 0.04))
    r, g, b = colorsys.hls_to_rgb(hh, l, s)
    return '#%02x%02x%02x' % tuple(round(c * 255) for c in (r, g, b))

def cover_for(slug):
    """Find a cover image for a sub-page; returns a path relative to the output page (P + path) or ''."""
    page = os.path.join(ROOT, slug, 'index.html')
    cands = []
    if os.path.exists(page):
        m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', open(page, encoding='utf-8').read())
        if m:
            u = m.group(1).split('?')[0]
            if u.startswith(URL):
                cands.append(u[len(URL):])
            elif not urlsplit(u).scheme and not u.startswith('/'):
                cands.append(os.path.normpath(os.path.join(slug, u)))
    for f in ('images/cover.webp', 'images/cover.jpg', 'cover.webp', 'cover.jpg', 'img/cover.webp', 'og.jpg'):
        cands.append(os.path.join(slug, f))
    for c in cands:
        if os.path.basename(c).startswith('icon'):
            continue
        if os.path.isfile(os.path.join(ROOT, c)):
            return P + c.replace(os.sep, '/')
    return ''

def vlen(t):
    """visual length in CJK em: Latin letters/digits are about half an em in vertical-rl (rotated)."""
    return sum(1 if ord(c) > 0x2e80 else 0.3 if c == ' ' else 0.56 for c in t)

SPINE_MAX = 10.6   # vlen budget for the spine topic (font size is fitted to the label in CSS)
SUM_MAX = 30       # vlen budget for the hover-card summary

def _cut(t, budget):
    """Cut t to <= budget visual em: at the last clause break if that keeps enough text, else at a
    character boundary that does not split a Latin word."""
    if vlen(t) <= budget:
        return t
    out, best = '', ''
    for c in t:
        if vlen(out + c) > budget:
            break
        out += c
        if c in '，,、；;：:—·':
            best = out
    if best and vlen(best) >= budget * 0.45:
        return best.rstrip(' ·-—，,、；;：:')
    nxt = t[len(out):len(out) + 1]
    if re.match(r'[A-Za-z0-9.]', nxt or ' '):
        out = re.sub(r'[A-Za-z0-9._-]+$', '', out) or out
    return out.rstrip(' ·-—，,、；;：:')

def spine_title(t):
    """Fallback spine text when an entry has no `spine` field: prefer the Chinese clause of the title
    (a Latin-only project name before the colon says little), drop parentheticals, cut at a clause break."""
    parts = [p.strip() for p in re.split(r'[：:｜|]', t) if p.strip()] or [t]
    cjk = lambda x: sum(1 for c in x if ord(c) > 0x2e80)
    st = parts[0]
    if cjk(st) < 2 and len(parts) > 1 and cjk(parts[1]) >= 2:
        st = parts[1]
    st = re.sub(r'\s*[（(][^）)]*[）)]\s*$', '', st).strip() or st
    return _cut(st, SPINE_MAX)

def summary_of(e):
    s = (e.get('summary') or '').strip()
    if s:
        return s
    d = re.split(r'[。；;\n]', e.get('desc', '') or e['title'])[0].strip()
    return d if vlen(d) <= SUM_MAX else _cut(d, SUM_MAX - 1) + '…'

KIND_OF_TYPE = {'导读': '导读', '全文镜像': '镜像', '翻译': '译文', '画廊': '画廊', '评述': '评述'}

def by_of(e):
    if e.get('by'):
        return e['by']
    s = e.get('source', '')
    m = re.search(r'@([A-Za-z0-9_]{2,})', s)
    if m:
        return '@' + m.group(1)
    m = re.search(r'\b([A-Za-z0-9][\w.-]*)/[\w.-]+', s)
    if m and 'GitHub' in s:
        return m.group(1)
    return re.split(r'\s*[·；;（(/]\s*', s)[0].strip()[:18]

def svlen(t, ls=0.06):
    """visual length of the spine topic incl. letter-spacing, used by CSS to fit the font size."""
    return round(sum((1 if ord(c) > 0x2e80 else 0.3 if c == ' ' else 0.58) + ls for c in t), 2)

def paper_tone(seed):
    # aged label paper: small spread in lightness and yellowing
    l = 0.885 + ((seed >> 3) % 9 - 4) * 0.006
    y = ((seed >> 7) % 7) * 0.006
    r, g, b = colorsys.hls_to_rgb(0.115 - y * 0.4, l, 0.30 + y * 2.2)
    return '#%02x%02x%02x' % tuple(round(c * 255) for c in (r, g, b))

# ---------- material textures (paper, wood, wall, grain) -> assets/shelf/*.webp ----------
# Deterministic (seeded) tileable noise; generated only when missing. Needs numpy + Pillow;
# without them the committed textures are kept.
try:
    import numpy as np
    from PIL import Image
    _HAVE_TEX = True
except ImportError:
    _HAVE_TEX = False

TEX_DIR = os.path.join(ROOT, 'assets', 'shelf')

def pnoise(h, w, fy, fx, rng, power=1.0):
    """Periodic band-limited noise via FFT (tileable by construction). fy/fx = gaussian cutoff in cycles/image."""
    n = rng.standard_normal((h, w))
    F = np.fft.fft2(n)
    ky = np.fft.fftfreq(h)[:, None] * h
    kx = np.fft.fftfreq(w)[None, :] * w
    filt = np.exp(-((ky / fy) ** 2 + (kx / fx) ** 2) * power)
    r = np.real(np.fft.ifft2(F * filt))
    return (r - r.mean()) / (r.std() + 1e-9)

def save_tex(a, name, q=82):
    a = np.clip(a, 0, 1)
    Image.fromarray((a * 255).astype(np.uint8), 'L').save(os.path.join(TEX_DIR, name), 'WEBP', quality=q, method=6)

def build_textures(force=False):
    os.makedirs(TEX_DIR, exist_ok=True)
    rng = np.random.default_rng(20261029)
    if force or not os.path.exists(os.path.join(TEX_DIR, 'paper.webp')):
        # paper: fine tooth + soft cloudy formation + sparse stretched fibres
        tooth = pnoise(256, 256, 90, 90, rng)
        cloud = pnoise(256, 256, 7, 7, rng)
        fib = np.maximum(pnoise(256, 256, 60, 6, rng), 0) ** 2 * 0.5 + np.maximum(pnoise(256, 256, 6, 60, rng), 0) ** 2 * 0.5
        a = 0.93 + tooth * 0.022 + cloud * 0.02 - fib * 0.018
        save_tex(a, 'paper.webp', 80)
    if force or not os.path.exists(os.path.join(TEX_DIR, 'wood.webp')):
        # wood: long horizontal grain, warped, with pores; tileable horizontally and vertically
        h, w = 160, 1024
        y = np.arange(h)[:, None] / h
        warp = pnoise(h, w, 2.2, 3, rng) * 0.10 + pnoise(h, w, 6, 14, rng) * 0.018
        rings = np.sin((y + warp) * 2 * np.pi * 9)
        rings = np.sign(rings) * np.abs(rings) ** 0.6
        fine = pnoise(h, w, 70, 4, rng)
        pores = np.minimum(pnoise(h, w, 80, 30, rng), -1.6) + 1.6
        a = 0.86 + rings * 0.045 + fine * 0.035 + pores * 0.10 + pnoise(h, w, 3, 2, rng) * 0.03
        save_tex(a, 'wood.webp', 84)
    if force or not os.path.exists(os.path.join(TEX_DIR, 'wall.webp')):
        # wall: limewash / plaster mottling, very low contrast
        a = 0.975 + pnoise(256, 256, 5, 5, rng) * 0.006 + pnoise(256, 256, 22, 22, rng) * 0.005 + pnoise(256, 256, 110, 110, rng) * 0.007
        save_tex(a, 'wall.webp', 78)
    if force or not os.path.exists(os.path.join(TEX_DIR, 'grain.webp')):
        # film grain: neutral mid-grey, slight clumping (overlay / soft-light in CSS)
        g = pnoise(200, 200, 70, 70, rng) * 0.6 + rng.standard_normal((200, 200)) * 0.4
        save_tex(0.5 + g * 0.11, 'grain.webp', 70)

if _HAVE_TEX:
    build_textures(force='--textures' in sys.argv)

# ---------- shelf categories ("按类别" shelves + filter chips) ----------
# A shelf answers "what is on it?", so the shelves follow each entry's `kind` (the two-character word printed on the
# cassette spine), not the legacy `type` (which describes how the page was handled -- 导读 / 全文镜像 / 翻译 ... --
# and had grown to 17 overlapping values). New entries need no extra field: their `kind` decides the shelf.
#   - an entry may force a shelf with an optional  "shelf": "<id>"  in entries.json (ids below);
#   - an unknown / missing `kind` lands on the last shelf 'more' instead of breaking the build (a note is printed).
# Shelves keep this order; an empty shelf is not drawn. `en` is the small English sub-label, `desc` the one-line
# note printed under the shelf name (keep it <= ~24 Chinese characters).
SHELVES = [
    {'id': 'projects', 'name': '项目与工具', 'en': 'Projects & Tools', 'desc': '开源仓库、工具与产品的中文导读。',
     'kinds': ['项目', '工具', '产品']},
    {'id': 'essays', 'name': '长文与研究', 'en': 'Essays & Research', 'desc': '作者长文的中译与照录，兼收论文、资讯与演讲。',
     'kinds': ['长文', '论文', '研究', '综述', '资讯', '演讲', '评测', '验证', '笔记', '导读', '文档']},
    {'id': 'howto', 'name': '教程与方法', 'en': 'Tutorials & Methods', 'desc': '手把手的做法、提示词方法与课程笔记。',
     'kinds': ['教程', '方法', '课程', '提示词']},
    {'id': 'works', 'name': '作品与演示', 'en': 'Works & Demos', 'desc': '可以直接打开来看的创作、动效与短片。',
     'kinds': ['作品', '演示', '短片']},
    {'id': 'sites', 'name': '站点与资源', 'en': 'Sites & Resources', 'desc': '值得收藏的站点、素材库、合集与画廊。',
     'kinds': ['站点', '资源', '合集', '画廊', '数据']},
    {'id': 'more', 'name': '其他', 'en': 'More', 'desc': '暂未归入以上分类的收录。', 'kinds': []},
]
KIND_SHELF = {k: sh['id'] for sh in SHELVES for k in sh['kinds']}
SHELF_IDS = {sh['id'] for sh in SHELVES}

def shelf_of(e, kind):
    sid = (e.get('shelf') or '').strip()
    if sid in SHELF_IDS:
        return sid
    if sid:
        print(f'warning: {e["slug"]} has unknown "shelf": "{sid}" (use one of {sorted(SHELF_IDS)}); falling back to its kind', file=sys.stderr)
    return KIND_SHELF.get(kind, 'more')

ORDER = {e['slug']: n + 1 for n, e in enumerate(sorted(E, key=lambda x: (x['date'], x['slug'])))}
data, missing = [], []
for e in E:
    seed = h(e['slug'])
    fam = TYPE_COL.get(e['type']) or SPARE[h(e['type']) % len(SPARE)]
    k = (seed >> 8) % 9  # mostly the type's main tone, occasionally a sibling or a pale spine
    base = fam[0] if k < 4 else fam[1] if k < 6 else fam[2 % len(fam)] if k < 8 else fam[-1]
    col = shade(base, seed)
    r, g, b = (int(col[i:i+2], 16) for i in (1, 3, 5))
    light = (0.299 * r + 0.587 * g + 0.114 * b) > 150
    sp = (e.get('spine') or '').strip()
    if not sp or not e.get('summary'):
        missing.append(e['slug'])
    if not sp:
        sp = spine_title(e['title'])
    elif vlen(sp) > SPINE_MAX + 0.5:
        print(f'warning: spine of {e["slug"]} is long ({vlen(sp):.1f} em > {SPINE_MAX}); shorten it in entries.json', file=sys.stderr)
    data.append({
        's': e['slug'], 't': e['title'], 'st': re.split(r'[：:｜|]', e['title'])[0].strip() or e['title'],
        'sub': e.get('subtitle', ''), 'd': e['date'], 'ty': e['type'], 'src': e.get('source', ''),
        'desc': e.get('desc', ''), 'u': e.get('original_url', ''), 'c': cover_for(e['slug']),
        'col': col, 'lt': light, 'v': seed % 3, 'f': bool(e.get('featured')),
        'sp': sp, 'sv': svlen(sp), 'sm': summary_of(e), 'k': e.get('kind') or KIND_OF_TYPE.get(e['type'], e['type'][:2]),
        'by': by_of(e), 'no': ORDER[e['slug']], 'pp': paper_tone(seed),
        'cat': shelf_of(e, e.get('kind') or KIND_OF_TYPE.get(e['type'], e['type'][:2])),
        'sk': round(((seed >> 11) % 11 - 5) * 0.09, 2), 'wo': (seed >> 15) % 128, 'pv': (seed >> 19) % 3,
    })
if missing:
    print(f'note: {len(missing)} entr{"y" if len(missing) == 1 else "ies"} without spine/summary (derived fallback used): '
          + ', '.join(missing) + ' -- please add "spine" and "summary" to entries.json', file=sys.stderr)

counts = {sh['id']: sum(1 for d in data if d['cat'] == sh['id']) for sh in SHELVES}
shelves = [dict(id=sh['id'], name=sh['name'], en=sh['en'], desc=sh['desc'], n=counts[sh['id']]) for sh in SHELVES if counts[sh['id']]]
if counts['more']:
    print('note: kinds without a shelf (put on 其他): ' + ', '.join(sorted({d['k'] for d in data if d['cat'] == 'more'}))
          + ' -- add them to SHELVES in tools/build_hub_shelf.py or set "shelf" on the entry', file=sys.stderr)

def list_item(e):
    return (f'<li data-s="{esc(e["slug"])}"><a href="{P}{esc(e["slug"])}/"><time datetime="{e["date"]}">{e["date"].replace("-", ".")}</time>'
            f'<span class="lt">{esc(e["title"])}</span><span class="lm">{esc(e["type"])} · {esc(e.get("source", ""))}</span></a></li>')

chips = '<button type="button" data-f="" aria-pressed="true">全部<sup>%d</sup></button>' % len(E) + ''.join(
    f'<button type="button" data-f="{sh["id"]}" aria-pressed="false">{esc(sh["name"])}<sup>{sh["n"]}</sup></button>' for sh in shelves)
payload = json.dumps({'items': data, 'shelves': shelves}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

TITLE = '录像带书店 · Tape Store'
DESC = '精选海外技术与创作长文的中文镜像、翻译、导读与评述，长期托管于 GitHub Pages。'
OG_DESC = '录像带书店（Tape Store）：精选海外技术与创作长文的中文镜像、翻译、导读与评述，一篇一盒录像带。'
if PREVIEW:
    head = ('<title>中文镜像文库 · 录像带书架（预览）</title>\n'
            '<meta name="description" content="中文镜像文库的书架式首页预览：每篇文章是一盒录像带，抽出来看封套。">\n'
            f'<meta name="robots" content="noindex">\n<link rel="canonical" href="{URL}">')
    toplink, eyebrow = '<a href="../">首页</a>', ' &nbsp;·&nbsp; 书架预览'
    footlink = '<span class="pv">This is a preview of the shelf layout · <a href="../">返回首页</a></span>'
else:
    head = (f'<title>{TITLE}</title>\n<meta name="description" content="{DESC}">\n<link rel="canonical" href="{URL}">\n'
            '<meta property="og:type" content="website"><meta property="og:site_name" content="录像带书店 · Tape Store">\n'
            f'<meta property="og:title" content="录像带书店 · Tape Store"><meta property="og:description" content="{OG_DESC}">\n'
            f'<meta property="og:url" content="{URL}"><meta property="og:locale" content="zh_CN"><meta name="twitter:card" content="summary">\n'
            f'<meta name="twitter:title" content="录像带书店 · Tape Store"><meta name="twitter:description" content="{OG_DESC}">')
    toplink, eyebrow = '', ''
    footlink = '<span class="pv">也可按时间翻阅 <a href="./classic/">经典列表</a></span>'

# ---------- 今日 (today) ----------
# The newest day's additions, shown above the shelves. "Today" is the build date in Asia/Singapore; an entry's day
# is its entries.json `date` (YYYY-MM-DD, written when the page is added). If nothing was added today, the most
# recent earlier day is shown instead and labelled with its date. Items keep their entries.json order (newest
# additions are prepended there). A tiny inline script re-checks the date in the visitor's browser (also in
# Asia/Singapore), so a page built yesterday never claims "今日" for yesterday's tapes.
try:
    from zoneinfo import ZoneInfo
    from datetime import datetime
    TODAY = datetime.now(ZoneInfo('Asia/Singapore')).date().isoformat()
except Exception:  # pragma: no cover - very old Python
    import time
    TODAY = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 8 * 3600))
TODAY_MAX = 4
_raw = json.load(open(os.path.join(ROOT, 'entries.json'), encoding='utf-8'))
_days = sorted({e['date'] for e in _raw if e.get('date') and e['date'] <= TODAY}, reverse=True)
TDAY = _days[0] if _days else ''
_byslug = {d['s']: d for d in data}

def today_html():
    if not TDAY:
        return ''
    day = [_byslug[e['slug']] for e in _raw if e.get('date') == TDAY and e['slug'] in _byslug]
    m, d = int(TDAY[5:7]), int(TDAY[8:10])
    is_today = TDAY == TODAY
    lab = '今日' if is_today else '最近更新'
    items = []
    for x in day[:TODAY_MAX]:
        meta = ' · '.join(t for t in (x['k'], x['by'], x['ty'] if x['ty'] != x['k'] else '') if t)
        items.append(f'<li><a href="{P}{esc(x["s"])}/" title="{esc(x["t"])}" style="--c:{x["col"]}">'
                     f'<span class="td-sw" aria-hidden="true"></span><span class="td-b"><b class="td-t">{esc(x["sp"])}</b>'
                     f'<span class="td-s">{esc(x["sm"])}</span><span class="td-m">{esc(meta)}</span></span>'
                     f'<span class="td-go" aria-hidden="true">→</span></a></li>')
    more = len(day) - TODAY_MAX
    more_html = f'<p class="td-more">同日另有 {more} 卷，见书架“按月份”。</p>' if more > 0 else ''
    return (f'<section class="today rise" id="today" aria-labelledby="today-h" data-day="{TDAY}">'
            f'<h2 class="td-h" id="today-h"><span class="td-k">{lab}</span><span class="td-d">{m:02d}月{d:02d}日</span>'
            f'<span class="td-n">新到 {len(day)} 卷</span></h2><ol class="td-l">{"".join(items)}</ol>{more_html}</section>')

TODAY_HTML = today_html()

TPL = open(os.path.join(ROOT, 'tools', 'hub_shelf_template.html'), encoding='utf-8').read()
# cache-busting token for the vendored ink-fish library: a hash of assets/ink-fish/*, so dropping in a new
# ink-fish.js / ink-fish.css (e.g. a newer release) and rebuilding is all an upgrade needs
import hashlib
_fh = hashlib.sha1()
for _n in ('ink-fish.js', 'ink-fish.css'):
    _fh.update(open(os.path.join(ROOT, 'assets', 'ink-fish', _n), 'rb').read())
FISHV = _fh.hexdigest()[:10]
page = (TPL.replace('%%HEADMETA%%', head)
           .replace('%%TODAY%%', TODAY_HTML)
           .replace('%%TOPLINK%%', toplink)
           .replace('%%EYEBROW%%', eyebrow)
           .replace('%%FOOTLINK%%', footlink)
           .replace('%%FISHV%%', FISHV)
           .replace('%%TEX%%', P + 'assets/shelf/')
           .replace('%%P%%', P)
           .replace('%%N%%', str(len(E)))
           .replace('%%CHIPS%%', chips)
           .replace('%%LIST%%', '\n'.join(list_item(e) for e in E))
           .replace('%%DATA%%', payload)
           .replace('%%URL%%', URL)
           .replace('%%REMOVAL%%', REMOVAL))
assert '%%' not in page.replace(payload, ''), 'unreplaced template placeholder'
os.makedirs(OUT_DIR, exist_ok=True)
open(os.path.join(OUT_DIR, 'index.html'), 'w', encoding='utf-8').write(page)
where = 'hub-preview/index.html' if PREVIEW else 'index.html'
print(f'shelf hub built: {len(E)} tapes, {sum(1 for d in data if d["c"])} with covers -> {where}')
print(f'today: {TDAY or "-"} ({"today" if TDAY == TODAY else "latest day"}, Asia/Singapore build date {TODAY})')

if not PREVIEW:
    # the preview URL now just points at the live homepage (keeps old links / #t= deep links working)
    REDIRECT = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>录像带书店 · 书架已上线</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="{URL}">
<meta http-equiv="refresh" content="0; url=../">
<script>location.replace('../'+location.hash)</script>
<style>body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#f1ece3;color:#1e1c19;font:15px/1.8 "Noto Serif SC",Georgia,serif}}a{{color:inherit}}@media (prefers-color-scheme:dark){{body{{background:#12110e;color:#ebe6de}}}}</style>
<!-- zbm-nav:head --><link rel="stylesheet" href="../assets/nav.css"><script defer src="../assets/nav.js"></script><!-- /zbm-nav:head -->
</head>
<body>
<!-- zbm-nav --><!-- /zbm-nav -->
<p>录像带书架已成为首页 · <a href="../">前往录像带书店 →</a></p>
</body>
</html>
'''
    os.makedirs(os.path.join(ROOT, 'hub-preview'), exist_ok=True)
    open(os.path.join(ROOT, 'hub-preview', 'index.html'), 'w', encoding='utf-8').write(REDIRECT)
    print('hub-preview/index.html -> redirect to ../')
