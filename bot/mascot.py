"""やまのて案内役キャラ（ロゴの形と色が元）と、マンガ風・ニュース解説風の絵の部品。
（2026-12-16 坂田さん「やまのてのロゴキャラで、テレビやマンガのように、見てすぐわかる絵で」「そのキャラで進めて」）

■ キャラ：ロゴ（apple-touch-icon.png）のオレンジの輪＋白い点（駅）＋黄色い玉。手足なし。名前は未定（付けない）。
  色はロゴ画像から読み取った値：オレンジ #E86840／明るいオレンジ #E87858／黄 #FFD200／輪の中の白 #FFFAF4／淡いオレンジ #FFD4BA。
  すべて自分で描いたインラインSVG（他人の絵・写真・既存キャラの流用なし。画像ファイルも使わない）。
■ 部品：
  mascot(pose)        … キャラ1体。pose＝normal / idea / point / think / recommend
  bubble(text, pose)  … キャラ＋吹き出し（文字は本物のHTMLなのでスマホでも読める）
  hook(text)          … ①冒頭「この違いだけ覚えればOK」
  fig_scale(kind)     … ②本文の確かな数字に合わせた「実物の形」の絵（iphone / pasta / protein）
  panels(items)       … ③「こんな人はこっち」のマンガ風コマ
  verdict(text)       … ④最後の「結局どっち？」
■ 使い方：data/mascot_specs.json の記事ごとの指定を、apply(slug) が site/articles/<slug>.html に入れる。
  <!--mascot:hook--> … <!--/mascot:hook-->（hook / fig / verdict の3か所）の目印で毎回入れ替える（何度回しても同じ結果）。
  gen_diff.py で記事を作り直したあとも apply が呼ばれる。
  他の記事に広げる手順：mascot_specs.json に slug を足す（hook・fig・verdict）→ python3 site/bot/mascot.py <slug>。
  数字は、その記事の本文・表にある出典つきの確かなものだけ。盛らない・作らない。
■ 効果判定：2026-12-30（滞在・スクロール・ボタンのクリックを入れる前と比べる）→ data/visual_trial.md"""
import html
import json
import os
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
ROOT = BASE.parent.parent
# 指定ファイルはリポジトリの中（bot/data）に置く＝クラウドの毎朝の更新でも読める（2026-12-16）。昔の置き場所は予備
SPECS = BASE / "data" / "mascot_specs.json"
if not SPECS.exists():
    SPECS = ROOT / "data" / "mascot_specs.json"
esc = html.escape

OR, OR2, YE, CR, PE, INK = "#E86840", "#E87858", "#FFD200", "#FFFAF4", "#FFD4BA", "#3A2A22"

NAMES = {"normal": "ふつう", "idea": "ひらめき", "point": "指さし", "think": "考え中", "recommend": "おすすめ"}


def _dots(cx, cy, rx, ry, n=8, r=3.7):
    import math
    out = ""
    for i in range(n):
        a = math.radians(i * 360 / n + 20)
        out += f"<circle cx='{cx + rx * math.cos(a):.1f}' cy='{cy + ry * math.sin(a):.1f}' r='{r}' fill='#fff'/>"
    return out


