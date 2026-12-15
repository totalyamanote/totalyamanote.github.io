"""比較記事に「図で見る」段（棒グラフ・点の図・○表・しくみ図）を入れる。（2026-12-16 坂田さん「新聞のビジュアル記事みたいに、絵を入れたい。あまり見られていない比較記事から試して」）
図の数字は、その記事自身の比較表（価格・★・件数・特徴）から毎回読み取って作る。作り話の数字は入れない。
画像ファイルは使わず、HTML＋CSS＋インラインSVGだけ（軽く、スマホ幅でもはみ出さない）。
<!--vis-->…<!--/vis--> の目印で毎回入れ替える（何度回しても同じ結果）。比較表の見出し（id=s1）の直前に入れる。
使い方: python bot/visual_box.py   （bf_article.py の毎朝の更新のあとにも呼ぶ。SITE_DIR で場所を変えられる）
効果判定：2026-12-30（滞在・スクロール・ボタンのクリックを入れる前と比べる）→ data/visual_trial.md"""
import html, math, os, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
esc = html.escape

# 記事名: 図の種類（bars=価格の棒, dots=★と件数の点, matrix=特徴の○表, tvpanel=画面方式のしくみ図）と、補足
PAGES = {
    "electric-shaver": {"figs": ["bars", "dots", "matrix"], "unit_note": ""},
    "cleansing-oil": {"figs": ["bars", "dots", "matrix"], "unit_note": "容量や個数が違うので、安い順＝お得な順ではありません。"},
    "tv-makers": {"figs": ["tvbars", "tvpanel"], "unit_note": ""},
    # 2026-12-16 広げた分（持ち主「他の比較記事にも図を広げて」）。容量・個数が商品ごとに違うものは、価格の棒は出さず「★×件数」の点の図だけ（単位がそろわない価格を並べると嘘になるため）
    "humidifier": {"figs": ["bars", "dots", "matrix"], "unit_note": "方式（スチーム式・超音波式など）や容量が違うので、安い順＝お得な順ではありません。パナソニックは表に★・件数がないため、点の図には出ません。", "mmin": 2},
    "hair-dryer": {"figs": ["bars", "dots", "matrix"], "unit_note": "価格帯が大きく違う商品が並びます。安い順＝よい順ではありません。", "mmin": 2},
    "electric-blanket": {"figs": ["bars", "dots", "matrix"], "unit_note": "敷き毛布・ひざ掛けなど種類やサイズが違うので、安い順＝お得な順ではありません。", "mmin": 2},
    "kotatsu": {"figs": ["bars", "dots"], "unit_note": "サイズ（60〜80cm）や形が違うので、安い順＝お得な順ではありません。", "mmin": 2},
    "hair-iron": {"figs": ["bars", "dots"], "unit_note": "プレートの幅や素材が違うので、安い順＝お得な順ではありません。", "mmin": 2},
    "mobile-battery": {"figs": ["bars", "dots"], "unit_note": "容量や出力が違うので、安い順＝お得な順ではありません。", "mmin": 2},
    "wearable-blanket": {"figs": ["bars", "dots", "matrix"], "unit_note": "丈やサイズが違うので、安い順＝お得な順ではありません。", "mmin": 2},
    "protein": {"figs": ["dots"], "unit_note": "", "mmin": 2},
    "shampoo": {"figs": ["dots"], "unit_note": "", "mmin": 2},
    "toilet-paper-bulk": {"figs": ["dots", "matrix"], "unit_note": "", "mmin": 2},
    "water-filter-cartridge": {"figs": ["dots"], "unit_note": "", "mmin": 2},
    "dishwasher-detergent": {"figs": ["dots"], "unit_note": "", "mmin": 2},
}

