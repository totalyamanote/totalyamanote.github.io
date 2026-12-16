#!/usr/bin/env python3
"""長い文章を、案内役キャラ＋図に直す部品（2026-12-16 持ち主「わかりにくい・文章が長くて読みにくい部分をキャラや図にして」）。

部品（どれも記事の本文・表にある文だけを使う。足さない・盛らない）
  cards   … 「各社をひとことで」：サービスごとの説明（h3 ＋ 「ひとことで：」の1行）を、色つきの名前＋1行にまとめた一覧。記事から自動で取り出す
  route   … 「あなたはどれ？」：目的別の選び方（div.pk）を、「こんな人 → 合う会社」の分かれ道にした図。記事から自動で取り出す
  steps   … 番号つきのステップ（手で指定。本文にある内容だけ）
  timeline… 日付つきの流れ（手で指定。本文にある日付だけ）

使い方：data/mascot_blocks.json に slug を足す → `python3 site/bot/mascot_blocks.py <slug>`（<!--mb:…--> の目印で毎回入れ替え。何度回しても同じ）。
毎朝の更新（bf_article.py）でも apply_all() が回るので、記事を作り直されても戻る。
元の文章は消さない。長い手順・日付の箇条書きだけ、図の下の「くわしく」（<details>）にまとめる。
"""
import json, os, re, sys, html
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mascot  # noqa: E402

BASE = Path(__file__).resolve().parent
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
ROOT = BASE.parent.parent
# 指定ファイルはリポジトリの中（bot/data）に置く＝クラウドの毎朝の更新でも読める（2026-12-16）。昔の置き場所は予備
SPECS = BASE / "data" / "mascot_blocks.json"
if not SPECS.exists():
    SPECS = ROOT / "data" / "mascot_blocks.json"
esc = html.escape

CSS = (
    "<style id=ymbcss>"
    ".ymb{margin:18px 0}"
    ".ymb .ym-say{margin:0 0 10px}"
    ".ymb-ul{list-style:none;margin:0;padding:0;display:grid;gap:8px}"
    ".ymb-row{display:flex;gap:10px;align-items:flex-start;border:1px solid var(--line,#e6dfd5);border-radius:12px;padding:10px 12px;background:var(--card,#fff);color:var(--fg,#1f1b16);text-decoration:none}"
    "a.ymb-row:hover{border-color:#E86840}"
    ".ymb-chip{flex:none;box-sizing:border-box;width:8.4em;color:#fff;font-weight:800;font-size:14px;line-height:1.4;border-radius:8px;padding:5px 6px;text-align:center;overflow-wrap:break-word}"
    ".ymb-one{font-size:15px;line-height:1.7;min-width:0;overflow-wrap:anywhere}"
    ".ymb-q{background:#FFD4BA;color:#3A2A22;font-weight:800;font-size:15px;line-height:1.55;padding:8px 12px;border-radius:10px 10px 0 0}"
    ".ymb-rt li{border:2px solid var(--fg,#3A2A22);border-radius:12px;overflow:hidden;background:var(--card,#fff)}"
    ".ymb-f{margin:0;padding:8px 12px 0;font-size:15px;line-height:1.7;overflow-wrap:anywhere}"
    ".ymb-go{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:9px 12px;font-size:15px}"
    ".ymb-go:before{content:'▼';font-size:13px;color:#E86840;flex:none}"
    ".ymb-go .ymb-chip{width:auto;min-width:0;padding:4px 10px;text-decoration:none;display:inline-block}"
    ".ymb-st{list-style:none;margin:0;padding:0;display:grid;gap:10px;counter-reset:ymbs}"
    ".ymb-st>li{display:flex;gap:10px;align-items:flex-start;border:1px solid var(--line,#e6dfd5);border-radius:12px;padding:10px 12px;background:var(--card,#fff);color:var(--fg,#1f1b16)}"
    ".ymb-n{flex:none;width:30px;height:30px;border-radius:50%;background:#E86840;color:#fff;font-weight:900;font-size:16px;display:flex;align-items:center;justify-content:center}"
    ".ymb-st b{font-size:16px;line-height:1.5;display:block}"
    ".ymb-st ul{margin:4px 0 0;padding-left:1.2em;font-size:15px;line-height:1.7}"
    ".ymb-st small{display:block;font-size:13px;color:var(--mut,#665d55);line-height:1.6;margin-top:3px}"
    ".ymb-tl{list-style:none;margin:0;padding:0 0 0 8px;border-left:4px solid #E86840;display:grid;gap:12px}"
    ".ymb-tl>li{position:relative;padding-left:14px;color:var(--fg,#1f1b16)}"
    ".ymb-tl>li:before{content:'';position:absolute;left:-14px;top:.55em;width:12px;height:12px;border-radius:50%;background:#E86840;border:2px solid var(--card,#fff)}"
    ".ymb-d{display:inline-block;background:#E86840;color:#fff;font-weight:800;font-size:14px;line-height:1.4;padding:2px 10px;border-radius:99px;margin-bottom:3px}"
    ".ymb-t{font-size:15px;line-height:1.7;display:block}"
    ".ymb-t small{display:block;font-size:13px;color:var(--mut,#665d55);line-height:1.6}"
    "details.ymd{margin:10px 0;border:1px dashed var(--line,#cfc6ba);border-radius:10px;padding:6px 12px;background:var(--card,#fff)}"
    "details.ymd>summary{cursor:pointer;font-weight:700;font-size:15px;line-height:1.8}"
    "@media (max-width:420px){.ymb-chip{width:8em;font-size:13.5px}.ymb-go .ymb-chip{width:auto}}"
    "</style>"
)