def mascot(pose="normal", label=None):
    """キャラ1体（viewBox 132x120）。輪＝体、白い点＝駅、黄色い玉はロゴと同じ右上。"""
    cx, cy = 56, 64
    tilt = {"point": 9, "think": -9, "recommend": 0}.get(pose, 0)
    lift = -6 if pose == "recommend" else 0
    body = (f"<ellipse cx='{cx}' cy='{cy}' rx='38' ry='34' fill='{CR}' stroke='{OR}' stroke-width='17'/>"
            f"<ellipse cx='{cx}' cy='{cy}' rx='38' ry='34' fill='none' stroke='{OR2}' stroke-width='17' stroke-dasharray='40 200' stroke-dashoffset='-60' opacity='.55'/>"
            + _dots(cx, cy, 38, 34))
    ball = f"<circle cx='96' cy='27' r='13' fill='{YE}' stroke='#fff' stroke-width='2.5'/><circle cx='92' cy='23' r='3.6' fill='#fff' opacity='.7'/>"
    if pose == "idea":
        import math
        rays = "".join(f"<line x1='{96 + 17 * math.cos(math.radians(a)):.1f}' y1='{27 + 17 * math.sin(math.radians(a)):.1f}' x2='{96 + 25 * math.cos(math.radians(a)):.1f}' y2='{27 + 25 * math.sin(math.radians(a)):.1f}' stroke='{YE}' stroke-width='3.5' stroke-linecap='round'/>" for a in (-160, -125, -90, -55, -20, 15))
        ball = f"<circle cx='96' cy='27' r='20' fill='{YE}' opacity='.28'/>" + rays + ball
    # 顔
    if pose == "recommend":
        eyes = (f"<path d='M42 62 q6 -8 12 0' stroke='{INK}' stroke-width='3.4' fill='none' stroke-linecap='round'/>"
                f"<path d='M62 62 q6 -8 12 0' stroke='{INK}' stroke-width='3.4' fill='none' stroke-linecap='round'/>"
                "<circle cx='38' cy='71' r='4.6' fill='#FF9E9E' opacity='.75'/><circle cx='78' cy='71' r='4.6' fill='#FF9E9E' opacity='.75'/>")
        mouth = f"<path d='M47 72 q9 11 18 0 z' fill='{INK}'/><path d='M51 76 q5 3 10 0' stroke='#FF8A8A' stroke-width='2.4' fill='none'/>"
    elif pose == "idea":
        eyes = (f"<circle cx='48' cy='60' r='5.8' fill='{INK}'/><circle cx='68' cy='60' r='5.8' fill='{INK}'/>"
                "<circle cx='50' cy='57.6' r='2' fill='#fff'/><circle cx='70' cy='57.6' r='2' fill='#fff'/>")
        mouth = f"<ellipse cx='58' cy='74' rx='5.6' ry='6.4' fill='{INK}'/><ellipse cx='58' cy='77' rx='3.2' ry='2.6' fill='#FF8A8A'/>"
    elif pose == "think":
        eyes = (f"<circle cx='46' cy='60' r='4.2' fill='{INK}'/><circle cx='66' cy='60' r='4.2' fill='{INK}'/>"
                f"<line x1='39' y1='52' x2='52' y2='52' stroke='{INK}' stroke-width='3' stroke-linecap='round'/>"
                f"<path d='M60 50 q7 -7 13 -3' stroke='{INK}' stroke-width='3' fill='none' stroke-linecap='round'/>")
        mouth = f"<path d='M49 75 q4 -4 8 0 q4 4 8 0' stroke='{INK}' stroke-width='3.2' fill='none' stroke-linecap='round'/>"
    elif pose == "point":
        eyes = (f"<circle cx='50' cy='60' r='4.6' fill='{INK}'/><circle cx='70' cy='60' r='4.6' fill='{INK}'/>"
                "<circle cx='51.6' cy='58.4' r='1.6' fill='#fff'/><circle cx='71.6' cy='58.4' r='1.6' fill='#fff'/>")
        mouth = f"<path d='M50 72 q9 9 17 0' stroke='{INK}' stroke-width='3.2' fill='none' stroke-linecap='round'/>"
    else:
        eyes = f"<circle cx='47' cy='60' r='4.6' fill='{INK}'/><circle cx='67' cy='60' r='4.6' fill='{INK}'/>"
        mouth = f"<path d='M50 72 q7 7 14 0' stroke='{INK}' stroke-width='3.2' fill='none' stroke-linecap='round'/>"
    extra = ""
    if pose == "point":
        extra = f"<path d='M106 66 L124 66 M117 58 L125 66 L117 74' stroke='{OR}' stroke-width='5' fill='none' stroke-linecap='round' stroke-linejoin='round'/>"
    elif pose == "think":
        extra = f"<circle cx='14' cy='22' r='3' fill='{OR2}'/><circle cx='24' cy='14' r='4.4' fill='{OR2}'/><circle cx='38' cy='9' r='6' fill='{OR2}'/>"
    elif pose == "recommend":
        extra = (f"<path d='M14 40 l3 -8 l3 8 l8 3 l-8 3 l-3 8 l-3 -8 l-8 -3 z' fill='{YE}'/>"
                 f"<path d='M112 78 l2.4 -6 l2.4 6 l6 2.4 l-6 2.4 l-2.4 6 l-2.4 -6 l-6 -2.4 z' fill='{YE}'/>")
    g = f"<g transform='translate(0 {lift}) rotate({tilt} {cx} {cy})'>{body}{eyes}{mouth}</g>" if True else ""
    # 黄色い玉は体と一緒に傾ける
    g = f"<g transform='translate(0 {lift}) rotate({tilt} {cx} {cy})'>{body}{eyes}{mouth}{ball}</g>"
    shadow = f"<ellipse cx='{cx}' cy='116' rx='26' ry='3.6' fill='#000' opacity='.12'/>" if pose == "recommend" else ""
    lab = label or f"やまのての案内役（{NAMES.get(pose, 'ふつう')}）"
    return (f"<svg class='ym-m' viewBox='0 0 132 124' role='img' aria-label='{esc(lab)}' xmlns='http://www.w3.org/2000/svg'>"
            f"<title>{esc(lab)}</title>{shadow}{g}{extra}</svg>")