CSS = """<style>
.vis{margin:18px 0}.vis .vh{font-weight:800;font-size:17px;margin:0 0 4px;border-left:4px solid var(--acc,#bf0000);padding-left:10px}
.vis figure{margin:12px 0;padding:12px 14px;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px}
.vis .ft{font-weight:700;font-size:15px;margin:0 0 8px;line-height:1.5}
.vis figcaption{font-size:12px;color:var(--mut,#665d55);line-height:1.6;margin-top:8px}
.vis .vr{margin:9px 0}.vis .vn{font-size:14px;line-height:1.45;font-weight:600}.vis .vs{font-size:12px;color:var(--mut,#665d55);font-weight:400}
.vis .vl{display:flex;align-items:center;gap:8px;margin-top:3px}.vis .vbar{flex:1;min-width:0;height:16px;background:var(--line,#e7e5e4);border-radius:8px;overflow:hidden}
.vis .vbar i{display:block;height:100%;border-radius:8px;background:var(--acc,#bf0000)}.vis .vl b{font-size:14px;min-width:84px;text-align:right;white-space:nowrap}
.vis .k1{background:#bf0000!important}.vis .k2{background:#c27c0e!important}.vis .k3{background:#2563a6!important}.vis .k4{background:#5b7f3a!important}
.vis .lg{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:12px;margin:2px 0 6px}.vis .lg span::before{content:"";display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:4px;vertical-align:-1px;background:var(--c)}
.vis svg{display:block;width:100%;height:auto;max-width:520px;margin:0 auto}.vis svg text{font-family:inherit;fill:var(--fg,#1c1917)}
.vis .key{font-size:13px;line-height:1.7;margin:6px 0 0;padding:0;list-style:none;display:grid;grid-template-columns:1fr;gap:1px}
.vis .key b{display:inline-block;min-width:1.5em;color:var(--acc,#bf0000)}
.vis table.mx{width:100%;border-collapse:collapse;font-size:13px}.vis .mx th,.vis .mx td{padding:6px 4px;text-align:center;border-bottom:1px solid var(--line,#e7e5e4);vertical-align:middle}
.vis .mx th:first-child,.vis .mx td:first-child{text-align:left;font-weight:600}.vis .mx .on{color:var(--acc,#bf0000);font-weight:800;font-size:16px}.vis .mx .off{color:#a8a29e}
.vis .vsc{overflow-x:auto;-webkit-overflow-scrolling:touch}.vis .mx{min-width:470px}.vis .mx th{white-space:nowrap;font-size:12px}.vis .mx th:first-child,.vis .mx td:first-child{min-width:8.5em;white-space:normal}
</style>"""


def num(s):
    m = re.search(r"[\d,]+(?:\.\d+)?", s or "")
    return float(m.group(0).replace(",", "")) if m else None


