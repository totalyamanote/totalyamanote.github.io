"""商品ごとの長い紹介を、案内役キャラの『3行まとめ』＋『くわしく』（折りたたみ）にする。デジタル・家電の記事には『しくみ』の図解も入れる。（2026-12-16）

■ 3行まとめ（data＝bot/data/mascot_blurb.json の cards）
  各商品の見出し（h3）の下の「特徴の一覧（ul）・向いている人」を、キャラ＋3行（特徴／向く人／メモ）にして、
  元の一覧は「くわしい特徴」の折りたたみ（<details>）に入れる。★と件数は、同じ商品の下の価格ボタン（<!--bp:キー-->）の中の値から数字のチップで見せる。
  購入ボタン・価格・💰の注意書きは今のまま見える位置に残す。元の文は消さない（折りたたみの中に残る）。
  目印 <!--mbl:キー-->…<!--/mbl:キー-->。何度回しても同じ結果。

■ しくみの図解（MECH）
  図の説明に出どころを書く。事実は、その記事の本文と、メーカー・解説サイトの一般的な説明だけ。効果をうたう内容は入れない。
  目印 <!--mbm:名前-->…<!--/mbm:名前-->。

使い方：python3 site/bot/mascot_blurb.py [slug ...]   （引数なしなら指定のある全記事）
毎朝の更新（bf_article.py）でも apply_all() が回る。指定ファイルは bot/data（リポジトリの中）にあるので、クラウドの更新でも読める。
"""
import html
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mascot  # noqa: E402

BASE = Path(__file__).resolve().parent
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
SPECS = BASE / "data" / "mascot_blurb.json"
esc = html.escape
OR = "#E86840"

CSS = (
    "<style id=ymlcss>"
    ".ymc{display:flex;align-items:center;gap:10px;margin:10px 0 6px}"
    ".ymc-m{flex:none;width:58px}.ymc-m svg{display:block;width:58px;height:auto}"
    ".ymc-l{position:relative;flex:1;min-width:0;margin:0;padding:8px 12px;list-style:none;background:var(--card,#fff);color:var(--fg,#1f1b16);"
    "border:3px solid #E86840;border-radius:14px;display:grid;gap:5px}"
    ".ymc-l:before{content:'';position:absolute;left:-14px;top:50%;margin-top:-8px;border:8px solid transparent;border-right:11px solid #E86840;border-left:0}"
    ".ymc-l:after{content:'';position:absolute;left:-8px;top:50%;margin-top:-5px;border:5px solid transparent;border-right:7px solid var(--card,#fff);border-left:0}"
    ".ymc-l li{display:flex;gap:8px;align-items:baseline;font-size:15.5px;line-height:1.55;font-weight:600;overflow-wrap:anywhere}"
    ".ymc-l li i{flex:none;font-style:normal;background:#FFD4BA;color:#3A2A22;font-weight:800;font-size:12.5px;line-height:1.5;padding:0 7px;border-radius:99px;min-width:3.6em;text-align:center}"
    ".ymc-n{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 6px}"
    ".ymc-n span{background:#E86840;color:#fff;font-weight:800;font-size:14px;line-height:1.5;padding:1px 10px;border-radius:99px}"
    ".ymc-n span.g{background:#665d55}"
    "details.ymd{margin:8px 0;border:1px dashed var(--line,#cfc6ba);border-radius:10px;padding:4px 12px;background:var(--card,#fff)}"
    "details.ymd>summary{cursor:pointer;font-weight:700;font-size:15px;line-height:1.8}"
    "details.ymd ul{margin:4px 0 6px;padding-left:1.2em;font-size:15px;line-height:1.7}"
    "details.ymd p{margin:4px 0;font-size:14px;line-height:1.7}"
    "@media (max-width:420px){.ymc-m{width:50px}.ymc-m svg{width:50px}.ymc-l{padding:8px 10px}.ymc-l li{font-size:15px}}"
    ".ymm{margin:18px 0;background:var(--card,#fff);color:var(--fg,#1f1b16);border:1px solid var(--line,#e6dfd5);border-radius:12px;padding:12px 14px}"
    ".ymm .ym-ft{font-weight:800;font-size:16px;line-height:1.5;margin:0 0 8px;border-left:5px solid #E86840;padding-left:10px}"
    ".ymm-say{display:flex;align-items:center;gap:8px;margin:0 0 10px}"
    ".ymm-say svg{flex:none;width:56px;height:auto}"
    ".ymm-say p{margin:0;font-weight:700;font-size:15.5px;line-height:1.55}"
    ".ymm-row{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));margin:0;padding:0;list-style:none}"
    ".ymm-row li{position:relative;border:2px solid #E86840;border-radius:12px;padding:8px 8px 10px;text-align:center;background:var(--card,#fff);min-width:0}"
    ".ymm-row .ic{display:block;width:46px;height:46px;margin:0 auto 4px}"
    ".ymm-row b{display:block;font-size:15px;line-height:1.4;overflow-wrap:anywhere}"
    ".ymm-row span{display:block;font-size:14px;line-height:1.5;margin-top:2px;overflow-wrap:anywhere}"
    ".ymm-row small{display:block;font-size:12.5px;line-height:1.5;color:var(--mut,#665d55);margin-top:3px;overflow-wrap:anywhere}"
    ".ymm-flow{display:grid;gap:6px;grid-template-columns:1fr;margin:0;padding:0;list-style:none}"
    ".ymm-flow li{display:flex;gap:10px;align-items:center;border:2px solid #E86840;border-radius:12px;padding:6px 10px;background:var(--card,#fff);min-width:0}"
    ".ymm-flow .ic{flex:none;width:42px;height:42px}"
    ".ymm-flow b{display:block;font-size:15.5px;line-height:1.4}"
    ".ymm-flow span{display:block;font-size:14px;line-height:1.5}"
    ".ymm-tips{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0;padding:0;list-style:none}"
    ".ymm-tips li{background:#FFD4BA;color:#3A2A22;font-weight:700;font-size:14px;line-height:1.5;padding:2px 10px;border-radius:99px}"
    ".ymm figcaption{font-size:13px;line-height:1.6;color:var(--mut,#665d55);margin-top:8px}"
    "</style>"
)