CSS = (
    "<style>"
    ".ym{margin:16px 0}.ym-m{display:block;width:88px;height:auto;flex:none}"
    ".ym-tag{display:inline-block;background:#E86840;color:#fff;font-weight:800;font-size:14px;line-height:1.4;padding:3px 12px;border-radius:99px;margin:0 0 8px}"
    ".ym-say{display:flex;align-items:center;gap:10px}"
    ".ym-bub{position:relative;flex:1;min-width:0;background:var(--card,#fff);color:var(--fg,#1f1b16);border:3px solid #E86840;border-radius:16px;padding:10px 14px;font-size:16px;line-height:1.7;font-weight:600}"
    ".ym-bub::before{content:'';position:absolute;left:-15px;top:50%;margin-top:-9px;border:9px solid transparent;border-right:12px solid #E86840;border-left:0}"
    ".ym-bub::after{content:'';position:absolute;left:-9px;top:50%;margin-top:-6px;border:6px solid transparent;border-right:8px solid var(--card,#fff);border-left:0}"
    ".ym-bub b{color:#C4421A}@media (prefers-color-scheme:dark){.ym-bub b{color:#FF9A78}}"
    ".ym-fig{background:var(--card,#fff);border:1px solid var(--line,#e6dfd5);border-radius:12px;padding:12px 14px}"
    ".ym-ft{font-weight:800;font-size:16px;line-height:1.5;margin:0 0 6px;border-left:5px solid #E86840;padding-left:10px}"
    ".ym-fig svg.ym-s{display:block;width:100%;height:auto;max-width:480px;margin:0 auto}"
    ".ym-fig svg.ym-s text{font-family:inherit;fill:var(--fg,#1f1b16)}"
    ".ym-fig figcaption{font-size:13px;line-height:1.6;color:var(--mut,#665d55);margin-top:8px}"
    ".ym-pn{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:0;padding:0;list-style:none}"
    ".ym-k{border:3px solid var(--fg,#3A2A22);border-radius:6px;background:var(--card,#fff);display:flex;flex-direction:column;overflow:hidden}"
    ".ym-kq{background:#FFD4BA;color:#3A2A22;font-weight:800;font-size:15px;line-height:1.55;padding:8px 10px;border-bottom:3px solid var(--fg,#3A2A22)}"
    ".ym-kq .e{font-size:20px;margin-right:4px}"
    ".ym-ka{display:flex;align-items:center;gap:6px;padding:10px 8px;flex:1}"
    ".ym-ka .ym-m{width:64px}.ym-ka .ym-bub{font-size:15px;padding:8px 10px}"
    "@media (max-width:420px){.ym-m{width:68px}.ym-ka .ym-m{width:58px}.ym-bub{font-size:15.5px;padding:9px 11px}}"
    "</style>"
)