def txt(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()


def short(n, w=30):
    n = re.sub(r"^\d+\.\s*", "", n)
    return n if len(n) <= w else n[: w - 1] + "…"


def read_cmp(t):
    """cmpx表（tr.cfm）から、名前・実質価格・★・件数・特徴を読む"""
    rows = []
    for m in re.finditer(r"<tr class=cfm>(.*?)</tr>(?:\s*<tr class=cfr>(.*?)</tr>)?", t, flags=re.S):
        r, f = m.group(1), m.group(2) or ""
        nm = re.search(r"<td class=cn>.*?<b>(.*?)</b>", r, flags=re.S)
        pr = re.search(r"<b class=effv>(.*?)</b>", r, flags=re.S)
        st = re.search(r"<td class=cr><b>★([\d.]+)</b><span>([\d,]+)件", r, flags=re.S)
        if not (nm and pr):
            continue
        rows.append({"name": txt(nm.group(1)), "price": num(txt(pr.group(1))),
                     "star": float(st.group(1)) if st else None, "cnt": int(st.group(2).replace(",", "")) if st else None,
                     "tags": [txt(x) for x in re.findall(r"<i>(.*?)</i>", f, flags=re.S)]})
    return [r for r in rows if r["price"]]


def date_of(t):
    m = re.search(r"比較表（(\d{4}/\d{1,2}/\d{1,2})時点）", t)
    return m.group(1) if m else ""


def fig_bars(rows, d, unit_note):
    rows = sorted(rows, key=lambda r: r["price"])
    mx = max(r["price"] for r in rows)
    body, spoken = "", []
    for r in rows:
        w = max(6, round(r["price"] / mx * 100))
        sub = f"<span class=vs>★{r['star']}（{r['cnt']:,}件）</span>" if r["star"] else ""
        body += (f"<div class=vr><div class=vn>{esc(short(r['name']))} {sub}</div>"
                 f"<div class=vl><span class=vbar><i style='width:{w}%'></i></span><b>¥{int(r['price']):,}〜</b></div></div>")
        spoken.append(f"{short(r['name'])} {int(r['price']):,}円")
    cap = f"出どころ：この記事の比較表（楽天・Yahoo!の実質価格＝価格−ポイント。取得した時点の値で、毎朝取り直しています。価格は変わります）。{unit_note}"
    return (f"<figure aria-label='実質価格の安い順の棒グラフ'><p class=ft>実質価格の安い順（短い棒ほど安い）</p>"
            f"<div role=img aria-label='実質価格の比較。{esc('、'.join(spoken))}'>{body}</div><figcaption>{esc(cap)}</figcaption></figure>")


def fig_dots(rows, d):
    pts = [r for r in rows if r["star"] and r["cnt"]]
    if len(pts) < 3:
        return ""
    W, H, L, R, T, B = 360, 230, 62, 24, 14, 40
    lo, hi = min(p["star"] for p in pts), max(p["star"] for p in pts)
    lo, hi = math.floor((lo - 0.04) * 20) / 20, math.ceil((hi + 0.04) * 20) / 20
    if hi - lo < 0.2:
        hi = lo + 0.2
    cl, ch = min(p["cnt"] for p in pts), max(p["cnt"] for p in pts)
    ll, lh = math.log10(cl), math.log10(ch)
    if lh - ll < 0.5:
        ll, lh = ll - 0.25, lh + 0.25
    ll, lh = ll - 0.15, lh + 0.15

    def X(s):
        return L + (s - lo) / (hi - lo) * (W - L - R)

    def Y(c):
        return T + (1 - (math.log10(c) - ll) / (lh - ll)) * (H - T - B)
    g = ""
    ticks = [m * 10 ** e for e in range(0, 7) for m in (1, 2, 5)]
    ticks = [c for c in ticks if ll <= math.log10(c) <= lh]
    for c in ticks:
        y = Y(c)
        g += f"<line x1='{L}' x2='{W - R}' y1='{y:.1f}' y2='{y:.1f}' stroke='#d6d3d1' stroke-width='1'/><text x='{L - 6}' y='{y + 4:.1f}' font-size='12' text-anchor='end'>{(str(c // 10000) + '万') if c >= 10000 else format(c, ',')}件</text>"
    step = 0.1 if hi - lo <= 0.6 else 0.2
    v = math.ceil(lo / step - 1e-9) * step
    while v <= hi + 1e-9:
        x = X(v)
        g += f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{T}' y2='{H - B}' stroke='#e7e5e4' stroke-width='1'/><text x='{x:.1f}' y='{H - B + 16}' font-size='12' text-anchor='middle'>★{v:.1f}</text>"
        v += step
    g += f"<text x='{(L + W - R) / 2:.0f}' y='{H - 6}' font-size='12' text-anchor='middle'>← 評価が低い　　評価が高い →</text>"
    dots, key, spoken = "", "", []
    for i, p in enumerate(pts, 1):
        x, y = X(p["star"]), Y(p["cnt"])
        dots += f"<circle cx='{x:.1f}' cy='{y:.1f}' r='11' fill='#bf0000' fill-opacity='.9' stroke='#fff' stroke-width='1.5'/><text x='{x:.1f}' y='{y + 4.5:.1f}' font-size='13' font-weight='700' text-anchor='middle' style='fill:#fff'>{i}</text>"
        key += f"<li><b>{i}</b>{esc(short(p['name'], 34))}　★{p['star']}・{p['cnt']:,}件</li>"
        spoken.append(f"{short(p['name'])} ★{p['star']} {p['cnt']:,}件")
    svg = f"<svg viewBox='0 0 {W} {H}' role=img aria-label='評価とレビュー件数の点の図。{esc('、'.join(spoken))}'>{g}{dots}</svg>"
    cap = "出どころ：この記事の比較表（楽天ほかのレビューの★と件数）。上にあるほどレビューが多く、右にあるほど評価が高い。件数が少ない商品は、★が少数の人の評価で決まっています。"
    return (f"<figure aria-label='評価とレビュー件数の点の図'><p class=ft>評価（横）× レビュー件数（縦）</p>{svg}<ul class=key>{key}</ul><figcaption>{esc(cap)}</figcaption></figure>")


def fig_matrix(rows, mmin=1):
    cnt = {}
    for r in rows:
        for t in dict.fromkeys(r["tags"]):
            if re.search(r"\d+\s*(mL|ml|g|個|本|枚|L)\b|×|\d個|セット", t):
                continue
            cnt[t] = cnt.get(t, 0) + 1
    cols = [t for t, _ in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])) if cnt[t] >= mmin][:6]   # mmin=2：2商品以上に出る特徴だけ（1商品だけの仕様は列にしない）
    if len(cols) < 2:
        return ""
    th = "".join(f"<th scope=col>{esc(c)}</th>" for c in cols)
    body = ""
    for r in rows:
        body += f"<tr><td>{esc(short(r['name'], 20))}</td>" + "".join(
            ("<td class=on aria-label='あり'>●</td>" if c in r["tags"] else "<td class=off aria-label='表に記載なし'>－</td>") for c in cols) + "</tr>"
    cap = "出どころ：この記事の比較表にある特徴の表示。「－」は表に書いていないだけで、「ない」という意味ではありません。買う前に商品ページで確認してください。"
    narrow = ' style="min-width:0"' if len(cols) <= 3 else ''   # 列が少ない表は、横に動かさなくても全部見える幅にする
    return (f"<figure aria-label='特徴の○×表'><p class=ft>特徴の一覧（●＝表に書いてある{'' if narrow else '・左右に動かせます'}）</p><div class=vsc><table class=mx{narrow}><thead><tr><th scope=col>商品</th>{th}</tr></thead><tbody>{body}</tbody></table></div>"
            f"<figcaption>{esc(cap)}</figcaption></figure>")