# ---------- 線画のアイコン（48x48・線だけ） ----------
def _ic(body):
    return (f"<svg class='ic' viewBox='0 0 48 48' aria-hidden='true' fill='none' stroke='{OR}' stroke-width='2.6' "
            f"stroke-linecap='round' stroke-linejoin='round' xmlns='http://www.w3.org/2000/svg'>{body}</svg>")


ICONS = {
    "plug": _ic("<path d='M16 8v10M32 8v10M11 18h26v6a13 13 0 0 1-26 0z'/><path d='M24 37v6'/>"),
    "battery": _ic("<rect x='6' y='14' width='30' height='20' rx='3'/><path d='M40 21v6M22 18l-5 7h6l-3 7'/>"),
    "volt": _ic("<path d='M27 6 14 26h9l-3 16 14-22h-9z'/>"),
    "cable": _ic("<path d='M6 38c10 0 8-24 18-24s8 20 18 20'/><rect x='3' y='35' width='6' height='6' rx='1'/><rect x='39' y='31' width='6' height='6' rx='1'/>"),
    "phone": _ic("<rect x='14' y='5' width='20' height='38' rx='4'/><path d='M21 38h6M22 10h4'/>"),
    "air_in": _ic("<path d='M4 14h14M4 24h14M4 34h14M13 9l5 5-5 5M13 19l5 5-5 5M13 29l5 5-5 5'/><rect x='22' y='6' width='22' height='36' rx='5'/>"),
    "fan": _ic("<circle cx='24' cy='24' r='3'/><path d='M24 21c-2-9 5-14 9-9 3 4-3 9-9 9zM27 24c9-2 14 5 9 9-4 3-9-3-9-9zM24 27c2 9-5 14-9 9-3-4 3-9 9-9zM21 24c-9 2-14-5-9-9 4-3 9 3 9 9z'/>"),
    "coil": _ic("<path d='M4 24h6l3-10 5 20 5-20 5 20 5-20 3 10h8'/>"),
    "air_out": _ic("<path d='M6 24h26M26 16l8 8-8 8M36 12c4 2 4 6 0 8M38 28c4 2 4 6 0 8'/>"),
    "snow": _ic("<path d='M24 6v36M8 15l32 18M40 15 8 33M19 9l5 4 5-4M19 39l5-4 5 4'/>"),
    "drop": _ic("<path d='M24 6C16 17 12 23 12 29a12 12 0 0 0 24 0c0-6-4-12-12-23z'/>"),
    "wave": _ic("<rect x='6' y='34' width='36' height='8' rx='3'/><path d='M16 31a8 5 0 0 1 16 0M11 27a13 8 0 0 1 26 0'/><circle cx='17' cy='15' r='1.8'/><circle cx='26' cy='10' r='1.8'/><circle cx='32' cy='17' r='1.8'/><circle cx='22' cy='20' r='1.8'/>"),
    "steam": _ic("<path d='M8 28h32l-3 12H11zM14 22c0-4 3-4 3-8s-3-4-3-8M24 22c0-4 3-4 3-8s-3-4-3-8M34 22c0-4 3-4 3-8s-3-4-3-8'/>"),
    "filter": _ic("<rect x='20' y='8' width='14' height='32' rx='2'/><path d='M23 14h8M23 20h8M23 26h8M23 32h8M4 18h12M4 30h12M12 14l4 4-4 4M12 26l4 4-4 4'/>"),
    "mix": _ic("<path d='M8 12c0 8 8 6 8 14M24 8c0 10 8 8 8 18M40 12c0 8-8 6-8 14'/><rect x='6' y='34' width='36' height='8' rx='3'/>"),
    "heatpump": _ic("<path d='M10 18a14 14 0 0 1 28 0M38 30a14 14 0 0 1-28 0M33 13l5 5-6 2M15 35l-5-5 6-2'/><circle cx='24' cy='24' r='3'/>"),
    "heater": _ic("<path d='M6 24h5l3-8 4 16 4-16 4 16 4-16 3 8h7'/><path d='M12 40h24'/>"),
    "iron": _ic("<path d='M6 30c4-14 16-18 28-16 6 1 8 6 8 14v4H6zM12 22v8M20 20v10'/><path d='M8 40h34'/>"),
}