def bubble(text, pose="normal", label=None):
    return f"<div class='ym-say'>{mascot(pose, label)}<div class='ym-bub'>{text}</div></div>"


def hook(text, pose="idea"):
    return (f"<!--mascot:hook-->{CSS}<figure class='ym ym-hook' aria-label='この違いだけ覚えればOK'>"
            f"<figcaption class='ym-tag'>この違いだけ覚えればOK</figcaption>{bubble(text, pose)}</figure><!--/mascot:hook-->")


def verdict(text, pose="recommend"):
    return (f"<!--mascot:verdict--><figure class='ym ym-verdict' aria-label='結局どっち？'>"
            f"<figcaption class='ym-tag'>結局どっち？</figcaption>{bubble(text, pose)}</figure><!--/mascot:verdict-->")


def panels(items, title="こんな人は、こっち"):
    """items: [[絵文字, 場面, 答え, pose], ...]（場面・答えは記事の本文にある事実だけ）"""
    ks = ""
    for e, q, a, p in items:
        ks += (f"<li class='ym-k'><div class='ym-kq'><span class='e'>{e}</span>{q}</div>"
               f"<div class='ym-ka'>{mascot(p)}<div class='ym-bub'>{a}</div></div></li>")
    return (f"<!--mascot:fig--><figure class='ym ym-panels' aria-label='{esc(title)}'><figcaption class='ym-tag'>{esc(title)}</figcaption>"
            f"<ol class='ym-pn'>{ks}</ol></figure><!--/mascot:fig-->")


# ---------- ②実物の形の絵（数字は本文・表にある出典つきのものだけ） ----------
def _t(x, y, s, size=14, w=400, anchor="start", extra=""):
    return f"<text x='{x}' y='{y}' font-size='{size}' font-weight='{w}' text-anchor='{anchor}' {extra}>{s}</text>"


def _fig_iphone():
    k = 1.15  # 1mm=1.15px（2台を同じ縮尺で描く）
    a = dict(w=71.9, h=150.0, name="iPhone 18 Pro", inch="6.3", g=211, bat=36)
    b = dict(w=78.0, h=163.4, name="iPhone 18 Pro Max", inch="6.9", g=249, bat=45)
    base = 232
    svg = "<svg class='ym-s' viewBox='0 0 320 366' role='img' aria-label='iPhone 18 ProとPro Maxを同じ縮尺で並べた絵。ProのほうがPro Maxより小さく、軽く、電池の時間は短い'>"
    for (d, x0) in ((a, 40), (b, 176)):
        w, h = d["w"] * k, d["h"] * k
        x = x0 + (100 - w) / 2
        y = base - h
        svg += f"<rect x='{x:.1f}' y='{y:.1f}' width='{w:.1f}' height='{h:.1f}' rx='15' fill='{PE}' stroke='{OR}' stroke-width='3'/>"
        svg += f"<rect x='{x + w / 2 - 14:.1f}' y='{y + 8:.1f}' width='28' height='8' rx='4' fill='{INK}'/>"
        svg += _t(x + w / 2, y + h / 2 + 8, d["inch"], 30, 800, "middle", f"style='fill:{INK}'")
        svg += _t(x + w / 2, y + h / 2 + 28, "インチ", 14, 600, "middle", f"style='fill:{INK}'")
        svg += _t(x0 + 50, base + 24, d["name"].replace("iPhone 18 ", ""), 17, 800, "middle")
        svg += _t(x0 + 50, base + 44, f"{d['g']}g", 15, 700, "middle")
        svg += _t(x0 + 50, base + 62, f"{d['h']:.1f}×{d['w']:.1f}mm", 12.5, 400, "middle")
    svg += _t(160, 18, "同じ縮尺で並べた実寸の比", 13, 700, "middle", "style='opacity:.75'")
    # 電池
    svg += _t(10, base + 94, "電池（ビデオ再生・最大）", 14, 800)
    for (lab, hrs, yy) in (("Pro", 36, base + 99), ("Pro Max", 45, base + 115)):
        wdt = hrs / 45 * 180
        svg += f"<rect x='78' y='{yy}' width='{wdt:.1f}' height='12' rx='6' fill='{OR}'/>"
        svg += _t(8, yy + 11, lab, 12.5, 700) + _t(78 + wdt + 6, yy + 11, f"{hrs}時間", 13, 800)
    return (svg + "</svg>", "iPhone 18 Pro と Pro Max（実寸の比）", "Apple日本の仕様ページの数字です（幅×高さ・重さ・電池）。時間は公表の最大値で、使い方で変わります。2026年12月16日確認。")