def read_tv(t):
    rows = []
    for m in re.finditer(r"<tr><td><span class=bsw>(.*?)</span>.*?<span class=bsn><a[^>]*>(.*?)</a>(.*?)</span></td><td>.*?<b class=bseff>(.*?)</b>.*?<td>(.*?)</td></tr>", t, flags=re.S):
        pr = num(txt(m.group(4)))
        if pr:
            rows.append({"badge": txt(m.group(1)), "name": txt(m.group(2)), "price": pr, "kind": txt(re.sub(r"<span class=note>.*?</span>", "", m.group(5)))})
    return rows


def kclass(kind):
    if "有機" in kind:
        return "k1", "有機EL"
    if "RGB" in kind:
        return "k3", "RGB Mini LED液晶"
    if "Mini" in kind:
        return "k2", "Mini LED液晶"
    return "k4", "液晶"


def fig_tvbars(rows, t):
    if len(rows) < 3:
        return ""
    rows = sorted(rows, key=lambda r: r["price"])
    mx = max(r["price"] for r in rows)
    body, used, spoken = "", {}, []
    for r in rows:
        k, lab = kclass(r["kind"])
        used[k] = lab
        w = max(6, round(r["price"] / mx * 100))
        body += (f"<div class=vr><div class=vn>{esc(r['name'])} <span class=vs>{esc(lab)}</span></div>"
                 f"<div class=vl><span class=vbar><i class={k} style='width:{w}%'></i></span><b>¥{int(r['price']):,}</b></div></div>")
        spoken.append(f"{r['name']}（{lab}） {int(r['price']):,}円")
    lg = "".join(f"<span style='--c:{ {'k1': '#bf0000', 'k2': '#c27c0e', 'k3': '#2563a6', 'k4': '#5b7f3a'}[k] }'>{esc(v)}</span>" for k, v in used.items())
    cap = "出どころ：この記事の比較表の実質価格（毎朝取り直し。各商品の欄に時刻あり）。画面の方式は表の記載どおり。価格は変わります。"
    return (f"<figure aria-label='55型テレビの実質価格の棒グラフ'><p class=ft>5台の実質価格（色＝画面の方式）</p><div class=lg>{lg}</div>"
            f"<div role=img aria-label='実質価格の比較。{esc('、'.join(spoken))}'>{body}</div><figcaption>{esc(cap)}</figcaption></figure>")