def _txt(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def _h2_span(t, h2_text):
    """h2（見出しの文字に h2_text を含む最初のもの）の終わりの位置と、その節の終わり（次の h2 の直前）"""
    for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", t, re.S):
        if h2_text in _txt(m.group(1)):
            nxt = re.search(r"<style[^>]*>[^<]*</style>\s*<h2 |<h2 ", t[m.end():])
            end = m.end() + (nxt.start() if nxt else len(t) - m.end())
            return m.end(), end
    return None


# ---------- 部品 ----------
def _head(text, pose):
    return f"<div class='ym-say'>{mascot.mascot(pose)}<div class='ym-bub'>{text}</div></div>"


def cards(items, title, intro, pose="point"):
    """items: [(名前, 色, ひとこと, アンカー or None)]"""
    rows = ""
    for name, col, one, anc in items:
        chip = f"<span class='ymb-chip' style='background:{esc(col)}'>{esc(name)}</span><span class='ymb-one'>{esc(one)}</span>"
        rows += (f"<li><a class='ymb-row' href='#{anc}'>{chip}</a></li>" if anc else f"<li><div class='ymb-row'>{chip}</div></li>")
    return (f"<!--mb:cards--><figure class='ym ymb' aria-label='{esc(title)}'><figcaption class='ym-tag'>{esc(title)}</figcaption>"
            f"{_head(intro, pose)}<ul class='ymb-ul'>{rows}</ul></figure><!--/mb:cards-->")


def route(items, title, intro, pose="point"):
    """items: [(こんな人, [(名前, 色, アンカー or None), ...])]"""
    lis = ""
    for it in items:
        q, chips = it[0], it[1]
        fact = it[2] if len(it) > 2 else ""
        cs = ""
        for name, col, anc in chips:
            c = f"<span class='ymb-chip' style='background:{esc(col)}'>{esc(name)}</span>"
            cs += f"<a href='#{anc}' style='text-decoration:none'>{c}</a>" if anc else c
        ft = f"<p class='ymb-f'>{fact}</p>" if fact else ""   # 元の目的別の段にあった説明の一文（事実はここに移した）
        lis += f"<li><div class='ymb-q'>{esc(q)}</div>{ft}<div class='ymb-go'>{cs}</div></li>"
    return (f"<!--mb:route--><figure class='ym ymb ymb-rt' aria-label='{esc(title)}'><figcaption class='ym-tag'>{esc(title)}</figcaption>"
            f"{_head(intro, pose)}<ul class='ymb-ul'>{lis}</ul></figure><!--/mb:route-->")


def steps(items, title, intro, pose="point"):
    """items: [{"t": 見出し, "lines": [...], "note": 補足}]  本文にある内容だけ"""
    lis = ""
    for i, it in enumerate(items, 1):
        ul = ("<ul>" + "".join(f"<li>{x}</li>" for x in it.get("lines", [])) + "</ul>") if it.get("lines") else ""
        note = f"<small>{it['note']}</small>" if it.get("note") else ""
        pre = f"<small>{it['pre']}</small>" if it.get("pre") else ""
        lis += f"<li><span class='ymb-n'>{i}</span><div><b>{it['t']}</b>{pre}{ul}{note}</div></li>"
    return (f"<!--mb:steps--><figure class='ym ymb' aria-label='{esc(title)}'><figcaption class='ym-tag'>{esc(title)}</figcaption>"
            f"{_head(intro, pose)}<ol class='ymb-st'>{lis}</ol></figure><!--/mb:steps-->")


def timeline(items, title, intro, pose="point"):
    """items: [{"d": 日付, "t": 内容, "note": 補足}]  本文にある日付だけ"""
    lis = ""
    for it in items:
        note = f"<small>{it['note']}</small>" if it.get("note") else ""
        lis += f"<li><span class='ymb-d'>{it['d']}</span><span class='ymb-t'>{it['t']}{note}</span></li>"
    return (f"<!--mb:timeline--><figure class='ym ymb' aria-label='{esc(title)}'><figcaption class='ym-tag'>{esc(title)}</figcaption>"
            f"{_head(intro, pose)}<ol class='ymb-tl'>{lis}</ol></figure><!--/mb:timeline-->")


# ---------- 記事から取り出す ----------
def extract_cards(t, h2_text="サービスごとの特徴と注意点"):
    sp = _h2_span(t, h2_text)
    if not sp:
        return []
    b = t[sp[0]:sp[1]]
    out = []
    parts = list(re.finditer(r"<h3><span class=cb style='background:([^']+)'>(.*?)</span></h3>", b, re.S))
    for i, m in enumerate(parts):
        seg = b[m.end(): parts[i + 1].start() if i + 1 < len(parts) else len(b)]
        one = re.search(r"<p class=one>(?:ひとことで：)?(.*?)</p>", seg, re.S)
        if not one:
            continue
        pre = b[max(0, m.start() - 160): m.start()]
        a = re.findall(r"id=['\"]?(sv-\d+)", pre)
        out.append((_txt(m.group(2)), m.group(1), _txt(one.group(1)), a[-1] if a else None))
    return out


def extract_route(t, h2_text="目的別の選び方"):
    sp = _h2_span(t, h2_text)
    if not sp:
        return []
    b = t[sp[0]:sp[1]]
    out = []
    for m in re.finditer(r"<div id=pk\d+ id=pk\d+[^>]*><span>(.*?)</span>(.*?)(?=<div id=pk\d+ id=pk|</div></div>|$)", b, re.S):
        q = _txt(m.group(1))
        chips = []
        for a in re.finditer(r"<a class='gobtn svcb'[^>]*background:([^;']+)[^>]*href='([^']*)'[^>]*>(.*?)</a>", m.group(2), re.S):
            name = re.sub(r"を見る\s*›?$", "", _txt(a.group(3))).strip()
            chips.append((name, a.group(1), a.group(2)[1:] if a.group(2).startswith("#") else None))
        if not chips:   # 外部ボタンだけの記事（図には名前だけ出す）
            col = re.search(r"border-left-color:([^;'\"]+)", m.group(0))
            for a in re.finditer(r"<a class='gobtn[^>]*background:([^;']+)[^>]*>(.*?)</a>", m.group(2), re.S):
                chips.append((re.sub(r"を見る\s*›?$", "", _txt(a.group(2))).strip(), a.group(1), None))
        fm = re.search(r"<p>(.*?)</p>", m.group(2), re.S)
        fact = fm.group(1).strip() if fm else ""
        if q and chips:
            out.append((q, chips, fact))
    return out


# ---------- 記事に入れる ----------
def _fold_after_h2(t, h2_text, summary):
    """h2 の直後の <div class=box>…</div> を「くわしく」にたたむ（すでにたたんであれば何もしない）。内側に div が無いものだけ"""
    sp = _h2_span(t, h2_text)
    if not sp:
        return t
    # 図の目印ブロックを飛ばした先
    pos = sp[0]
    m = re.compile(r"(?:<!--mb:\w+-->.*?<!--/mb:\w+-->\s*)*", re.S).match(t, pos)
    pos = m.end() if m else pos
    bm = re.compile(r"<div class=box>((?:(?!<div).)*?)</div>", re.S).match(t, pos)
    if not bm:
        return t
    return t[:pos] + f"<details class='ymd'><summary>{esc(summary)}</summary>{bm.group(0)}</details>" + t[bm.end():]


def _drop_box_after_h2(t, h2_text):
    """図の直後の <div class=box>…</div>（元の説明）を削除する。くわしく（<details class=ymd>）にたたんである場合もまとめて削除"""
    sp = _h2_span(t, h2_text)
    if not sp:
        return t
    pos = sp[0]
    m = re.compile(r"(?:<!--mb:\w+-->.*?<!--/mb:\w+-->\s*)*", re.S).match(t, pos)
    pos = m.end() if m else pos
    bm = re.compile(r"<div class=box>((?:(?!<div).)*?)</div>", re.S).match(t, pos)
    if not bm:
        return t
    return t[:pos] + t[bm.end():]


def _unfold(t):
    return re.sub(r"<details class='ymd'><summary>[^<]*</summary>(<div class=box>.*?</div>)</details>", r"\1", t, flags=re.S)


PK_RE = re.compile(r"(<div id=pk\d+ id=pk\d+[^>]*>)(<span>.*?</span>)(.*?)(</div>)(?=<div id=pk|</div>|\s*$)", re.S)


def _trim_pk(t, h2_text):
    """元の目的別の段から、図（route）に移した部分を削除する：説明の一文（図へ移した）・同じ行き先のボタン（図に同じものがある）。
    楽天のボタンなど、図にないものが残る行は、見出し（こんな人は）とそのボタンだけ残す。何も残らない行は消す"""
    sp = _h2_span(t, h2_text)
    if not sp:
        return t
    b = t[sp[0]:sp[1]]

    def fix(m):
        rest = re.sub(r"<p>.*?</p>", "", m.group(3), count=1, flags=re.S)
        rest = re.sub(r"<a class='gobtn svcb'[^>]*href='#[^']*'[^>]*>.*?</a>\s*", "", rest, flags=re.S)
        return "" if not rest.strip() else m.group(1) + m.group(2) + rest + m.group(4)

    b2 = PK_RE.sub(fix, b)
    b2 = re.sub(r"<div class=pk>\s*</div>", "", b2)
    return t[:sp[0]] + b2 + t[sp[1]:]


def build(slug, spec, t):
    k = spec["kind"]
    if k == "cards":
        items = extract_cards(t, spec.get("h2", "サービスごとの特徴と注意点"))
        if len(items) < 3:
            return None
        return cards(items, spec.get("title", "ひとことで見る"), spec["intro"].replace("{n}", str(len(items))), spec.get("pose", "point"))
    if k == "route":
        items = extract_route(t, spec.get("h2", "目的別の選び方"))
        if len(items) < 3:
            return None
        return route(items, spec.get("title", "あなたはどれ？"), spec["intro"], spec.get("pose", "point"))
    if k == "steps":
        return steps(spec["items"], spec["title"], spec["intro"], spec.get("pose", "point"))
    if k == "timeline":
        return timeline(spec["items"], spec["title"], spec["intro"], spec.get("pose", "point"))
    return None


def apply(slug, site=None):
    """記事に入れる（何度回しても同じ）。指定が無い・記事が無いときは何もしない。戻り値＝入れた図の数"""
    site = Path(site) if site else SITE
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    path = site / "articles" / f"{slug}.html"
    if slug not in specs or not path.exists():
        return 0
    t = path.read_text(encoding="utf-8")
    saved = {m.group(1): m.group(0) for m in re.finditer(r"<!--mb:(cards|route)-->.*?<!--/mb:\1-->", t, re.S)}
    t = re.sub(r"<!--mb:(\w+)-->.*?<!--/mb:\1-->", "", t, flags=re.S)
    t = re.sub(r"<!--mb:(\w+)-->.*?<!--/mb:\1-->", "", t, flags=re.S)
    t = _unfold(t)
    n = 0
    first = True
    for spec in specs[slug]:
        blk = build(slug, spec, t)
        fresh_route = True
        if blk and spec["kind"] == "cards":
            # 各社の「ひとことで：」は一覧（cards）と同じ文なので、本文側を削除する（重複。文は一覧に残る）
            sp0 = _h2_span(t, spec["h2"])
            if sp0:
                body = re.sub(r"<p class=one>(?:ひとことで：)?.*?</p>", "", t[sp0[0]:sp0[1]], flags=re.S)
                t = t[:sp0[0]] + body + t[sp0[1]:]
        elif blk is None and spec["kind"] == "cards" and "cards" in saved:
            blk = saved["cards"]   # 前回、本文側の文を削除済み：前回の一覧をそのまま使う
        elif blk is None and spec["kind"] == "route" and "route" in saved:
            blk = saved["route"]   # 前回、元の目的別の段（説明・ボタン）は図に移して削除済み：前回の図をそのまま使う
            fresh_route = False
        sp = _h2_span(t, spec["h2"]) if blk else None
        if not blk or not sp:
            continue
        if first:
            css = CSS if mascot.CSS in t else mascot.CSS + CSS
            blk = f"<!--mb:css-->{css}<!--/mb:css-->" + blk
            first = False
        t = t[:sp[0]] + blk + t[sp[0]:]
        n += 1
        if spec["kind"] == "route" and fresh_route:
            t = _trim_pk(t, spec["h2"])
        if spec.get("drop_box"):
            t = _drop_box_after_h2(t, spec["h2"])   # 元の説明は図に全部移したので削除（重複）
        elif spec.get("fold"):
            t = _fold_after_h2(t, spec["h2"], spec["fold"])
    path.write_text(t, encoding="utf-8")
    try:   # 重複した文の削除（2026-12-16。bot/data/dedupe.json）
        import dedupe
        dedupe.apply(slug, site)
    except Exception as e:
        print("重複削除の段に失敗", str(e)[:80])
    return n


def apply_all(site=None):
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    return {s: apply(s, site) for s in specs}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for s in sys.argv[1:]:
            print(s, apply(s))
    else:
        print(apply_all())