def _fig_pasta():
    rows = [(0.9, "カッペリーニ", 2), (1.4, "フェデリーニ", 6), (1.6, "スパゲッティーニ", 9), (1.9, "スパゲッティ", 12), (2.1, "ヴェルミチェッリ", 14)]
    svg = "<svg class='ym-s' viewBox='0 0 320 290' role='img' aria-label='パスタの太さ（0.9mmから2.1mm）と標準のゆで時間（2分から14分）。太いほどゆで時間が長い'>"
    svg += _t(10, 22, "太さ", 13, 700, extra="style='opacity:.75'") + _t(80, 22, "太さの絵は数字に比例", 13, 700, extra="style='opacity:.75'") + _t(300, 22, "ゆで時間", 13, 700, "end", "style='opacity:.75'")
    y = 44
    for mm, name, mins in rows:
        sw = mm * 8.2
        svg += _t(10, y + 18, f"{mm}mm", 15, 800)
        svg += _t(80, y + 6, name, 13, 600)
        svg += f"<line x1='86' y1='{y + 18}' x2='222' y2='{y + 18}' stroke='#F0B84A' stroke-width='{sw:.1f}' stroke-linecap='round'/>"
        svg += f"<line x1='86' y1='{y + 18 - sw / 2 + 2:.1f}' x2='222' y2='{y + 18 - sw / 2 + 2:.1f}' stroke='#FFE08A' stroke-width='1.6' stroke-linecap='round' opacity='.8'/>"
        svg += _t(300, y + 24, f"{mins}分", 18, 800, "end")
        y += 48
    return (svg + "</svg>", "パスタの太さとゆで時間（太さは数字に比例した絵）", "日清製粉ウェルナ業務用サイトのディ・チェコの製品情報の数字です（呼び名・太さ・標準ゆで時間）。商品の袋の表示時間でゆでてください。2026年12月16日確認。")