def fig_tvpanel():
    """画面の方式のしくみ（模式図）。一般的な技術解説の内容を簡略化したもの。"""
    def panel(x, title, sub, layers, note):
        s = f"<text x='{x + 55}' y='16' font-size='13' font-weight='700' text-anchor='middle'>{title}</text><text x='{x + 55}' y='31' font-size='11' text-anchor='middle'>{sub}</text>"
        for (y, h, fill, lab, tc) in layers:
            s += f"<rect x='{x}' y='{y}' width='110' height='{h}' rx='4' fill='{fill}'/><text x='{x + 55}' y='{y + h / 2 + 4:.0f}' font-size='11' text-anchor='middle' style='fill:{tc}'>{lab}</text>"
        s += f"<text x='{x + 55}' y='168' font-size='11' text-anchor='middle'>{note}</text>"
        return s
    lcd = [(40, 26, "#e7e5e4", "色フィルター", "#1c1917"), (70, 26, "#a8c5e6", "液晶", "#1c1917"), (100, 36, "#f5d56b", "バックライト", "#1c1917")]
    mini = [(40, 26, "#e7e5e4", "色フィルター", "#1c1917"), (70, 26, "#a8c5e6", "液晶", "#1c1917"), (100, 36, "#f2a65a", "小さなLED多数", "#1c1917")]
    oled = [(40, 26, "#e7e5e4", "表面のガラス", "#1c1917"), (70, 66, "#bf0000", "画素が自分で光る", "#ffffff")]
    svg = ("<svg viewBox='0 0 360 180' role=img aria-label='画面の方式のしくみ。液晶はバックライトの光を液晶で調整する。Mini LED液晶は小さなLEDを細かく分けて光を調整する。有機ELは画素そのものが光る。'>"
           + panel(4, "液晶", "（ふつうの液晶）", lcd, "全体を照らす")
           + panel(124, "Mini LED液晶", "（液晶の一種）", mini, "区画ごとに調整")
           + panel(244, "有機EL", "（液晶ではない）", oled, "1画素ずつ光る")
           + "</svg>")
    cap = "出どころ：一般的な技術解説をもとにした模式図（実物の大きさ・層の厚みではありません）。RGB Mini LEDなど、各社の独自の改良で細かい違いがあります。詳しくは各社の公式の説明を確認してください。"
    return (f"<figure aria-label='画面の方式のしくみ図'><p class=ft>画面の方式は、光らせ方が違う</p>{svg}<figcaption>{esc(cap)}</figcaption></figure>")


def build(slug, t):
    cfg = PAGES[slug]
    parts = []
    if "tv" in "".join(cfg["figs"]):
        tv = read_tv(t)
        for f in cfg["figs"]:
            parts.append(fig_tvbars(tv, t) if f == "tvbars" else fig_tvpanel() if f == "tvpanel" else "")
    else:
        rows = read_cmp(t)
        if len(rows) < 3:
            return ""
        d = date_of(t)
        for f in cfg["figs"]:
            parts.append(fig_bars(rows, d, cfg["unit_note"]) if f == "bars" else fig_dots(rows, d) if f == "dots" else fig_matrix(rows, cfg.get("mmin", 1)))
    parts = [p for p in parts if p]
    if not parts:
        return ""
    return f"<!--vis--><div class=vis>{CSS}<p class=vh>図で見る</p>{''.join(parts)}</div><!--/vis-->"


def apply():
    done = []
    for slug in PAGES:
        p = SITE / "articles" / f"{slug}.html"
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8")
        new = build(slug, re.sub(r"<!--vis-->.*?<!--/vis-->", "", t, flags=re.S))
        if not new:
            print("図を作れませんでした（表が読めない）", slug)
            continue
        if "<!--vis-->" in t:
            t2 = re.sub(r"<!--vis-->.*?<!--/vis-->", lambda _: new, t, count=1, flags=re.S)
        else:
            m = re.search(r"<h2 id=s1[^>]*>\s*比較表", t)
            if not m:
                print("入れる場所がありません", slug); continue
            t2 = t[: m.start()] + new + t[m.start():]
        if t2 != t:
            p.write_text(t2, encoding="utf-8")
        done.append(slug)
    return done


if __name__ == "__main__":
    print("図を入れた:", apply())