def _txt(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


# ---------- ① 3行まとめ ----------
TITLE_P = "<p style='font-weight:800;margin-bottom:2px'>"


def _star_chips(seg_after_bp):
    m = re.search(r"<p class=bstime>★([\d.]+)（(\d[\d,]*)件", seg_after_bp)
    if not m:
        return ""
    return f"<span>★{m.group(1)}</span><span class=g>{m.group(2)}件</span>"


def _norm(x):
    return re.sub(r"\s+", "", _txt(x))


def _drop_dup_li(ul, spec):
    """3行まとめ（a/b/c）にそのまま同じ文がある一覧の行は、くわしくの中から削除する（重複。事実は3行まとめ側に残る）"""
    lines = [_norm(spec.get(k, "")) for k in "abc"]
    keep = [li for li in re.findall(r"<li>.*?</li>", ul, re.S) if not any(_norm(li) and _norm(li) in ln for ln in lines)]
    return "<ul>" + "".join(keep) + "</ul>" if keep else ""


def _card_block(spec, ul, title, money_ps, who_p, stars):
    ul = _drop_dup_li(ul, spec)
    rows = [("特徴", spec["a"]), ("向く人", spec["b"])]
    if spec.get("c"):
        rows.append(("メモ", spec["c"]))
    lis = "".join(f"<li><i>{k}</i><span>{esc(v)}</span></li>" for k, v in rows)
    inner_who = who_p if (who_p and spec.get("keep_who")) else ""
    summ = esc(title) if title else "公式・お店の案内"
    return (
        f"<div class='ymc'><div class='ymc-m'>{mascot.mascot('point')}</div><ul class='ymc-l' aria-label='3行まとめ'>{lis}</ul></div>"
        + (f"<div class='ymc-n' aria-label='レビューの数字'>{stars}</div>" if stars else "")
        + "".join(money_ps)
        + f"<details class=ymd><summary>くわしい特徴</summary><p class=ymt><b>{summ}</b></p>{ul}{inner_who}</details>"
    )


def _apply_cards(t, cards):
    n = 0
    for key, spec in cards.items():
        mk = f"<!--bp:{key}-->"
        bp = t.find(mk)
        if bp < 0:
            continue
        end_bp = t.find("<!--/bp-->", bp)
        stars = _star_chips(t[bp:end_bp]) if end_bp > 0 else ""
        o_m = f"<!--mbl:{key}-->"
        c_m = f"<!--/mbl:{key}-->"
        if o_m in t:  # 作り直し：前に入れた部分から元の中身を取り出す
            s = t.find(o_m)
            e = t.find(c_m, s) + len(c_m)
            seg = t[s:e]
            ul_m = re.search(r"<details class=ymd><summary>くわしい特徴</summary><p class=ymt><b>(.*?)</b></p>(<ul>.*?</ul>)(.*?)</details>", seg, re.S)
            if not ul_m:
                continue
            title, ul, tail = ul_m.group(1), ul_m.group(2), ul_m.group(3)
            title = html.unescape(title)
            who_p = tail if tail.strip() else ""
            money = re.findall(r"<p style='font-size:14px'>.*?</p>", seg.replace(ul_m.group(0), ""), re.S)
            start, stop = s, e
        else:
            ti = t.rfind(TITLE_P, 0, bp)
            h3 = t.rfind("<h3>", 0, bp)
            if ti < 0 or ti < h3:
                continue
            seg = t[ti:bp]
            ul_m = re.search(r"<ul>.*?</ul>", seg, re.S)
            if not ul_m:
                continue
            title = _txt(re.match(re.escape(TITLE_P) + r"(.*?)</p>", seg, re.S).group(1))
            ul = ul_m.group(0)
            rest = seg[ul_m.end():]
            ps = re.findall(r"<p style='font-size:14px'>.*?</p>", rest, re.S)
            who_p = next((p for p in ps if _txt(p).startswith("🙋")), "")
            money = [p for p in ps if p is not who_p]
            if "".join(ps) != rest.strip() and rest.strip():
                continue  # 想定外の中身があるときは触らない
            start, stop = ti, bp
        blk = f"{o_m}{_card_block(spec, ul, title, money, who_p, stars)}{c_m}"
        t = t[:start] + blk + t[stop:]
        n += 1
    return _drop_who_after(t, cards), n


WHO_AFTER = re.compile(r"<p style='font-size:14px'>🙋 <b>向いている人：</b>.*?</p>", re.S)


def _drop_who_after(t, cards):
    """商品の最後にある『🙋 向いている人：…』の一文は、3行まとめの『向く人』『メモ』と同じ内容なので削除する（重複）。
    3行まとめにない言葉を含むもの（spec に keep_who）は、削除せず『くわしい特徴』の折りたたみの中へ移す（事実は残す）"""
    for key, spec in cards.items():
        cm = f"<!--/mbl:{key}-->"
        i = t.find(cm)
        if i < 0:
            continue
        i += len(cm)
        nxt = [x for x in (t.find("<!--mbl:", i), t.find("<h3", i)) if x >= 0]
        m = WHO_AFTER.search(t, i, min(nxt) if nxt else len(t))
        if not m:
            continue
        who = m.group(0)
        t = t[:m.start()] + t[m.end():]
        if spec.get("keep_who"):
            s0 = t.find(f"<!--mbl:{key}-->")
            k = t.rfind("</details>", s0, t.find(cm))
            if k >= 0:
                t = t[:k] + who + t[k:]
    return t


# ---------- ② しくみの図解 ----------
def _say(text, pose="idea"):
    return f"<div class='ymm-say'>{mascot.mascot(pose)}<p>{esc(text)}</p></div>"


def _fig(name, title, aria, say, body, cap, tips=None):
    tp = "".join(f"<li>{esc(x)}</li>" for x in (tips or []))
    return (f"<!--mbm:{name}--><figure class='ymm' aria-label='{esc(aria)}'><p class='ym-ft'>{esc(title)}</p>{_say(say)}{body}"
            + (f"<ul class='ymm-tips'>{tp}</ul>" if tp else "")
            + f"<figcaption>{cap}</figcaption></figure><!--/mbm:{name}-->")


def _row(items):
    return "<ul class='ymm-row'>" + "".join(
        f"<li>{ICONS[ic]}<b>{esc(b)}</b><span>{esc(s)}</span>" + (f"<small>{esc(sm)}</small>" if sm else "") + "</li>"
        for ic, b, s, sm in items) + "</ul>"


def _flow(items):
    return "<ol class='ymm-flow'>" + "".join(
        f"<li>{ICONS[ic]}<div><b>{esc(b)}</b><span>{esc(s)}</span></div></li>" for ic, b, s in items) + "</ol>"


def _src(links):
    return "出どころ：" + "、".join(f"<a href='{u}' rel=noopener target=_blank>{esc(n)}</a>" for n, u in links) + "（2026/12/16確認）。一般的な仕組みの説明で、商品ごとの細かい作りは違います。"


MECH = {
    "mobile-battery": _fig(
        "mb", "モバイルバッテリーのしくみ", "モバイルバッテリーのしくみの図解",
        "電気をためて、ケーブルでスマホへ送るよ",
        _flow([
            ("plug", "① 充電する", "コンセントなどから電気をためる"),
            ("battery", "② 中の電池にためる", "リチウムイオン電池が入っている"),
            ("volt", "③ 電圧をととのえる", "電池の電圧を、USBの5Vなどへ"),
            ("cable", "④ ケーブルで送る", "スマホなどの機器へ"),
        ]),
        _src([("ソフトバンクニュース", "https://www.softbank.jp/sbnews/entry/20191226_01"), ("PHILE WEB", "https://www.phileweb.com/sp/review/column/202008/03/1098.html")]),
        ["mAh＝ためられる量の目安", "表示どおりの回数は使えない（変換でロス）"]),
    "humidifier": _fig(
        "hm", "加湿器の4つの方式", "加湿器の方式の図解",
        "水の出し方が4種類あるよ",
        _row([
            ("wave", "超音波式", "振動で水をミストに", "例：J8（超音波）"),
            ("steam", "スチーム式", "水を沸かして蒸気に", "例：山善 KKS1-B25E"),
            ("filter", "気化式", "ぬれたフィルターに風を当てる", "例：パナソニック FE-KX07D"),
            ("mix", "ハイブリッド式", "2つの方式の組み合わせ", "例：ハイブリッド加湿器 5L"),
        ]),
        _src([("パナソニック 加湿器の方式", "https://panasonic.jp/life/air/170023.html"), ("アイリスオーヤマ 加湿器の種類", "https://www.irisohyama.co.jp/plusoneday/electronics/449")]),
        ["超音波式：手入れはこまめに", "スチーム式：吹き出し口が熱い", "気化式：吹き出し口は熱くなりにくい", "加湿の量は mL/h で表示"]),
    "hair-dryer": _fig(
        "hd", "ドライヤーのしくみ", "ドライヤーのしくみの図解",
        "空気を吸って、あたためて、吹き出すよ",
        _flow([
            ("air_in", "① 空気を吸い込む", "吸込口から取り込む"),
            ("fan", "② ファンで風をつくる", "モーターでファンが回る"),
            ("coil", "③ ヒーターであたためる", "温風のとき、風がヒーターを通る"),
            ("air_out", "④ 吹き出す", "吹出口から出る"),
        ]),
        _src([("BCN（ドライヤーの手入れ）", "https://www.bcnretail.com/topics_detail9/stk20231215_386483.html"), ("MONOist（ドライヤーの熱のモデル）", "https://monoist.itmedia.co.jp/mn/articles/2407/18/news008.html")]),
        ["冷風：ヒーターを止めて、風だけ出す", "吸込口のホコリで風量が落ちる"]),
    "drum-washer": _fig(
        "dw", "ドラム式の「乾かし方」3つ", "ドラム式洗濯機の乾燥方式の図解",
        "乾かし方で、電気代や時間が変わるよ",
        _row([
            ("heatpump", "ヒートポンプ式", "湿った空気を冷やして除湿し、温め直して送る", "この記事：パナソニック・東芝・アクア"),
            ("heater", "ヒーター式", "ヒーターで温めた風を衣類に当てる", "この記事：アイリスオーヤマ"),
            ("iron", "風アイロン", "高速の風でしわを伸ばして乾かす", "この記事：日立"),
        ]),
        _src([("家電Watch（しくみ）", "https://kaden.watch.impress.co.jp/docs/column/shikumi/2050368.html"), ("パナソニック（乾燥方式）", "https://panasonic.jp/wash/select/dry.html")]),
        ["ヒートポンプ式：低めの温度で乾かす", "ヒーター式：高めの温度の風で乾かす"]),
}


def _apply_mech(t, slug):
    fig = MECH.get(slug)
    if not fig:
        return t, 0
    name = re.search(r"<!--mbm:(\w+)-->", fig).group(1)
    t = re.sub(rf"<!--mbm:{name}-->.*?<!--/mbm:{name}-->", "", t, flags=re.S)
    if "<!--/vis-->" in t:
        i = t.find("<!--/vis-->") + len("<!--/vis-->")
    else:
        m = re.search(r"<h2 id=s1\b", t)
        if not m:
            return t, 0
        i = m.start()
    return t[:i] + fig + t[i:], 1


def apply(slug, site=None):
    site = Path(site or SITE)
    path = site / "articles" / f"{slug}.html"
    if not path.exists():
        return 0
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    t = path.read_text(encoding="utf-8")
    t0 = t
    n = 0
    if slug in specs.get("cards", {}):
        t, k = _apply_cards(t, specs["cards"][slug])
        n += k
    t, k = _apply_mech(t, slug)
    n += k
    if n and "id=ymlcss" not in t:
        t = re.sub(r"</head>", CSS + "</head>", t, count=1) if "</head>" in t else CSS + t
    if t != t0:
        path.write_text(t, encoding="utf-8")
    try:   # 重複した文の削除（2026-12-16。bot/data/dedupe.json）
        import dedupe
        dedupe.apply(slug, site)
    except Exception as e:
        print("重複削除の段に失敗", str(e)[:80])
    return n


def slugs():
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    return sorted(set(specs.get("cards", {})) | set(MECH))


def apply_all(site=None):
    return {s: apply(s, site) for s in slugs()}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for s in sys.argv[1:]:
            print(s, apply(s))
    else:
        print(apply_all())