def _fig_protein():
    svg = "<svg class='ym-s' viewBox='0 0 320 448' role='img' aria-label='ロイシンの量はホエイが約10.2g、ソイが約6.9g（たんぱく質100gあたり）。ザバス1食28gのたんぱく質とカロリーは、ほぼ同じ'>"
    svg += _t(160, 22, "ロイシン（たんぱく質100gあたり）", 14, 800, "middle")
    top, gh = 36, 170  # コップの高さ=12g分
    for (x, g, lab, sub, col) in ((46, 10.2, "ホエイ", "チーズホエイ由来", OR), (182, 6.9, "ソイ", "大豆", "#8BA34A")):
        lh = g / 12 * gh
        svg += f"<rect x='{x}' y='{top}' width='92' height='{gh}' rx='10' fill='none' stroke='{INK}' stroke-width='3' style='stroke:var(--fg,{INK})'/>"
        svg += f"<path d='M{x + 1.5} {top + gh - lh:.1f} h89 v{lh - 8.5:.1f} a8.5 8.5 0 0 1 -8.5 8.5 h-72 a8.5 8.5 0 0 1 -8.5 -8.5 z' fill='{col}'/>"
        svg += _t(x + 46, top + gh - lh + 28, f"{g}g", 24, 800, "middle", "style='fill:#fff'")
        svg += _t(x + 46, top + gh + 22, lab, 17, 800, "middle") + _t(x + 46, top + gh + 40, sub, 12.5, 400, "middle")
    y = 292
    svg += _t(10, y, "ザバスの1食（28g）", 15, 800)
    for (lab, a, b, u, mx) in (("たんぱく質", 19.5, 20.0, "g", 20.0), ("カロリー", 108, 103, "kcal", 108)):
        y += 24
        svg += _t(10, y, lab, 14, 700)
        for (nm, v, col, yy) in (("ホエイ", a, OR, y + 8), ("ソイ", b, "#8BA34A", y + 28)):
            wd = v / mx * 160
            svg += f"<rect x='66' y='{yy}' width='{wd:.1f}' height='14' rx='7' fill='{col}'/>" + _t(8, yy + 12, nm, 13, 400) + _t(66 + wd + 6, yy + 12, f"{v}{u}", 13.5, 800)
        y += 46
    return (svg + "</svg>", "ロイシンの量と、1食のたんぱく質・カロリー", "ロイシンは明治「プロテイン原料のアミノ酸組成の比較表」（ホエイはチーズホエイ由来の値）、1食の数字は明治ザバスの栄養成分表示です（味で少し変わります）。コップの高さは12g分の目盛りです。2026年12月16日確認。")


FIGS = {"iphone": _fig_iphone, "pasta": _fig_pasta, "protein": _fig_protein}


def fig_scale(kind):
    svg, title, cap = FIGS[kind]()
    return (f"<!--mascot:fig--><figure class='ym ym-fig' aria-label='{esc(title)}'><p class='ym-ft'>{esc(title)}</p>{svg}"
            f"<figcaption>{cap}</figcaption></figure><!--/mascot:fig-->")


def build_blocks(spec):
    out = {"hook": hook(spec["hook"], spec.get("hook_pose", "idea")), "verdict": verdict(spec["verdict"], spec.get("verdict_pose", "recommend"))}
    f = spec.get("fig") or {}
    if f.get("kind") in FIGS:
        out["fig"] = fig_scale(f["kind"])
    return out


SIT_RE = re.compile(r"<div class=sit>(?:<div class=r>.*?</div>)+</div>", re.S)
HOOK_RE = re.compile(r"<!--mascot:hook-->.*?<!--/mascot:hook-->", re.S)
PAN_RE = re.compile(r"<!--mascot:panels-->.*?<!--/mascot:panels-->", re.S)
VER_RE = re.compile(r"<!--mascot:verdict-->.*?<!--/mascot:verdict-->", re.S)
BOX_RE = re.compile(r"<div><p style='border:3px solid #ff0033;[^>]*><b>いちばん短い答え</b><br>.*?</p></div>", re.S)
WHO_RE = re.compile(r"<h2 id=who[^>]*>.*?</table>", re.S)


def _plain(x):
    return html.unescape(re.sub(r"<[^>]+>", "", x)).strip()


def sit_items(block):
    """元の『こんなときは、どっち？』の行（絵文字・場面・答え）を全部そのまま取り出す（事実を落とさない）"""
    poses = ["recommend", "point", "think"]
    items = []
    for i, r in enumerate(re.findall(r"<div class=r>(.*?)</div>", block, re.S)):
        e = re.search(r"<span class=e>(.*?)</span>", r, re.S)
        q = re.search(r"<span class=q>(.*?)</span>", r, re.S)
        g = re.search(r"<span class='g[^']*'>(.*?)</span>", r, re.S)
        if not (e and q and g):
            continue
        ans = _plain(g.group(1))
        k = re.match(r"([^（(]+)(.*)", ans)
        head, tail = (k.group(1), k.group(2)) if k else (ans, "")
        ans_html = (f"<b>{esc(head)}</b>{esc(tail)}" if len(head) <= 14 else esc(ans))
        items.append([_plain(e.group(1)), esc(_plain(q.group(1))), ans_html, poses[i % 3]])
    return items


def panels_inplace(items):
    ks = ""
    for e, q, a, p in items:
        ks += (f"<li class='ym-k'><div class='ym-kq'><span class='e'>{e}</span>{q}</div>"
               f"<div class='ym-ka'>{mascot(p)}<div class='ym-bub'>{a}</div></div></li>")
    return f"<!--mascot:panels--><figure class='ym ym-panels' aria-label='こんなときは、どっち？'><ol class='ym-pn'>{ks}</ol></figure><!--/mascot:panels-->"


def _put(t, marker_re, anchor_re, block, anchor_replace=True):
    """既に入っている同じ目印の図は消して、元の文（anchor）の場所に置き換える。元の文が無ければ（前回置き換え済み）、前回の図の場所で入れ替える"""
    m = anchor_re.search(t) if anchor_re else None
    if m:
        t = marker_re.sub("", t)
        m = anchor_re.search(t)
        return t[:m.start()] + block + t[m.end():], True
    m = marker_re.search(t)
    if m:
        return t[:m.start()] + block + t[m.end():], True
    return t, False


def apply(slug, site=None):
    """記事に入れる（何度回しても同じ）。指定が無い記事・ファイルが無いときは何もしない。戻り値＝入れた箇所の数
    2026-12-16 重複の削除：元の『いちばん短い答え』の箱は冒頭の吹き出しに、『こんなときは、どっち？』の行は全部コマに、
    『どんな人に、どちらが向く？』の表は『結局どっち？』（表の中身を全部含む）に置き換える。事実は落とさない。"""
    site = Path(site) if site else SITE
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    path = site / "articles" / f"{slug}.html"
    if slug not in specs or not path.exists():
        return 0
    t = path.read_text(encoding="utf-8")
    b = build_blocks(specs[slug])
    n = 0
    t = re.sub(r"<!--mascot:fig-->.*?<!--/mascot:fig-->", "", t, flags=re.S)  # 実物の絵・昔のコマ（毎回入れ直す）
    t, ok = _put(t, HOOK_RE, BOX_RE, b["hook"]); n += ok
    sm = SIT_RE.search(t)
    if sm:
        items = sit_items(sm.group(0))
        t, ok = _put(t, PAN_RE, SIT_RE, panels_inplace(items)); n += ok
    # 結論：表の段があればそこに（TOCの行も外す）、なければ前回の場所か『よくある質問』の前
    if WHO_RE.search(t):
        t = VER_RE.sub("", t)
        m = WHO_RE.search(t)
        t = t[:m.start()] + b["verdict"] + t[m.end():]
        t = re.sub(r"<li><a href='#who'>[^<]*</a></li>", "", t)
        n += 1
    elif VER_RE.search(t):
        t = VER_RE.sub(lambda _m: b["verdict"], t, count=1); n += 1
    else:
        m = re.search(r"<h2 id=faq\s*>", t)
        if m:
            t = t[:m.start()] + b["verdict"] + t[m.start():]; n += 1
    if "fig" in b:
        m = re.search(r"<nav class=toc", t)
        if m:
            t = t[:m.start()] + b["fig"] + t[m.start():]; n += 1
    path.write_text(t, encoding="utf-8")
    try:   # 重複した文の削除（2026-12-16。bot/data/dedupe.json。作り直しのあとも毎回かける）
        import dedupe
        dedupe.apply(slug, site)
    except Exception as e:
        print("重複削除の段に失敗", str(e)[:80])
    return n


def preview(path):
    """ポーズ一覧のHTML（確認用）"""
    cells = "".join(f"<div style='text-align:center;font:14px sans-serif;margin:6px'>{mascot(p)}<br>{NAMES[p]}</div>" for p in NAMES)
    Path(path).write_text("<!doctype html><meta charset=utf-8><style>body{margin:0;padding:14px;background:#fff;display:flex;flex-wrap:wrap}.ym-m{width:140px}</style>" + cells, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        preview(sys.argv[2])
    else:
        for s in sys.argv[1:]:
            print(s, apply(s))
