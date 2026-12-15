"""トップ（site/index.html）を「軸」のハブにする後処理。run_daily.py が index.html を書いた後に実行する（何度実行しても同じ結果）。

- ロゴ付きの固定ヘッダー（セール／マンガ／比較記事／毎朝の最安）
- 上から：セール特集（イベント記事）→ マンガ（表紙カード）→ 比較記事（商品画像カード）→ 実質最安（既存）
- 比較記事（site/articles/*.html）とセール日程ページにも同じヘッダーを入れる
- 使い方：python3 gen_hub.py
"""
import datetime
from gen_search import sbar
import html
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"
esc = html.escape

LOGO = ("<svg viewBox='0 0 32 32' width=30 height=30 aria-hidden=true><defs><linearGradient id=hl x1=0 y1=0 x2=1 y2=1><stop offset=0 stop-color='#bf0000'/><stop offset=1 stop-color='#f59e0b'/></linearGradient></defs>"
        "<rect x=2 y=3 width=28 height=26 rx=7 fill='url(#hl)'/><text x=16 y=22 text-anchor=middle font-size=15 font-weight=900 fill='#fff' font-family='Hiragino Sans,Meiryo,sans-serif'>実</text>"
        "<circle cx=25 cy=8 r=3.4 fill='#ffd400' stroke='#fff' stroke-width=1.2/></svg>")

CSS = """<style id=hubcss>
.hbar{position:sticky;top:0;z-index:20;display:flex;align-items:center;justify-content:space-between;gap:8px;margin:0 -16px 14px;padding:8px 16px;background:rgba(255,255,255,.93);background:rgba(255,255,255,.95);border-bottom:1px solid var(--line,#e7e5e4)}

.hlogo{display:flex;align-items:center;gap:10px;text-decoration:none;color:inherit;font-weight:900;font-size:19px;white-space:nowrap;flex:none}.hlogo small{display:block;font-size:10px;letter-spacing:.14em;color:var(--mut,#665d55);font-weight:800;line-height:1}
.hbar{flex-wrap:wrap;row-gap:6px}.hnav{display:flex;flex:1;justify-content:flex-end;align-items:center;gap:8px;flex-wrap:wrap;row-gap:6px;overflow:visible;white-space:normal;padding:2px 2px 4px}@media (max-width:700px){.hnav{order:3;flex-basis:100%;justify-content:flex-start;gap:8px;border-top:1px solid var(--line,#e7e5e4);padding-top:8px}}.hnav a{flex:none;display:inline-flex;align-items:center;gap:5px;font-size:13px;font-weight:900;text-decoration:none;color:#fff;border-radius:99px;padding:7px 14px;line-height:1;box-shadow:0 2px 0 rgba(0,0,0,.20);transition:transform .12s,box-shadow .12s}.hnav a:hover{transform:translateY(-1px);box-shadow:0 3px 0 rgba(0,0,0,.22)}.hnav a:active{transform:translateY(1px);box-shadow:0 0 0 rgba(0,0,0,.2)}.hnav a.nb-sale{background:linear-gradient(135deg,#e11d48,#f97316)}.hnav a.nb-daily{background:linear-gradient(135deg,#0f766e,#14b8a6)}.hnav a.nb-cmp{background:linear-gradient(135deg,#1d4ed8,#38bdf8)}
.nb-vid{background:linear-gradient(135deg,#7c3aed,#a78bfa)}.hnav a.nb-game{background:linear-gradient(135deg,#0f766e,#22c55e)}.hnav a.nb-fashion{background:linear-gradient(135deg,#be185d,#f472b6)}.hnav a.nb-furu{background:linear-gradient(135deg,#b45309,#f59e0b)}.hnav a.mgbtn{background:linear-gradient(135deg,#be123c,#fb7185);font-weight:900}.hnav a:focus-visible{outline:3px solid #fde047;outline-offset:2px}@media (max-width:480px){.hnav{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;overflow:visible}.hnav a{padding:8px 2px;font-size:11px;justify-content:center;gap:3px}}
.hhero{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.hhero h1{margin:0;font-size:15px;line-height:1.5;font-weight:800}.hhero p{margin:2px 0 0;font-size:12px;color:var(--mut,#665d55)}
.hkick{display:none}
.hsec{margin:18px 0}.hsec>h2{font-size:18px;margin:0 0 8px;padding-left:10px;border-left:5px solid #bf0000;display:flex;justify-content:space-between;align-items:baseline}.hsec>h2 a{font-size:12px;font-weight:700;text-decoration:none;color:var(--mut,#665d55)}
.hsale{display:flex;gap:14px;align-items:center;text-decoration:none;color:#fff;border-radius:16px;padding:16px 18px;background:linear-gradient(135deg,#0b0b0b,#3b0a0a 55%,#bf0000);box-shadow:0 4px 14px rgba(0,0,0,.2)}
.hsale b{font-size:17px;line-height:1.4}.hsale .chips{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap}.hsale .chip{font-size:11px;font-weight:800;border-radius:99px;padding:2px 9px;background:#fff;color:#bf0000}
.hrow{display:flex;gap:12px;overflow-x:auto;padding:4px 2px 10px;scroll-snap-type:x mandatory}
.hm{flex:0 0 132px;scroll-snap-align:start;text-decoration:none;color:inherit;text-align:center}
.hm img{width:132px;height:188px;object-fit:cover;border-radius:8px;box-shadow:0 4px 12px rgba(0,0,0,.25);display:block}
.hm b{display:block;font-size:13px;line-height:1.35;margin-top:6px}.hm span{display:inline-block;margin-top:3px;font-size:11px;font-weight:800;border-radius:99px;padding:1px 8px;background:#15803d;color:#fff}
.hmore{margin-top:12px}.hmore summary{cursor:pointer;list-style:none;text-align:center;font-weight:800;font-size:14px;color:#bf0000;border:1px solid #bf0000;border-radius:99px;padding:8px 14px}.hmore summary::-webkit-details-marker{display:none}.hmore[open] summary{margin-bottom:12px}.hmore .hgrid{margin-top:0}.hgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px}
.ha{display:flex;flex-direction:column;text-decoration:none;color:inherit;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:14px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.06);transition:transform .15s}.ha:hover{transform:translateY(-2px)}
.ha img{width:100%;height:150px;object-fit:contain;background:#fff}.ha b{padding:8px 12px 12px;font-size:13px;line-height:1.45}
.ha .tag{margin:8px 12px 0;align-self:flex-start;font-size:11px;font-weight:800;color:#bf0000;border:1px solid #bf0000;border-radius:99px;padding:0 8px}
@media (max-width:480px){.hgrid{grid-template-columns:1fr 1fr}.hm{flex-basis:112px}.hm img{width:112px;height:160px}}

/*zozo*/body{background:#fff}.cards{display:grid;grid-template-columns:repeat(3,1fr)!important;gap:22px 12px!important}@media (max-width:700px){.cards{grid-template-columns:repeat(3,1fr)!important;gap:16px 0!important;margin-left:-16px;margin-right:-16px}}
.card{border:0!important;border-radius:0!important;box-shadow:none!important;padding:0!important;background:transparent!important;gap:3px!important;transform:none!important}
.card img{width:100%;aspect-ratio:1/1!important;object-fit:contain!important;background:#f6f6f6!important;border-radius:0!important}
.card .gtag{position:absolute;left:0;top:0;z-index:2;background:#222;color:#fff!important;font-size:9px;font-weight:700;padding:1px 5px;line-height:1.4}.card.yh .gtag{display:none!important}
.card{display:grid!important;grid-template-columns:100%;align-content:start}.card>img,.card>.hot{grid-column:1;grid-row:1}.card>.hot{position:static!important;align-self:end;justify-self:start;z-index:2;margin:0!important;border-radius:0!important;box-shadow:none!important;background:#e60012!important;color:#fff!important;font-size:8.5px!important;font-weight:700!important;padding:1px 5px!important;line-height:1.4;width:auto}
.card .nm{white-space:normal!important;display:-webkit-box!important;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:12.5px!important;color:#000;font-weight:400;line-height:1.5;min-height:3em;padding:6px 8px 0}
.card .yen{font-size:16px!important;font-weight:700!important;color:#222!important;padding:0 8px}.card:has(.hot) .yen{color:#e60012!important}
.card .pts,.card .rv,.card .pt{font-size:11.5px!important;color:#000!important;font-weight:400!important;padding:0 8px}.card .eff2{align-self:flex-start;margin:0 8px;background:none!important;color:#222!important;font-size:12px!important;font-weight:700!important;padding:0!important;border-bottom:2px solid #e60012;border-radius:0!important}
.card .go{margin:6px 8px 0!important;background:none!important;color:#555!important;border:1px solid #ccc;border-radius:0!important;font-weight:700;padding:6px!important}
#fashion .zg{grid-template-columns:repeat(3,1fr)}.card .go.ygo,.card .go.amz{background:none!important;color:#555!important}
@media (prefers-color-scheme:dark){body{background:#111}.card img{background:#222!important}.card .nm,.card .pts,.card .rv{color:#ddd!important}.card .yen,.card .eff2{color:#eee!important}.card .go{color:#ccc!important;border-color:#555}}
.ha{border:0!important;border-radius:0!important;box-shadow:none!important;background:transparent!important}.ha:hover{transform:none!important}
.ha img{height:150px!important;object-fit:contain!important;background:#f3f3f3!important}.ha b{padding:8px 0 4px!important;font-size:13px;font-weight:700;line-height:1.5}.ha .tag{display:none!important}
.hmorebtn,.hmore summary{border-radius:0!important}

/*ztile*/.zg{display:grid;grid-template-columns:repeat(4,1fr);gap:22px 12px;margin:0 0 6px;background:#fff;color:#000;padding:10px 0}@media (max-width:700px){.zg{grid-template-columns:repeat(3,1fr);gap:16px 0;margin:0 -16px 6px}.zc{padding:0}.zc>.zb,.zc>.zn,.zc>.zprow,.zc>.zpt,.zc>.zrv{padding:0 8px}.zi{aspect-ratio:1/1}.zb{font-size:12px;margin-top:6px}.zn{font-size:11px;-webkit-line-clamp:1;min-height:1.5em}.zp{font-size:15px}.zpt,.zrv{font-size:10px}.zorig{display:none}.zoff{font-size:10px;padding:2px 6px}.zrk{font-size:12px;min-width:20px}}.zc{display:flex;flex-direction:column;gap:3px;text-decoration:none;color:#000!important;min-width:0}.zi{position:relative;display:block;aspect-ratio:1/1;background:#fff;overflow:hidden}.zi img{width:100%;height:100%;object-fit:contain;display:block}.zoff{position:absolute;left:0;bottom:0;background:#e60012;color:#fff;font-size:11px;font-weight:700;padding:3px 8px}.zrk{position:absolute;left:0;top:0;background:#222;color:#fff;font-size:13px;font-weight:700;min-width:24px;padding:3px 7px;text-align:center}.zb{font-size:13px;font-weight:700;margin-top:6px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;letter-spacing:.02em}.zn{font-size:12px;color:#000;line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:3em}.zprow{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap}.zp{font-size:16px;font-weight:700}.zp.zred{color:#e60012}.zorig{font-size:11px;color:#999}.zpt,.zrv{font-size:11px;color:#000}.zrv{color:#000}.zrv small{color:#999}.zmore{display:block;text-align:center;border:1px solid #ccc;color:#222!important;text-decoration:none;font-size:13px;font-weight:700;padding:11px;margin:10px 0 4px}.zmore{background:#111!important;color:#eee!important;border-color:#444!important}</style>"""


HDR_STYLE = ("<style id=hdrcss>"
             ".hbar{position:sticky;top:0;z-index:30;display:flex;align-items:center;justify-content:space-between;gap:8px;margin:0 -16px 8px;padding:8px 16px;background:rgba(255,255,255,.96);border-bottom:1px solid var(--line,#e7e5e4)}"
             "@media (prefers-color-scheme:dark){.hbar{background:rgba(28,25,23,.96)}}"
             ".hlogo{display:flex;align-items:center;gap:10px;text-decoration:none;color:inherit;font-weight:900;font-size:19px;white-space:nowrap;flex:none}.hlogo small{display:block;font-size:10px;letter-spacing:.14em;color:var(--mut,#665d55);font-weight:800;line-height:1}"
             "@media (max-width:420px){.hlogo{gap:6px;font-size:17px}.hlogo img{width:36px;height:36px}.hsecbtn{font-size:11px;padding:5px 9px;margin-left:6px}.hdrop>summary{padding:8px 12px;font-size:13px}.hlogo span{white-space:nowrap}}.hsecbtn{margin-left:10px;flex:none;white-space:nowrap;background:#111;color:#fff!important;border-radius:99px;padding:6px 12px;font-weight:900;font-size:12px;text-decoration:none}.hsecbtn[hidden]{display:none}.hdrop{margin-left:auto}.hdrop>summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:8px;padding:9px 16px;border-radius:99px;background:#111;color:#fff;font-weight:900;font-size:14px;line-height:1;user-select:none}"
             ".hdrop>summary::-webkit-details-marker{display:none}.hdrop>summary i{font-style:normal;font-size:17px}.hdrop[open]>summary{background:#bf0000}.hdrop>summary:focus-visible{outline:3px solid #fde047;outline-offset:2px}"
             ".hpanel{position:absolute;left:0;right:0;top:100%;max-height:calc(100vh - 62px);overflow:auto;background:var(--card,#fff);border-bottom:1px solid var(--line,#e7e5e4);box-shadow:0 12px 28px rgba(0,0,0,.2);padding:6px 16px 22px}"
             ".hpin{max-width:860px;margin:0 auto}.hpanel .sbar{margin:10px 0 4px}"
             ".hgrp{margin:16px 0 0;padding-left:12px;border-left:5px solid var(--c,#bf0000)}.hgt{font-size:13px;font-weight:900;letter-spacing:.06em;color:var(--c,#bf0000)}"
             ".hlk{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}.hlk a{display:inline-block;padding:10px 15px;border:1px solid var(--line,#e7e5e4);border-radius:12px;background:var(--bg,#fafaf9);color:inherit;text-decoration:none;font-weight:800;font-size:14px;line-height:1.2}"
             ".hlk a:hover,.hlk a:focus-visible{border-color:var(--c,#bf0000);outline:none}.hlk a.big{background:var(--c,#bf0000);border-color:var(--c,#bf0000);color:#fff}.hlk a.redtxt{color:#e11d48;border:2px solid #e11d48;font-weight:900;font-size:15px}"
             ".hsns{margin:18px 0 0;display:flex;align-items:center;gap:8px;font-size:12px;color:var(--mut,#665d55)}"
             "</style>")


def _sale_url():
    """メニューの「セール」の行き先（今の主役のセール記事・site/bot/hub.py）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("bothub", str(SITE / "bot" / "hub.py"))
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    return h.current_sale_url()


def header(up=""):
    """全ページ共通のメニュー：ロゴとメニューボタンだけ。ボタンを押すと、買い物・動画・マンガ・ゲームのリンクがまとめて開く（2026-11-25 持ち主「隠すメニューにしよう」）。JSなしで動く <details>。"""
    def grp(title, color, big, links, red=False):
        return (f"<div class=hgrp style='--c:{color}'><div class=hgt>{title}</div><div class=hlk>"
                + f"<a class='{'redtxt' if red else 'big'}' href='{up}{big[0]}'>{big[1]}</a>" + "".join(f"<a href='{up}{u}'>{t}</a>" for u, t in links) + "</div></div>")
    panel = (grp("買い物", "#e11d48", ("index.html", "🛒 やまのて物販"), [("compare/index.html", "📊 比較記事"), ("sale.html", "セール日程"), (_sale_url(), "🛍️ セール")], red=True)
             + grp("ファッション", "#b45309", ("fashion/index.html", "👗 やまのて ファッション"), [("fashion/outer.html", "アウター"), ("fashion/onepiece.html", "ワンピース"), ("fashion/knit.html", "ニット"), ("fashion/pants.html", "パンツ"), ("fashion/boots.html", "ブーツ"), ("fashion/sneaker.html", "スニーカー"), ("fashion/bag.html", "バッグ"), ("fashion/wallet.html", "財布")])
             + grp("動画", "#7c3aed", ("video/index.html", "🎬 やまのて動画"), [("video/movie.html", "映画"), ("video/drama.html", "ドラマ"), ("video/anime.html", "アニメ"), ("video/theme/mihoudai.html", "見放題"), ("video/faq.html", "Q&amp;A")])
             + grp("マンガ", "#be123c", ("manga/index.html", "📚 やまのてマンガ"), [("manga/theme/free-now.html", "いま無料"), ("manga/new-releases.html", "新刊"), ("manga/store-compare.html", "ストア比較"), ("manga/faq.html", "Q&amp;A")])
             + grp("ゲーム", "#0f766e", ("game/index.html", "🎮 やまのて ゲーム"), [("game/ps5.html", "PS5"), ("game/switch2.html", "Switch 2"), ("game/switch.html", "Switch")])
             + grp("インスタで紹介した商品", "#c13584", ("instagram/index.html", "📷 インスタで紹介した商品"), [("instagram/index.html#fashion", "ファッション"), ("instagram/index.html#food", "年末の食品"), ("instagram/index.html#game", "ゲーム"), ("instagram/index.html#manga", "マンガ"), ("instagram/index.html#video", "動画")]))
    return (HDR_STYLE + f"<header class=hbar><a class=hlogo href='{up}index.html' aria-label='トップへ'><img src='{up}img/brand/logo_v8.png' width=42 height=42 alt='やまのて'><span><small>YAMANOTE</small>やまのて</span></a>"
            f"<a class=hsecbtn id=hsec hidden href='#'></a><script>(function(){{var m=[['game','🎮 ゲームトップ','game/index.html'],['video','🎬 動画トップ','video/index.html'],['manga','📚 マンガトップ','manga/index.html'],['fashion','👗 服トップ','fashion/index.html']],p=location.pathname,a=document.getElementById('hsec');for(var i=0;i<m.length;i++){{if(p.indexOf('/'+m[i][0]+'/')===0){{if(/\\/index\\.html$/.test(p)||/\\/$/.test(p)){{if(p.split('/').length<=3)break}}a.textContent=m[i][1];a.href='{up}'+m[i][2];a.hidden=false;break}}}}}})()</script>"
            f"<details class=hdrop><summary aria-label='メニューを開く'><i>☰</i>メニュー</summary><div class=hpanel><div class=hpin>{sbar(up)}{panel}"
            "<div class=hsns>フォロー　" + SICO + "</div></div></div></details></header>")


SICO = "<span class=sico style=\\'display:inline-flex;gap:5px;align-items:center;margin-left:10px;flex:none\\'><a href=\\'https://x.com/totalyamanote\\' rel=noopener target=_blank aria-label=\\'Xでフォロー\\' title=\\'Xでフォロー\\' style=\\'display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;background:#111;color:#fff;font-size:13px;font-weight:900;text-decoration:none;line-height:1\\'>𝕏</a><a href=\\'https://www.threads.com/@totalyamanote\\' rel=noopener target=_blank aria-label=\\'Threadsでフォロー\\' title=\\'Threadsでフォロー\\' style=\\'display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;background:#000;color:#fff;font-size:13px;font-weight:900;text-decoration:none;line-height:1\\'>@</a><a href=\\'https://bsky.app/profile/totalyamanote.bsky.social\\' rel=noopener target=_blank aria-label=\\'Blueskyでフォロー\\' title=\\'Blueskyでフォロー\\' style=\\'display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;background:#0a66d1;color:#fff;font-size:13px;font-weight:900;text-decoration:none;line-height:1\\'>🦋</a><a href=\\'https://www.instagram.com/totalyamanote/\\' rel=noopener target=_blank aria-label=\\'Instagramでフォロー\\' title=\\'Instagramでフォロー\\' style=\\'display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;background:linear-gradient(45deg,#f9a03f,#e1306c,#833ab4);color:#fff;text-decoration:none;line-height:1\\'><svg width=14 height=14 viewBox=\\'0 0 24 24\\' fill=none stroke=#fff stroke-width=2.2 aria-hidden=true><rect x=3 y=3 width=18 height=18 rx=5></rect><circle cx=12 cy=12 r=4></circle><circle cx=17.5 cy=6.5 r=1 fill=#fff stroke=none></circle></svg></a></span>"
SICO = SICO.replace("\\'", "'")


HDR_CSS = ""   # ヘッダーのCSSは header() の中（HDR_STYLE）


def sub_nav(label, items):
    """ヘッダーの下の小さなメニュー（その区画の中の移動）。items＝[(URL, 名前)]"""
    return f"<nav class=subnav aria-label='{label}のメニュー'><b>{label}</b>" + "".join(f"<a href='{u}'>{n}</a>" for u, n in items) + "</nav>"


def write_header_tpl():
    """クラウドのマンガ生成が使うヘッダーの型（@@UP@@＝サイトのトップへの相対パス）。"""
    tpl = "<!--hdr-->" + HDR_CSS + header("@@UP@@") + "<!--/hdr-->"
    for p in (HERE / "data" / "header.tpl", HERE / "site" / "bot" / "manga" / "data" / "header.tpl"):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(tpl, encoding="utf-8")


def manga_row():
    p = HERE / "data" / "manga_works.json"
    if not p.exists():
        return ""
    today = datetime.date.today()
    ws = list(json.loads(p.read_text(encoding="utf-8")).values())
    # いま無料で読めるものだけ（期限切れ・無料の表示がないものは載せない：2026-11-18 持ち主）
    ws = [w for w in ws if (w.get("free_until") and datetime.date.fromisoformat(w["free_until"]) >= today) or w.get("free_ongoing")]
    import sys as _s; _s.path.insert(0, str(HERE / "tools")); import work_low as _wl   # 検索の少ない作品はトップに載せない（2026-12-07）
    ws = [w for w in ws if not _wl.is_low(w.get("title", ""))]
    ws.sort(key=lambda w: (w.get("free_until") or "9999"))
    out = ""
    for w in ws[:12]:
        img = f"https://res.booklive.jp/{w['real_id']}/001/thumbnail/M.jpg" if w.get("real_id") else (w.get("covers") or {}).get("1", "")
        if not img:
            continue
        fu = w.get("free_until")
        badge = ""
        if fu and datetime.date.fromisoformat(fu) >= today:
            d = datetime.date.fromisoformat(fu)
            badge = f"<span>{d.month}/{d.day}まで無料</span>"
        elif w.get("free_ongoing"):
            badge = f"<span>{esc(w.get('free_label', '無料'))}</span>"
        out += (f"<a class=hm href='manga/w/{w['title_id']}.html'><img src='{esc(img)}' alt='『{esc(w['title'])}』の表紙' loading=lazy>"
                f"<b>『{esc(w['title'])}』</b>{badge}</a>")
    return out


def manga_title():
    """無料中の作品がなければ、「いま無料で…」とは書かない（期限切れの後の見出し）。"""
    p = HERE / "data" / "manga_works.json"
    today = datetime.date.today().isoformat()
    free = p.exists() and any((w.get("free_until", "") >= today and w.get("real_id")) or w.get("free_ongoing") for w in json.loads(p.read_text(encoding="utf-8")).values())
    return "いま無料で読めるマンガ" if free else "人気マンガ（あらすじ・登場人物）"


def newrel_row():
    """マンガ新刊（まもなく発売）。元データ：data/new_releases.json（gen_newrel.py）。
    電子版のページが分かるものはそこへ、なければ新刊カレンダー（自サイト）へ。表紙がまだ無い予約中の作品は、文字のカードで載せる（2026-11-22 持ち主「新刊が何もない状態だった」）。"""
    p = HERE / "data" / "new_releases.json"
    if not p.exists():
        return ""
    today = datetime.date.today()
    its = [e for e in json.loads(p.read_text(encoding="utf-8"))["items"] if today.isoformat() <= e["date"]]
    its.sort(key=lambda e: (e["date"], e["rank"]))
    out = ""
    for e in its[:10]:
        d = datetime.date.fromisoformat(e["date"])
        u = e.get("kindle") or e.get("ebj") or e.get("kobo")
        has_img = ".gif" not in e["img"]
        if has_img:
            pic = f"<img src='{esc(e['img'])}' alt='{esc(e['title'])}の表紙' loading=lazy>"
        else:
            pic = (f"<span style='display:flex;align-items:center;justify-content:center;width:100%;aspect-ratio:3/4;border-radius:8px;"
                   f"background:linear-gradient(135deg,#be185d,#fb923c);color:#fff;font-weight:800;font-size:13px;text-align:center;padding:6px;box-sizing:border-box'>NEW<br>予約受付中</span>")
        attrs = f"href='{esc(u)}' rel='sponsored nofollow noopener' target=_blank" if u else "href='manga/new-releases.html'"
        out += (f"<a class=hm {attrs}>{pic}"
                f"<b>{esc(e['title'])}</b><span style='background:#bf0000'>{d.month}/{d.day}発売</span></a>")
    return out


try:
    _SHORT = json.loads((HERE / "data" / "article_short_titles.json").read_text(encoding="utf-8"))   # 比較記事の短いタイトル（2026-11-25 持ち主「シンプルなタイトルだけに」）
except Exception:
    _SHORT = {}


def article_cards():
    # 並びは「記事を作った順（新しい順）」（2026-11-14 持ち主指定）。登録簿（articles_generated.json）の日付と登録順で並べ、
    # 登録簿にない手書きの記事はそのあと。毎朝の更新でファイルの時刻がそろっても、新しい記事が先頭に来る。
    # 投稿日時は data/article_posted.json（初めて公開した時刻）。載っていない記事は git の最初のコミット時刻、なければ今の時刻で登録する。
    pf = HERE / "data" / "article_posted.json"
    posted = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else {}
    for f in (SITE / "articles").glob("*.html"):
        if f.stem not in posted:
            import subprocess
            r = subprocess.run(["git", "log", "--diff-filter=A", "--format=%aI", "--", f"articles/{f.name}"], cwd=SITE, capture_output=True, text=True).stdout.split()
            posted[f.stem] = r[-1] if r else datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    pf.write_text(json.dumps(posted, ensure_ascii=False, indent=1), encoding="utf-8")
    arts = sorted((SITE / "articles").glob("*.html"), key=lambda f: (posted[f.stem], f.stem), reverse=True)
    out = ""
    for f in arts:
        if f.name == "black-friday-2026.html":
            continue
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        if "<!--redirect-->" in t:
            continue
        m = re.search(r"<title>(.*?)</title>", t)
        im = next((m for m in re.finditer(r"<img [^>]*?src=['\"]?([^'\" >]+)", t) if "img/brand" not in m.group(1)), None)
        _hp = hero_path(f.name)
        if _hp:
            im = re.match(r"(.+)", _hp)
        tag = "家電" if f.stem.startswith("electric") else ("まとめ" if f.stem == "point-up" else "比較")
        out += (f"<a class=ha href='articles/{f.name}'><span class=tag>{tag}</span>"
                + (f"<img src='{esc(im.group(1).replace('../', '', 1) if im.group(1).startswith('../') else im.group(1))}' alt='' loading=lazy>" if im else "")
                + f"<b>{esc(_SHORT.get(f.stem) or (m.group(1) if m else f.stem))}</b></a>")
    return out


def article_block():
    """トップの比較記事は新着6本だけ。すべては専用の入口（compare/）へ（2026-11-22 持ち主「漫画みたいに分ける」）。"""
    cards = re.findall(r"<a class=ha .*?</a>", article_cards(), re.S)
    n = 8   # 2026-11-25 持ち主「比較記事はトップに8本ぐらい」
    return ("<div class=hgrid>" + "".join(cards[:n]) + "</div>"
            f"<p style='text-align:center;margin:14px 0 0'><a class=hmorebtn href='compare/index.html'>比較記事をすべて見る（全{len(cards) + 1}本・カテゴリ別） →</a></p>"
            "<style>.hmorebtn{display:inline-block;text-decoration:none;font-weight:800;font-size:15px;color:#fff;background:#bf0000;border-radius:0;padding:10px 22px}</style>")


def sale_card():
    now = datetime.datetime.now()
    rak = (datetime.date(2026, 11, 19) - now.date()).days
    yah = (datetime.date(2026, 11, 22) - now.date()).days
    chips = []
    if rak >= 0:
        chips.append(f"楽天 11/19 20:00〜{'（あと' + str(rak) + '日）' if rak else '（今日から）'}")
    if yah >= 0:
        chips.append(f"Yahoo! 11/22〜{'（あと' + str(yah) + '日）' if yah else '（今日から）'}")
    chips.append("Amazon 日程発表待ち")
    sale = (f"<a class=hsale href='articles/black-friday-2026.html'><div style='font-size:40px'>🛍️</div><div><b>ブラックフライデー2026：3モールの日程と攻略、実質価格のおすすめ</b>"
            f"<div class=chips>{''.join(f'<span class=chip>{esc(c)}</span>' for c in chips)}</div></div></a>")
    return sale


TOP_CHIPS = ("<style>.chips2{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 10px}.chips2 a{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:99px;padding:5px 13px;font-weight:800;font-size:13px;text-decoration:none;color:var(--fg,#1c1917)}.chips2 a.rd{color:#e11d48;border-color:#e11d48}</style>"
             "<div class=chips2 id=topchips><a class=rd href='#daily'>🛒 人気商品</a><a href='compare/index.html'>📝 比較記事</a><a href='fashion/index.html'>👗 ファッション</a><a href='game/index.html'>🎮 ゲーム</a><a href='video/index.html'>🎬 動画</a><a href='manga/index.html'>📚 マンガ</a><a href='sale.html'>🗓 セール日程</a></div>")


def hub_block():
    return (f"<!--hub-->{CSS}{header()}"
            f"<p style='font-size:11px;color:var(--mut,#665d55);margin:2px 0 8px'>PR｜当サイトはアフィリエイト広告（楽天・Amazon・Yahoo!・A8.net・バリューコマース等）を利用しています。</p>"
            f"<div class=hhero><span class=hkick>毎日更新</span><h1>買い物・ファッション・ゲーム・マンガ・動画の人気と価格を比べる</h1>"
            f"<p>楽天・Yahoo!ショッピング・Amazonの価格−ポイント＝実質価格と、セール攻略・比較記事・無料で読めるマンガをまとめています。</p></div>"
            f"{TOP_CHIPS}"
            f"<h2 id=daily style='font-size:18px;margin:22px 0 6px;padding-left:10px;border-left:5px solid #bf0000'>🛒 人気商品（楽天・Yahoo!）</h2><!--/hub-->")


def hub_articles():
    """比較記事の段は、物販トップには出さない（2026-12-07 持ち主「比較記事はページを分けよう。動画・アニメみたいに物販から切り離し」）。入口は上のメニューの「📊 比較記事」と compare/。マーカーだけ残す。"""
    return "<!--hubart--><!--/hubart-->"


def hub_manga():
    """マンガの段は、物販トップには出さない（2026-11-23 持ち主「漫画サイトがあるから、物販から取り除いて」）。マーカーだけ残す（クラウドの更新が差し込み先を探すため）。"""
    return "<!--hubm--><!--/hubm-->"

def apply_index():
    p = SITE / "index.html"
    t = p.read_text(encoding="utf-8")
    t = re.sub(r"<!--hub-->.*?<!--/hub-->", "", t, flags=re.S)
    # 旧：タイトル見出しと、比較記事の箇条書きは、ハブに置き換える
    t = re.sub(r"<main>\s*<h1>.*?</h1>", "<main>", t, count=1, flags=re.S)
    t = re.sub(r"<section><h2>比較記事（[^<]*）</h2><ul>.*?</ul></section>", "", t, flags=re.S)
    t = re.sub(r"<p class=pr>🛒 <a href='sale.html'>.*?</p>", "", t, count=1, flags=re.S)
    t = t.replace("<main>", "<main>" + hub_block(), 1)
    t = re.sub(r"<!--hubm-->.*?<!--/hubm-->", "", t, flags=re.S)
    t = re.sub(r"<!--hubart-->.*?<!--/hubart-->", "", t, flags=re.S)
    i = t.find("<!--ftr-->")
    i = i if i >= 0 else t.rfind("</main>")
    # 並び：毎朝の最安 → 楽天ファッション → 比較記事 → 動画 → マンガ（2026-11-24 持ち主「比較記事を楽天ファッションの下、動画は比較記事の下」）
    t = t[:i] + hub_manga() + t[i:]
    _art = hub_articles()
    if "<!--/hubf-->" in t:
        t = t.replace("<!--/hubf-->", "<!--/hubf-->" + _art, 1)
    elif "<!--hubv-->" in t:
        t = t.replace("<!--hubv-->", _art + "<!--hubv-->", 1)
    else:
        t = t.replace("<!--hubm-->", _art + "<!--hubm-->", 1)
    # セール特集は一番上（2026-11-18 持ち主）。日程は site/bot/data/sale_event.json・出し入れは site/bot/hub.py の apply_sale
    import sys as _sys
    _sys.path.insert(0, str(SITE / "bot"))
    from hub import apply_sale
    t = apply_sale(t)
    p.write_text(t, encoding="utf-8")


def apply_pages():
    files = list((SITE / "articles").glob("*.html")) + [SITE / "sale.html", SITE / "recent.html", SITE / "booklive-free.html", SITE / "secondstreet.html", SITE / "about.html", SITE / "privacy.html", SITE / "compare-method.html", SITE / "instagram" / "index.html"]
    n = 0
    for f in files:
        if not f.exists():
            continue
        up = "../" if f.parent.name in ("articles", "instagram") else ""
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        if "<!--redirect-->" in t:
            continue
        t = re.sub(r"<!--hdr-->.*?<!--/hdr-->", "", t, flags=re.S)
        blk = f"<!--hdr-->{CSS}{header(up)}<!--/hdr-->"
        m = re.search(r"<main[^>]*>", t)
        if not m:
            continue
        t = t[:m.end()] + blk + t[m.end():]
        f.write_text(t, encoding="utf-8")
        n += 1
    return n




# ---------- 信頼の土台：運営者情報・ポリシー・フッター・構造化データ（2026-11-14 追加） ----------
BASE = "https://totalyamanote.jp/"
ORG = {"@type": "Organization", "name": "やまのて", "url": BASE, "logo": BASE + "img/brand/logo_400.png", "alternateName": ["totalyamanote", "やまのて 楽天", "やまのてマンガ"], "description": "やまのて（totalyamanote.jp）は、楽天・Yahoo!・Amazonの実質価格（価格−ポイント）の比較と、マンガの無料期限・新刊情報を載せる個人運営サイト。", "sameAs": ["https://x.com/totalyamanote", "https://www.threads.com/@totalyamanote", "https://www.instagram.com/totalyamanote/", "https://bsky.app/profile/totalyamanote.bsky.social"]}
AUTHOR = {"@type": "Person", "name": "やまのて管理人", "url": BASE + "about.html", "alternateName": ["totalyamanote", "やまのて 楽天", "やまのてマンガ"], "description": "やまのて（totalyamanote.jp）は、楽天・Yahoo!・Amazonの実質価格（価格−ポイント）の比較と、マンガの無料期限・新刊情報を載せる個人運営サイト。", "sameAs": ["https://x.com/totalyamanote", "https://www.threads.com/@totalyamanote", "https://www.instagram.com/totalyamanote/", "https://bsky.app/profile/totalyamanote.bsky.social"]}


def footer(up=""):
    return (f"<!--ftr--><footer style='margin:36px 0 10px;padding:16px 0;border-top:1px solid var(--line,#e7e5e4);font-size:12px;color:var(--mut,#665d55);text-align:center'>"
            f"<a href='{up}game/index.html'>ゲーム</a>　<a href='{up}fashion/index.html'>ファッション</a>　<a href='{up}about.html'>運営者情報</a>　<a href='{up}privacy.html'>プライバシーポリシー・免責事項</a>　<a href='https://docs.google.com/forms/d/e/1FAIpQLSeZSQMC1y2Dq1iJ3bxQ6UOsQnXbXWsm_j9PDCCto8rCpzjSrQ/viewform' rel=noopener target=_blank>お問い合わせ</a>"
            f"<br>© {datetime.date.today().year} やまのて　当サイトはアフィリエイト広告を利用しています。</footer><!--/ftr-->")


def jsonld(obj):
    return "<script type=application/ld+json>" + json.dumps(obj, ensure_ascii=False) + "</script>"


def hero_path(name):
    """代表画像の上書き（data/article_hero.json）。サイトのルートからのパス。なければ None。"""
    try:
        return json.loads((HERE / "data" / "article_hero.json").read_text(encoding="utf-8")).get(name)
    except Exception:
        return None


def article_ld(f, t):
    m = re.search(r"<title>(.*?)</title>", t)
    title = html.unescape(m.group(1)) if m else f.stem
    im = re.search(r"<img [^>]*?src=['\"]?(https?://[^'\" >]+)", t)
    _hp = hero_path(f.name)
    if _hp:
        im = re.search(r"(https://totalyamanote\.jp/" + re.escape(_hp) + ")", BASE + _hp)
    mod = datetime.date.fromtimestamp(f.stat().st_mtime).isoformat()
    reg = HERE / "data" / "articles_generated.json"
    pub = mod
    if reg.exists():
        r = json.loads(reg.read_text(encoding="utf-8")).get(f.stem)
        if r and r.get("date"):
            pub = r["date"]
    url = BASE + "articles/" + f.name
    art = {"@context": "https://schema.org", "@type": "Article", "headline": title[:110], "datePublished": pub, "dateModified": mod,
           "author": AUTHOR, "publisher": ORG, "mainEntityOfPage": url}
    if im:
        art["image"] = [im.group(1)]
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "やまのて", "item": BASE},
        {"@type": "ListItem", "position": 2, "name": "比較記事", "item": BASE + "compare/index.html"},
        {"@type": "ListItem", "position": 3, "name": title[:60], "item": url}]}
    og = (f"<meta property=og:type content=article><meta property=og:title content=\"{esc(title)}\"><meta property=og:url content='{url}'>"
          + (f"<meta property=og:image content='{esc(im.group(1))}'>" if im else "") + f"<link rel=canonical href='{url}'>")
    return og + jsonld(art) + jsonld(bc), mod


NOINDEX = {"sabon.html", "secondstreet.html", "recent.html", "booklive-free.html"}  # 薄い・重複ページは評価対象から外す（リンクはたどってもらう）

TYCSS = ("<style id=tycss>.tyq{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:14px;padding:12px 12px 10px;margin:6px 0 14px}.tyh{font-weight:900;font-size:17px;margin:0 0 8px}.tyh small{font-weight:700;font-size:12px;color:var(--mut,#665d55);margin-left:6px}"
         ".tygrid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.tygrid a{display:block;text-decoration:none;color:inherit;background:#faf7f2;border:1.5px solid #e2d6c6;border-radius:10px;padding:10px;font-size:14px;font-weight:800;line-height:1.35}.tygrid a.more{background:#fff;border-style:dashed;text-align:center;color:#665d55}"
         ".tyrow{display:flex;gap:10px;align-items:center;text-decoration:none;color:inherit;border:1.5px solid #e2d6c6;border-radius:10px;padding:8px;background:#faf7f2;margin:6px 0}.tyrow img{width:56px;height:56px;object-fit:contain;background:#fff;border-radius:8px;border:1px solid #e5e7eb;flex:none}.tyl{display:block;font-size:16px;font-weight:900;color:#bf0000;line-height:1.3}.tyn{display:block;font-size:13px;line-height:1.4;margin-top:2px;font-weight:600}"
         "h1{font-size:21px!important;line-height:1.35!important;margin:6px 0 4px!important}p.pr{font-size:12.5px!important;line-height:1.5!important;padding:8px 12px!important;margin:6px 0!important}</style>")


def apply_top_quick(folder=None):
    """記事の最初の画面に「自分に合うのはどれ？」の近道を入れる（2026-11-22 持ち主「最初の画面が勝負・他の記事も」）。
    商品の比較記事＝目的別のおすすめ（画像つき）から上位4つへのジャンプ／サービス比較＝目的別カードへのジャンプボタン。何度走らせても同じ結果（id=types があれば何もしない）。"""
    n = 0
    for f in sorted((Path(folder) if folder else SITE / "articles").glob("*.html")):
        t = f.read_text(encoding="utf-8")
        if "id=types" in t or "<!--redirect-->" in t:
            continue
        block = ""
        if "<div class=picks>" in t:
            parts = re.split(r"(?=<h2 id=item\d)", t)
            idx = {}
            for blk in parts[1:]:
                mi = re.match(r"<h2 id=(item\d+)", blk)
                mk = re.search(r"(?:item\.rakuten\.co\.jp|store\.shopping\.yahoo\.co\.jp)%2F([^%]+)%2F([^%']+?)(?:%2F|\.html)", blk)
                if mi and mk:
                    idx.setdefault((mk.group(1), mk.group(2)), mi.group(1))
            a = t.index("<div class=picks>")
            b = t.index("<h2", a)
            rows = ""
            for pk in re.findall(r"<div class=pick>.*?(?=<div class=pick>|$)", t[a:b], flags=re.S)[:4]:
                im = re.search(r"<img class=pki src='([^']+)'", pk)
                lab = re.search(r"<span>([^<]+)</span>", pk)
                nm = re.search(r"<b>([^<]+)</b>", pk)
                mk = re.search(r"(?:item\.rakuten\.co\.jp|store\.shopping\.yahoo\.co\.jp)%2F([^%]+)%2F([^%']+?)(?:%2F|\.html)", pk)
                tgt = idx.get((mk.group(1), mk.group(2))) if mk else None
                if not (lab and nm and tgt):
                    continue
                rows += (f"<a class=tyrow href='#{tgt}'>" + (f"<img src='{im.group(1)}' alt='{nm.group(1)}の画像'>" if im else "") + f"<span><span class=tyl>{lab.group(1)}</span><span class=tyn>{nm.group(1)}</span></span></a>")
            if rows:
                block = f"<div class=tyq id=types><p class=tyh>まず結論：目的別のおすすめ<small>タップで詳しい説明へ</small></p>{rows}</div>"
        elif "<div class=pk>" in t:
            a = t.index("<div class=pk>")
            b = t.index("<h2", a) if "<h2" in t[a:] else len(t)
            seg = t[a:b]
            k = [0]

            def idrep(m):
                k[0] += 1
                return f"<div id=pk{k[0]}"
            head, rest = seg[: len("<div class=pk>")], seg[len("<div class=pk>"):]
            rest = re.sub(r"<div(?=[ >])", idrep, rest)
            seg2 = head + rest
            btns = ""
            for i, card in enumerate(re.findall(r"<div id=pk\d+[^>]*>.*?</div>", seg2, flags=re.S)[:8], 1):
                sv = re.search(r"<em class=svc[^>]*>([^<]+)</em>", card)
                lab = re.search(r"<span>([^<]+)</span>", card)
                if not lab:
                    continue
                txt = (sv.group(1) + "｜" if sv else "") + lab.group(1)
                btns += f"<a href='#pk{i}'>{txt}</a>"
            if btns and k[0]:
                t = t[:a] + seg2 + t[b:]
                block = f"<div class=tyq id=types><p class=tyh>あなたの目的は？<small>タップで合うサービスへ</small></p><div class=tygrid>{btns}</div></div>"
        if not block:
            continue
        if "<!--/upd-->" in t:
            t = t.replace("<!--/upd-->", "<!--/upd-->" + block, 1)
        else:
            t = re.sub(r"(</h1>)", r"\1" + block, t, count=1)
        if "id=tycss" not in t:
            t = t.replace("</head>", TYCSS + "</head>", 1)
        f.write_text(t, encoding="utf-8")
        n += 1
    return n



def apply_trust():
    n = 0
    files = [SITE / "index.html"] + list((SITE / "articles").glob("*.html")) + [SITE / x for x in ("sale.html", "recent.html", "booklive-free.html", "secondstreet.html", "sabon.html", "about.html", "privacy.html")]
    for f in files:
        if not f.exists():
            continue
        up = "../" if f.parent.name == "articles" else ""
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        if "<!--redirect-->" in t:
            continue
        t = re.sub(r"<!--ftr-->.*?<!--/ftr-->", "", t, flags=re.S)
        t = re.sub(r"<!--ld-->.*?<!--/ld-->", "", t, flags=re.S)
        t = re.sub(r"<link rel=canonical[^>]*>", "", t)
        t = re.sub(r"<meta name=robots content=[^>]*>", "", t)
        if f.name in NOINDEX and f.parent == SITE:
            t = t.replace("</head>", "<meta name=robots content='noindex,follow'></head>", 1)
        t = t.replace("</main>", footer(up) + "</main>", 1)
        if f.parent.name == "articles":
            ld, mod = article_ld(f, t)
            t = t.replace("</head>", f"<!--ld-->{ld}<!--/ld--></head>", 1)
            # 見える「更新日」（無ければ見出しの下に入れる）
            t = re.sub(r"<!--upd-->.*?<!--/upd-->", "", t, flags=re.S)
            t = re.sub(r"(</h1>)", rf"\1<!--upd--><p class=note style='font-size:12px;color:#665d55'>更新日：{mod}　文：やまのて管理人（<a href='../about.html'>運営者情報</a>）</p><!--/upd-->", t, count=1)
        elif f.name == "index.html":
            ws = {"@context": "https://schema.org", "@type": "WebSite", "name": "やまのて", "alternateName": ["totalyamanote", "やまのて 楽天", "やまのてマンガ"], "inLanguage": "ja", "url": BASE, "publisher": ORG,
                  "description": "やまのて（totalyamanote.jp）は楽天・Yahoo!ショッピング・Amazonの実質価格（価格−ポイント）、セール攻略、比較記事、無料で読めるマンガ・電子書籍の情報。"}
            t = t.replace("</head>", f"<!--ld-->{jsonld(ws)}<link rel=canonical href='{BASE}'><!--/ld--></head>", 1)
        f.write_text(t, encoding="utf-8")
        n += 1
    return n


STATIC_CSS = """<style>:root{--bg:#fafaf9;--fg:#1c1917;--mut:#665d55;--line:#e7e5e4;--card:#fff}@media (prefers-color-scheme:dark){:root{--bg:#1c1917;--fg:#f5f5f4;--mut:#a8a29e;--line:#44403c;--card:#292524}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.9 Meiryo,"Hiragino Sans","Noto Sans JP",sans-serif}main{max-width:760px;margin:auto;padding:0 16px 30px}
h1{font-size:24px}h2{font-size:19px;margin-top:1.8em;padding-left:10px;border-left:5px solid #bf0000}.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 18px}a{color:inherit}</style>"""


STATIC_UPDATED = "2026-11-14"  # 運営者情報・プライバシー・比較のしかたは、中身を変えた日だけ書き換える（毎日変えると不自然）
SDESC = {"about.html": "やまのて（運営：やまのて管理人）の運営者情報。楽天・Yahoo!・Amazonの実質価格比較と、マンガの無料期限・新刊情報をどう調べて載せているか、広告の方針とお問い合わせ先。",
         "privacy.html": "やまのてのプライバシーポリシーと免責事項。アフィリエイト広告・アクセス解析（Googleアナリティクス）とCookieの扱い、掲載情報の時点、表紙画像の著作権についての方針。",
         "compare-method.html": "やまのての比較記事の作り方。2つ以上のストアで同じ商品（JAN一致）だけを選び、実質価格・レビュー・その商品だけの強み・毎朝記録した価格の動きで比べる方法を説明します。"}


def write_static():
    today = datetime.date.today().isoformat()
    about = f"""<h1>やまのて（totalyamanote）の運営者情報</h1><div class=box>
<p><b>サイト名：</b>やまのて（https://totalyamanote.jp/）</p><p><b>運営：</b>やまのて管理人（個人運営）</p>
<p><b>お問い合わせ：</b><a href='https://docs.google.com/forms/d/e/1FAIpQLSeZSQMC1y2Dq1iJ3bxQ6UOsQnXbXWsm_j9PDCCto8rCpzjSrQ/viewform' rel=noopener target=_blank>お問い合わせフォーム</a>、またはX（<a href='https://x.com/totalyamanote' rel=noopener target=_blank>@totalyamanote</a>）のDMで受け付けています。</p></div>
<h2>運営者のプロフィール</h2><div class=box><p><b>やまのて管理人</b>（X・Threads・<a href='https://www.instagram.com/totalyamanote/' rel=noopener target=_blank>Instagram</a>：<a href='https://x.com/totalyamanote' rel=noopener target=_blank>@totalyamanote</a>）</p><p>会社員をしながら、個人でこのサイトを運営しています。楽天市場・Yahoo!ショッピング・Amazonは、同じ商品でもポイントのつき方で実質価格が変わります。買う前にそれを比べられるサイトとして、物販の比較記事と、マンガの無料期限・新刊の情報をまとめています。</p><p>価格・ポイント・レビュー数などの数字は、プログラムで毎日自動で集めています。使っていない商品の体験談は書きません。自分で使った商品を紹介するときは、その旨を明記します。</p></div>
<h2>このサイトについて</h2><p>楽天市場・Yahoo!ショッピング・Amazonで買い物をする前に、「価格−ポイント＝実質いくらか」を確かめられるサイトです。セールの日程と攻略、日用品・家電などの比較記事、無料で読めるマンガ・電子書籍の情報をまとめています。</p>
<h2>情報の選び方・書き方の方針</h2><ul>
<li>価格・ポイント倍率・レビュー数は、各ショップの公開データ（楽天ウェブサービス等）から毎日取得し、取得した日時を記載しています。</li>
<li>商品は、レビュー数・評価・価格などの<b>数字の条件</b>で選んでいます（例：レビュー300件以上・評価4.3以上・9,800円以内）。</li>
<li>使っていない商品について、使ったような体験談は書きません。自分で使った商品の記事は、その旨を明記しています。</li>
<li>セールの日程は、公式発表・報道で確認できたものだけを載せ、未発表のものは「未発表」と書きます。</li>
<li>マンガのあらすじ・読者の声は、公式の紹介文や購入者レビューをもとに、当サイトで要約しています（引用・転載はしません）。</li>
<li>誤りに気づいた場合は、確認のうえ速やかに修正します。</li></ul>
<h2>広告について</h2><p>当サイトは、楽天アフィリエイト、Amazonアソシエイト、バリューコマース、A8.net、楽天リンクシェアなどのアフィリエイトプログラムに参加しています。リンク先で商品・サービスが購入・申し込みされると、当サイトに報酬が支払われることがあります。報酬の有無で、評価や順位を変えることはありません。</p>
<p>Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。</p><p style='font-size:12px;color:#665d55'>最終更新：{STATIC_UPDATED}</p>"""
    privacy = f"""<h1>プライバシーポリシー・免責事項</h1>
<h2>個人情報の取り扱い</h2><p>当サイトは、お問い合わせ（フォーム・XのDM）でいただいた情報を、返信のためだけに使い、法令にもとづく場合を除き、第三者に提供しません。</p>
<h2>Cookie（クッキー）について</h2><p>当サイトに掲載している広告（楽天アフィリエイト、Amazonアソシエイト、バリューコマース、A8.net、楽天リンクシェア等）では、成果の計測のためにCookieが使われることがあります。Cookieは、ブラウザの設定で無効にできます。</p>
<h2>アクセス解析ツールについて</h2><p>当サイト（マンガのページを含む）は、Googleによるアクセス解析ツール「Googleアナリティクス」を利用しています。Googleアナリティクスはデータの収集のためにCookieを使用します。このデータは匿名で収集されており、個人を特定するものではありません。この機能はCookieを無効にすることで収集を拒否できます。詳しくは<a href='https://marketingplatform.google.com/about/analytics/terms/jp/' rel=noopener target=_blank>Googleアナリティクス利用規約</a>・<a href='https://policies.google.com/technologies/partner-sites?hl=ja' rel=noopener target=_blank>Googleのポリシーと規約</a>をご覧ください。オプトアウトは<a href='https://tools.google.com/dlpage/gaoptout?hl=ja' rel=noopener target=_blank>Googleアナリティクス オプトアウト アドオン</a>でも行えます。</p>
<h2>外部サービスの埋め込みについて</h2><p>一部のページ（ゲームの作品ページなど）では、YouTubeの公式の映像を埋め込んで表示しています。表示するときに、閲覧の情報（IPアドレスやブラウザの情報など）がGoogle社に送られ、同社の方針にしたがって扱われます。詳しくは<a href='https://policies.google.com/privacy?hl=ja' rel='nofollow noopener' target=_blank>Googleのプライバシーポリシー</a>をご覧ください。</p>
<h2>免責事項</h2><ul><li>価格・ポイント・在庫・セールの条件は、掲載した時点の情報です。変わることがあるので、購入前に各ショップのページで確認してください。</li>
<li>当サイトの情報で生じた損害について、責任を負いかねます。</li><li>リンク先のサイトの内容・サービスについては、各運営者にお問い合わせください。</li></ul>
<h2>著作権について</h2><p>マンガの表紙画像は、各配信ストアの公式画像を、作品ページへのリンクとして表示しています。権利者からの申し出があれば、速やかに対応します。</p>
<p style='font-size:12px;color:#665d55'>制定：2026-11-14　最終更新：2026-12-01</p>"""
    method = f"""<h1>比較のしかた（商品の選び方・比べ方）</h1>
<p>やまのての比較記事が、どうやって商品を選び、何で比べているかをまとめます。すべての比較記事は、この方法で作っています。</p>
<h2>1. 候補の集め方</h2><ul>
<li>楽天市場・Yahoo!ショッピング・Amazonのうち、<b>2つ以上のストアで同じ商品（JANコードが一致）を売っているもの</b>から選びます。どのボタンを押しても、記事で紹介した商品そのものが表示されるようにするためです。</li>
<li>同じ商品かどうかは、Yahoo!ショッピングの商品のJANコードで楽天市場を検索し、同じ商品が出てくるかで確かめます。Amazonは商品ページでJANコードが一致するものだけを載せます。</li>
<li>価格は9,800円以内、レビュー50件以上・評価4.0以上を目安にしています。</li></ul>
<h2>2. 比べる項目</h2><ul>
<li><b>実質価格</b>：価格からもらえるポイントを引いた金額です（ポイントは条件で変わります）。</li>
<li><b>レビュー数・評価</b>：多くの人が選んでいるか、満足度が高いかの目安です。★ごとの件数（分布）も載せます。</li>
<li><b>その商品にしかない強み</b>：商品ページの仕様（サイズ・重さ・素材・機能・保証など）を読み比べ、ほかの候補にない点を書きます。</li>
<li><b>価格の動き</b>：当サイトでは比較記事の商品価格を毎朝記録しています。記録がたまった商品は、この30日の実質価格の幅と、いまが安いほうかどうかを載せます。</li></ul>
<h2>3. 読者の声のまとめ方</h2><ul>
<li>購入者のレビューを読み、よく書かれている点を当サイトの言葉で短く要約します（そのまま転載はしません）。確認した日付を記載します。</li>
<li>使っていない商品について、使ったような体験談は書きません。</li></ul>
<h2>4. 更新</h2><ul>
<li>価格・ポイント・レビュー数は定期的に更新します。商品の入れ替えは週1回見直します。</li>
<li>誤りに気づいた場合は、確認のうえ速やかに修正します。ご指摘は<a href='https://docs.google.com/forms/d/e/1FAIpQLSeZSQMC1y2Dq1iJ3bxQ6UOsQnXbXWsm_j9PDCCto8rCpzjSrQ/viewform' rel=noopener target=_blank>お問い合わせフォーム</a>かX（<a href='https://x.com/totalyamanote' rel=noopener target=_blank>@totalyamanote</a>）のDMへ。</li></ul>
<p>広告について：比較記事のボタンはアフィリエイトリンクです。報酬の有無や額で順位や評価を変えることはありません（<a href='about.html'>運営者情報</a>）。</p>
<p style='font-size:12px;color:#665d55'>最終更新：{STATIC_UPDATED}</p>"""
    for name, title, body in (("about.html", "運営者情報｜やまのて", about), ("privacy.html", "プライバシーポリシー・免責事項｜やまのて", privacy), ("compare-method.html", "比較のしかた（商品の選び方・比べ方）｜やまのて", method)):
        page = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{title}</title>"
                f"<meta name=description content='{SDESC.get(name, title)}'>{STATIC_CSS}</head><body><main>{body}</main></body></html>")
        (SITE / name).write_text(page, encoding="utf-8")
    instagram_page()


def instagram_page():
    """Instagramのプロフィールのリンク先。投稿で紹介した商品を画像つきで並べ、その場に購入ボタン（アフィリエイトリンク）を置く。
    （2026-11-25 持ち主：画像から商品へ／「怪しいサイト感」を無くす → サイトのヘッダー・フッター・運営者情報・広告表示をきちんと出し、落ち着いた配色にした）"""
    import json as _j
    u = "utm_source=instagram&utm_medium=social&utm_campaign=bio"
    def tag(h):
        return h + (("&" if "?" in h else "?") + u if h.startswith("https://totalyamanote.jp") or h.startswith("../") else "")
    STORE = {"ZOZOTOWNで見る": "ZOZOTOWN", "楽天市場で見る": "楽天市場", "Yahoo!ショッピングで見る": "Yahoo!ショッピング", "楽天ブックスで見る": "楽天ブックス", "無料で読む": "無料で読む", "くわしく見る": "くわしく見る"}
    LABEL = {"ZOZOで見る": "ZOZOTOWNで見る", "楽天で見る": "楽天市場で見る", "Yahoo!で見る": "Yahoo!ショッピングで見る"}
    lp = HERE / "data" / "ig_landing.json"
    land = _j.loads(lp.read_text(encoding="utf-8")) if lp.exists() else {}
    secs = ""
    ACC = {"muffler": ("#be185d", "#fdf2f8", "🧣"), "gloves": ("#be185d", "#fdf2f8", "🧤"), "loafer": ("#be185d", "#fdf2f8", "👞"), "pumps": ("#be185d", "#fdf2f8", "👠"), "wallet": ("#be185d", "#fdf2f8", "👛"), "boots": ("#be185d", "#fdf2f8", "👢"), "sneaker": ("#be185d", "#fdf2f8", "👟"), "bag": ("#be185d", "#fdf2f8", "👜"), "fashion": ("#be185d", "#fdf2f8", "👗"), "food": ("#c2410c", "#fff7ed", "🍱"), "game": ("#0f766e", "#f0fdfa", "🎮"), "manga": ("#be123c", "#fff1f2", "📚"), "video": ("#6d28d9", "#f5f3ff", "🎬"), "outer": ("#be185d", "#fdf2f8", "🧥"), "knit": ("#be185d", "#fdf2f8", "🧶"), "onepiece": ("#be185d", "#fdf2f8", "👗"), "skirt": ("#be185d", "#fdf2f8", "👗"), "pants": ("#be185d", "#fdf2f8", "👖"), "cardigan": ("#be185d", "#fdf2f8", "🧶")}
    BTN = {"ZOZOTOWNで見る": "#111111", "楽天市場で見る": "#bf0000", "Yahoo!ショッピングで見る": "#e60033", "楽天ブックスで見る": "#bf0000"}
    KINDS = [("fashion", "ファッション"), ("outer", "ファッション：コート"), ("knit", "ファッション：ニット"), ("onepiece", "ファッション：ワンピース"), ("skirt", "ファッション：スカート"), ("pants", "ファッション：パンツ"), ("cardigan", "ファッション：カーディガン"), ("boots", "ファッション：ブーツ"), ("sneaker", "ファッション：スニーカー"), ("bag", "ファッション：バッグ"), ("muffler", "ファッション：マフラー・ストール"), ("gloves", "ファッション：手袋"), ("loafer", "ファッション：ローファー"), ("pumps", "ファッション：パンプス"), ("wallet", "ファッション：財布"), ("food", "年末の食品"), ("game", "ゲーム"), ("manga", "マンガ（いま無料）"), ("video", "動画")]
    KINDS.sort(key=lambda k: (land.get(k[0]) or {}).get("ts", ""), reverse=True)   # 新しく投稿した欄を上に（2026-11-30 持ち主「2つ投稿するために 紹介サイトも更新して」）
    KINDS = [k for k in KINDS if land.get(k[0])]
    MENU = ("fashion", "food", "game", "manga", "video")   # メニューのボタンが指す欄。古くなっても外さない（2026-12-08「年末の食品」が飛ばなかった）
    KINDS = [k for i, k in enumerate(KINDS) if i < 10 or k[0] in MENU]   # ほかは新しい10欄まで（長くなりすぎない）
    for kind, lab in KINDS:
        e = land.get(kind)
        if not e:
            continue
        ac, bgc, emo = ACC[kind]
        cards = ""
        for it in e["items"]:
            off = f"<i class=igo>{esc(it['off'])}</i>" if it.get("off") else ""
            off += f"<i class=igt>{esc(it['tag'])}</i>" if it.get("tag") else ""
            if kind == "video":
                off += f"<i class=igk>{len(cards.split('<a class=igc')) }</i>"
            lines = "".join(f"<span class='igl{' igr' if x.startswith(chr(9733)) else ''}'>{esc(x)}</span>" for x in (it.get("lines") or []))
            main, sub = it["price"], it.get("sub") or None
            if kind == "manga":
                mm = re.match(r"^(.*?)(?:（(.+?)）)?\s*(\d+/\d+まで)$", it["price"])
                if mm:
                    main = mm.group(1).strip(); sub = (mm.group(2) + "｜" if mm.group(2) else "") + mm.group(3)
                    off = "<i class=igo>期間限定</i>"
            ext = it["href"].startswith("http") and "totalyamanote.jp" not in it["href"]
            sp = " rel='sponsored nofollow noopener' target=_blank" if ext else ""
            btn = LABEL.get(it["btn"], it["btn"])
            bc = BTN.get(btn, ac)
            pst = " style='color:#e60012'" if (it.get("off") and kind in ('fashion','boots','sneaker','bag','muffler','gloves','loafer','pumps','wallet','food','game')) else ""
            cards += (f"<a class=igc href='{esc(tag(html.unescape(it['href'])))}'{sp}><span class=igi><img src='{esc(html.unescape(it['img']))}' alt='{esc(it['name'][:40])}' loading=lazy>{off}</span>"
                      f"<span class=ign>{esc(it['name'][:50])}</span><span class=igp{pst}>{esc(main)}{('<s class=igs0>' + esc(it['orig']) + '</s>') if it.get('orig') else ''}</span>"
                      + (lines if lines else f"<span class=igst>{esc(sub + ' ›') if sub else esc(STORE.get(btn, btn)) + ' ›'}</span>") + "</a>")
        secs += (f"<div class='igsec k-{kind}' style='background:{bgc}'><h2 id={kind} class=igh style='border-bottom:0;color:{ac}'><span class=ige>{emo}</span>{lab}</h2><p class=igs>{esc(e['title'])}｜{esc(e['date'])}時点｜{'★は楽天・Yahoo!の合計｜' if kind == 'game' else ''}{'作品をタップすると作品ページが開きます' if kind == 'video' else '作品をタップすると読むページが開きます' if kind == 'manga' else '商品をタップすると各ストアの販売ページが開きます'}</p><div class=igg>{cards}</div>"
                 f"<a class=igmore style='border-color:{ac};color:{ac}!important' href='{esc(tag(e['more']))}'>{lab}をもっと見る（やまのて内のページ） ›</a></div>")
    chips = ("<div class=igchips><b>見た動画の商品を選ぶ</b>" + "".join(f"<a href='#{k}'>{ACC[k][2]} {lab.replace('ファッション：', '')}</a>" for k, lab in KINDS) + "</div>")   # 見た動画と違う商品が最初に出て押されなかった（2026-12-16）→ 種類で飛べるボタンを一番上に
    nav = ("<div class=ign2><b>カテゴリから探す</b>"
           f"<a href='../fashion/index.html?{u}'>ファッション</a><a href='../game/index.html?{u}'>ゲーム</a><a href='../manga/index.html?{u}'>マンガ</a><a href='../video/index.html?{u}'>動画</a>"
           f"<a href='../index.html?noig=1&{u}'>物販・価格比較</a>"
           + "".join(f"<a href='../articles/{a}.html?{u}'>{t}</a>" for a, t in (("osechi", "おせち比較"), ("kani", "ズワイガニ比較"), ("shinmai", "新米比較")))
           + "</div>")
    intro = ("<div class=igi0 style='font-size:13px;line-height:1.7'>Instagram（@totalyamanote）の投稿で紹介した商品と作品です。タップすると、それぞれの販売ページや作品ページが開きます。"
             "<br><span style='color:var(--mut)'>やまのて＝楽天・Yahoo!の価格とポイントを比べる個人運営サイト（<a href='../about.html'>運営者情報</a>）／<b>PR</b>：アフィリエイト広告を含みます</span></div>")
    about = ("<h2 class=igh>このページについて</h2><div class=igi0><ul style='margin:0;padding-left:1.2em'>"
             "<li>「やまのて」は、楽天・Yahoo!ショッピングなどの価格とポイントを比べて、買い物の判断材料を並べている個人運営のサイトです（運営：やまのて管理人・<a href='../about.html'>運営者情報</a>）。</li>"
             "<li>商品をタップすると、各ストア（楽天市場・Yahoo!ショッピング・ZOZOTOWN など）の販売ページが開きます。</li>"
             "<li>価格・割引率・期限は、各投稿の時点のものです。購入の前に、販売ページで最新の内容をご確認ください。</li>"
             "<li><b>広告表示（PR）</b>：当サイトはアフィリエイト広告を利用しています。商品から購入されると、サイトに報酬が入ることがあります（価格は変わりません）。</li></ul></div>")
    hero = ("<div class=igh0><h1 class=igh1>Instagramからお越しの方へ</h1><div class=igh2>投稿で紹介した商品や作品のページへ、ここからご案内します</div></div>")
    body = ("<p style='margin:4px 0 8px;font-size:12px;color:var(--mut,#665d55)'>PR｜このページの商品リンクはアフィリエイト広告です</p>"   # 広告の表示は商品より上に（2026-11-27 点検で追加）
            "<h1 style='position:absolute;left:-9999px;top:auto;width:1px;height:1px;overflow:hidden'>Instagramの投稿で紹介した商品</h1>" + chips + secs + nav + about
            + f"<p class=igs style='margin-top:22px'>最終更新：{datetime.date.today().strftime('%Y年%m月%d日')}</p>")
    css = ("<style>.igchips{display:flex;gap:8px;overflow-x:auto;white-space:nowrap;position:sticky;top:0;z-index:6;background:#fff;padding:8px 0;margin:0 0 6px;border-bottom:1px solid var(--line);align-items:center;-webkit-overflow-scrolling:touch}.igchips b{font-size:12px;color:var(--mut);flex:0 0 auto}.igchips a{flex:0 0 auto;border:1px solid var(--line);border-radius:999px;padding:7px 12px;font-size:14px;font-weight:700;color:var(--fg)!important;text-decoration:none;background:#fff}.igsec{scroll-margin-top:56px}.igh{scroll-margin-top:56px}"
           ".igh0{background:linear-gradient(120deg,#fff1f2,#fff7ed 55%,#fefce8);border:1px solid #fed7aa;border-radius:14px;padding:16px 16px 14px;margin:2px 0 10px}"
           ".igh0 .igh1{font-size:21px!important;font-weight:900;color:#9a1c1c;margin:0!important}.igh2{font-size:13px;color:#665d55;margin-top:4px}"
           ".igsec{border-radius:16px;padding:6px 12px 12px;margin:18px 0}.ige{margin-right:6px}.igsec .igh{margin-top:14px}.igsec{background:#fff!important}"
           "h1{font-size:22px!important;margin:6px 0 12px!important}.igi0{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:0 0 6px;font-size:14px;line-height:1.75}"
           ".igi0 p{margin:6px 0}.igi0 ul{margin:6px 0 0;padding-left:1.2em}.igi0 li{margin:3px 0}"
           ".igh{font-size:19px;font-weight:900;margin:30px 0 2px;padding:0 0 6px;border-bottom:2px solid var(--fg)}.igs{font-size:12px;color:var(--mut);margin:6px 0 8px}"
           ".igg{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 10px}@media (max-width:700px){.igsec{padding:6px 0 12px}.igg{margin:0 -16px;gap:14px 2px}.igc>.ign,.igc>.igp,.igc>.igst,.igc>.igl{padding:0 8px}}"
           ".igc{display:flex;flex-direction:column;gap:3px;text-decoration:none;color:var(--fg)!important;min-width:0}"
           ".igi{position:relative;display:block;aspect-ratio:3/4;background:#f3f3f3;overflow:hidden}.igi img{width:100%;height:100%;object-fit:cover;display:block}"
           ".igo{position:absolute;left:0;bottom:0;background:#e60012;color:#fff;font-style:normal;font-size:11px;font-weight:700;padding:3px 8px}"
           ".ign{font-size:14px;line-height:1.45;min-height:2.9em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:4px}"
           ".igp{font-size:16px;font-weight:700;line-height:1.35}.igst{font-size:12px;color:var(--mut)}"
           ".igs0{font-size:12px;font-weight:400;color:#999;margin-left:6px}.igt{position:absolute;left:0;top:0;background:#222;color:#fff;font-style:normal;font-size:12px;font-weight:700;padding:3px 8px}.igl{font-size:13px;line-height:1.4;color:var(--fg)}.igl.igr{color:#d97706;font-weight:700}.k-game .igi img{object-fit:contain}.k-manga .igp{color:#e60012}.k-video .igo{background:#16a34a;border-radius:99px;left:8px;bottom:8px;padding:3px 11px;font-size:12px}.igk{position:absolute;left:8px;top:8px;width:30px;height:30px;border-radius:50%;background:#f59e0b;color:#fff;font-style:normal;font-weight:900;font-size:16px;display:flex;align-items:center;justify-content:center}.k-video .ign{font-weight:900}.k-video .igp{color:#d97706}.k-video .igst{line-height:1.45}.igmore{display:block;text-align:center;border:1px solid var(--line);color:var(--fg)!important;text-decoration:none;font-weight:700;font-size:14px;border-radius:8px;padding:11px;margin:12px 0 4px}"
           ".ign2{display:flex;flex-wrap:wrap;gap:6px 16px;margin:22px 0 10px;padding-top:14px;border-top:1px solid var(--line);font-size:14px;align-items:center}.ign2 b{flex-basis:100%;font-size:15px;color:var(--fg);letter-spacing:.04em}.ign2 a{color:var(--fg)!important;text-decoration:underline;text-underline-offset:3px;font-weight:400}</style>")
    d = "Instagramの投稿で紹介した、ファッション・年末の食品・ゲーム・マンガ・動画の商品を、画像つきで並べた案内ページです。商品をタップすると各ストアの販売ページが開きます。リンクはアフィリエイト広告です（運営：やまのて管理人）。"
    page = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Instagramの投稿で紹介した商品｜やまのて</title>"
            f"<meta name=description content='{d}'><meta name=robots content='index,follow,max-image-preview:large'>{STATIC_CSS}{css}</head><body><main><!--hdr-->{CSS}{header('../')}<!--/hdr-->{body}{footer('../')}</main></body></html>")
    page = re.sub(r"(<img src='[^']*img/brand/logo_v\d+\.png'[^>]*?)alt=''", r"\1alt='やまのて'", page)
    _tt = "Instagramで紹介した商品｜ファッション・年末の食品・ゲーム・マンガ・動画｜やまのて"
    _ur = BASE + "instagram/index.html"
    _items = [it for k, _ in KINDS for it in (land.get(k) or {}).get("items", [])]
    _ld = [jsonld({"@context": "https://schema.org", "@type": "CollectionPage", "name": _tt, "url": _ur, "description": d, "inLanguage": "ja", "publisher": ORG, "isPartOf": {"@type": "WebSite", "name": "やまのて", "url": BASE},
                   "mainEntity": {"@type": "ItemList", "numberOfItems": len(_items), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": it["name"][:80], "image": it["img"]} for i, it in enumerate(_items)]}}),
           jsonld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "トップ", "item": BASE}, {"@type": "ListItem", "position": 2, "name": "Instagramで紹介した商品", "item": _ur}]})]
    _og = (f"<meta property=og:type content=website><meta property=og:title content=\"{esc(_tt)}\"><meta property=og:description content=\"{esc(d)}\"><meta property=og:url content='{_ur}'>"
           f"<meta property=og:image content='{BASE}img/brand/x_header.png'><meta name=twitter:card content=summary_large_image>")
    page = page.replace("<meta name=robots content='index,follow,max-image-preview:large'>", "<meta name=robots content='index,follow,max-image-preview:large'><link rel=canonical href='" + _ur + "'>" + _og + "".join(_ld), 1)
    page = page.replace("<title>Instagramの投稿で紹介した商品｜やまのて</title>", f"<title>{_tt}</title>", 1)
    (SITE / "instagram").mkdir(exist_ok=True)
    (SITE / "instagram" / "index.html").write_text(page, encoding="utf-8")
    # このページだけ作り直しても計測タグが消えないように、ここで入れる（2026-11-29。投稿の手順はこの関数だけを呼ぶ）
    import importlib.util
    _sp = importlib.util.spec_from_file_location("ga", SITE / "bot" / "ga.py")
    _ga = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_ga); _ga.apply(str(SITE), only=[str(SITE / "instagram" / "index.html")])


# ---------- Google向けの基本情報（全ページ共通・2026-11-14） ----------
def apply_basics():
    """全ページに：favicon／共有画像（OGP・Xカード）／正規URL／画像のalt／構造化データ（無いページだけ）"""
    n = 0
    for f in sorted(SITE.rglob("*.html")):
        rel = f.relative_to(SITE).as_posix()
        if rel.startswith(("bot/", "google")):
            continue
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        if "<!--redirect-->" in t:
            continue
        o = t
        t = re.sub(r"<!--basic-->.*?<!--/basic-->", "", t, flags=re.S)
        url = BASE + ("" if rel == "index.html" else rel)
        m = re.search(r"<title>(.*?)</title>", t, flags=re.S)
        title = html.unescape(m.group(1)).strip() if m else "やまのて"
        d = re.search(r'<meta name=description content=["\']([^"\']*)', t)
        desc = html.unescape(d.group(1)) if d else ""
        b = ["<link rel=icon type=image/png href='/favicon.png'><link rel=apple-touch-icon href='/apple-touch-icon.png'>",
             "<meta name=twitter:card content=summary_large_image><meta name=twitter:site content='@totalyamanote'>"]
        if rel == "index.html":   # Instagramのアプリ内ブラウザで開いたときだけ、案内ページ（投稿の商品の一覧）へ（2026-11-25 持ち主「プロフィールのリンクから商品へ」）
            b.append("<script>try{if(/Instagram/i.test(navigator.userAgent)&&!/[?&]noig=1/.test(location.search))location.replace('/instagram/'+location.search)}catch(e){}</script>")
        if "og:title" not in t:
            b.append(f"<meta property=og:title content=\"{esc(title)}\"><meta property=og:type content=website>")
        if "og:site_name" not in t:
            b.append(f"<meta property=og:site_name content='{'やまのてマンガ' if rel.startswith('manga/') else 'やまのて'}'>")
        if "og:description" not in t and desc:
            b.append(f"<meta property=og:description content=\"{esc(desc)}\">")
        if "og:image" not in t:
            b.append(f"<meta property=og:image content='{BASE}img/brand/x_header.png'>")
        if "og:url" not in t:
            b.append(f"<meta property=og:url content='{url}'>")
        if "rel=canonical" not in t and "noindex" not in t[:6000]:
            b.append(f"<link rel=canonical href='{url}'>")
        if "ld+json" not in t and "noindex" not in t[:6000]:
            typ = "CollectionPage" if rel.startswith("manga/") and "/w/" not in rel else "WebPage"
            b.append(jsonld({"@context": "https://schema.org", "@type": typ, "name": title, "url": url, "description": desc, "publisher": ORG, "inLanguage": "ja"}))
        t = t.replace("</head>", "<!--basic-->" + "".join(b) + "<!--/basic--></head>", 1)
        # 画像のalt：カード内は商品名・記事名、ヘッダーのロゴは「やまのて」
        t = re.sub(r"(<img src='[^']*img/brand/logo_v\d+\.png'[^>]*?)alt=''", r"\1alt='やまのて'", t)
        t = re.sub(r"(<a class=['\"]?card[^>]*>(?:(?!</a>).)*?<img [^>]*?)alt=''((?:(?!</a>).)*?<span class=nm>)([^<]*)", lambda m: m.group(1) + "alt='" + m.group(3).replace("'", "") + "'" + m.group(2) + m.group(3), t, flags=re.S)
        t = re.sub(r"(<a class=ha [^>]*>(?:(?!</a>).)*?<img src='[^']*' )alt=''((?:(?!</a>).)*?<b>)([^<]*)", lambda m: m.group(1) + "alt='" + m.group(3).replace("'", "") + "'" + m.group(2) + m.group(3), t, flags=re.S)
        t = re.sub(r"(<a class=item [^>]*>(?:(?!</a>).)*?<img src='[^']*' )alt=''((?:(?!</a>).)*?<b>)([^<]*)", lambda m: m.group(1) + "alt='" + m.group(3).replace("'", "") + "'" + m.group(2) + m.group(3), t, flags=re.S)
        # 残りの alt='' は、直前の見出し（h2/h3/b）またはページ名で埋める
        if True:
            out, last = [], 0
            for mm in re.finditer(r"<img ([^>]*?)alt=''", t):
                before = t[:mm.start()]
                hs = re.findall(r"<(?:h2|h3)[^>]*>(.*?)</(?:h2|h3)>", before[-3000:], flags=re.S)
                bs = re.findall(r"<b>『?([^<]{2,40})", t[mm.end():mm.end() + 600])
                label = re.sub(r"<[^>]+>", "", (bs[0] if bs else (hs[-1] if hs else title))).strip().replace("'", "")[:60] or title
                out.append(t[last:mm.start()] + f"<img {mm.group(1)}alt='{label}'")
                last = mm.end()
            out.append(t[last:])
            t = "".join(out)
        if t != o:
            f.write_text(t, encoding="utf-8")
            n += 1
    return n


def write_404():
    body = f"""<div style='text-align:center;padding:40px 0'><img src='/img/brand/logo_400.png' width=140 height=140 alt='やまのて'><h1>ページが見つかりませんでした</h1>
<p>移動または削除された可能性があります。下のリンクからお探しください。</p>
<p><a href='/'>トップ（実質最安・セール・比較記事）</a>　<a href='/manga/'>やまのてマンガ</a>　<a href='/articles/black-friday-2026.html'>ブラックフライデー</a></p></div>"""
    (SITE / "404.html").write_text(f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>ページが見つかりません｜やまのて</title><meta name=description content='お探しのページは見つかりませんでした。トップ・電子書籍・セール情報からお探しください。'><meta name=robots content='noindex'>{STATIC_CSS}</head><body><main>{body}</main></body></html>", encoding="utf-8")


ART_CSS = ("<style id=artcss>.bc{font-size:12px;color:var(--mut,#665d55);margin:6px 0 4px}.bc a{color:inherit}"
           ".toc{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:10px 16px;margin:12px 0;font-size:14px}"
           ".toc b{display:block;margin-bottom:4px}.toc ol{margin:0;padding-left:1.4em}.toc a{text-decoration:none}"
           ".author{display:flex;gap:12px;align-items:center;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:12px 16px;margin:24px 0 8px;font-size:13px}"
           ".author img{border-radius:50%}.author b{font-size:14px}</style>")


REL_CSS = ("<style id=relcss>.relsec{margin:28px 0 8px}.relg{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px;margin:10px 0 14px}"
           ".relg a{display:flex;flex-direction:column;text-decoration:none;color:inherit;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:14px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.06);transition:transform .15s}"
           ".relg a:hover{transform:translateY(-2px)}.relg img{width:100%;height:120px;object-fit:cover;background:#fff;display:block}"
           ".relg b{padding:8px 12px 12px;font-size:13px;line-height:1.45}.relg .tag{margin:8px 12px 0;align-self:flex-start;font-size:11px;font-weight:800;color:#bf0000;border:1px solid #bf0000;border-radius:99px;padding:0 8px}"
           ".relall{font-size:14px;margin:6px 0 10px;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:8px 14px}.relall summary{cursor:pointer;font-weight:800}.relall ul{margin:8px 0 2px;padding-left:1.2em;line-height:1.8}.relsec .note{font-size:13px}a.ctx{font-weight:700;text-decoration:underline;text-underline-offset:3px}"
           "@media (max-width:480px){.relg{grid-template-columns:1fr 1fr}.relg img{height:96px}}</style>")
_SKIP_TAGS = ("a", "h1", "h2", "h3", "script", "style", "template", "title", "button", "summary", "table", "select", "label", "b", "strong")


def _rel_info(art_dir, rel):
    """関連カード用：リンク先のタイトル・最初の画像（記事から見た相対パス）・種類。"""
    f = (art_dir / rel).resolve()
    t = f.read_text(encoding="utf-8") if f.exists() else ""
    m = re.search(r"<title>(.*?)</title>", t, flags=re.S)
    title = html.unescape(m.group(1)).split("｜やまのて")[0].strip() if m else f.stem
    title = _SHORT.get(f.stem) or title if "articles" in str(f) else title   # カードは短い名前（2026-11-25・11-29）
    im = next((x.group(1) for x in re.finditer(r"<img [^>]*?src=['\"]?([^'\" >]+)", t) if "img/brand" not in x.group(1)), "")
    _hp = hero_path(f.name)
    if _hp:
        im = os.path.relpath((SITE / _hp).resolve(), art_dir)
    elif im and not im.startswith("http"):  # リンク先のページから見た相対パス → 記事から見た相対パス
        im = os.path.relpath((f.parent / im).resolve(), art_dir)
    tag = "マンガ" if "manga/" in rel else ("家電" if f.stem.startswith("electric") else ("まとめ" if f.stem == "point-up" else ("セール" if "black-friday" in f.stem else "比較")))
    return title, im, tag, f.exists()


def _wrap_first(t, phrase, href):
    """本文（ヘッダー・関連枠・フッターを除く）で、リンク・見出し・表・スクリプトの外にある最初の phrase をリンクにする。"""
    start = t.find("<!--/hdr-->")
    start = start if start > 0 else t.find("<main>")
    end = min([i for i in (t.find("<!--related-->"), t.find("<!--ftr-->")) if i > 0] or [len(t)])
    body = t[start:end]
    body_wo_rel = re.sub(r"<!--man-->.*?<!--/man-->", "", body, flags=re.S)
    if re.search(r"href=['\"]?" + re.escape(href) + r"['\" >]", body_wo_rel):
        return t, False
    depth = {k: 0 for k in _SKIP_TAGS}
    man = False
    pos = 0
    for mm in re.finditer(r"<!--.*?-->|<[^>]+>|[^<]+", body, flags=re.S):
        tok = mm.group(0)
        if tok.startswith("<!--"):
            if tok == "<!--man-->": man = True
            elif tok == "<!--/man-->": man = False
            continue
        if tok.startswith("<"):
            tm = re.match(r"</?\s*([a-zA-Z0-9]+)", tok)
            if tm and tm.group(1).lower() in depth and not tok.endswith("/>"):
                depth[tm.group(1).lower()] += -1 if tok.startswith("</") else 1
                depth[tm.group(1).lower()] = max(0, depth[tm.group(1).lower()])
            continue
        if man or any(depth.values()):
            continue
        i = tok.find(phrase)
        if i >= 0:
            a = start + mm.start() + i
            link = f"<a class=ctx href='{href}'>{phrase}</a>"
            return t[:a] + link + t[a + len(phrase):], True
    return t, False


def apply_related():
    """記事どうしの内部リンク（data/related.json）：本文の文脈リンク＋最後の「関連する記事」カード＋ほかの比較記事の一覧。"""
    pf = HERE / "data" / "related.json"
    if not pf.exists():
        return 0
    rel = json.loads(pf.read_text(encoding="utf-8"))
    art_dir = SITE / "articles"
    arts = sorted(f for f in art_dir.glob("*.html") if "<!--redirect-->" not in f.read_text(encoding="utf-8"))
    titles = {f.name: _rel_info(art_dir, f.name)[0] for f in arts}
    n = 0
    for f in arts:
        t = f.read_text(encoding="utf-8")
        o = t
        conf = rel.get(f.name, {})
        cards = [c for c in conf.get("cards", []) if c != f.name]
        for phrase, href in conf.get("inline", []):
            if href.split("#")[0] == f.name:
                continue
            t, _ = _wrap_first(t, phrase, href)
        cs = ""
        for c in cards[:5]:
            title, im, tag, ok = _rel_info(art_dir, c)
            if not ok:
                continue
            cs += (f"<a href='{c}'><span class=tag>{tag}</span>" + (f"<img src='{esc(im)}' alt='{esc(title)}' loading=lazy>" if im else "")
                   + f"<b>{esc(title)}</b></a>")
        others = [a.name for a in arts if a.name != f.name and a.name not in cards and a.name not in conf.get("exclude", [])]
        short = lambda x: re.split(r"【|｜", titles[x])[0].strip() or titles[x]
        blk = ("<!--related--><section class=relsec>"
               + (f"<h2>関連する記事</h2><div class=relg>{cs}</div>" if cs else "")
               + f"<details class=relall><summary>ほかの比較記事（{len(others)}本）</summary><ul>" + "".join(f"<li><a href='{x}'>{esc(short(x))}</a></li>" for x in others) + "</ul></details>"
               + "<p class=note><a href='../index.html'>トップ（価格・ポイントまとめ）</a>　<a href='../sale.html'>セール日程</a>　<a href='../manga/index.html'>やまのてマンガ</a></p></section><!--/related-->")
        if "<!--related-->" in t:
            t = re.sub(r"<!--related-->.*?<!--/related-->", lambda m: blk, t, flags=re.S)
        else:
            anchor = min([i for i in (t.find("<!--ftr-->"), t.find("<footer")) if i > 0] or [t.rfind("</main>")])
            t = t[:anchor] + blk + "\n" + t[anchor:]
        t = re.sub(r"<style id=relcss>.*?</style>", "", t, flags=re.S).replace("</head>", REL_CSS + "</head>", 1)
        if t != o:
            f.write_text(t, encoding="utf-8"); n += 1
    return n


def apply_article_manners():
    """記事ページのお作法：見えるパンくず／目次（見出しへのジャンプ）／書いた人（運営方針へのリンク）"""
    n = 0
    targets = list((SITE / "articles").glob("*.html")) + list((SITE / "manga" / "w").glob("*.html"))
    sp = Path(__file__).resolve().parent / "data/article_short_titles.json"   # パンくずは短い名前（文の途中で切らない。2026-11-29）
    crumb = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
    for f in targets:
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        if "<!--redirect-->" in t:
            continue
        o = t
        t = re.sub(r"<!--man-->.*?<!--/man-->", "", t, flags=re.S)
        t = re.sub(r"<style id=artcss>.*?</style>", "", t, flags=re.S)
        if f.parent.name == "articles":   # 元の記事に書かれた道順があると2本になるので、ここで入れる1本だけにする（2026-11-29）
            t = re.sub(r"<nav class=['\"]?bc['\" ].*?</nav>", "", t, flags=re.S)
        m = re.search(r"<title>(.*?)</title>", t, flags=re.S)
        title = html.unescape(m.group(1)).split("｜")[0].strip() if m else ""
        is_manga = f.parent.name == "w"
        if is_manga:
            wname = (title.split("』")[0] + "』") if "』" in title else title[:30]
            bc = f"<nav class=bc aria-label='パンくず'><a href='../../index.html'>トップ</a> › <a href='../index.html'>やまのてマンガ</a> › {esc(wname)}</nav>"
        else:
            bc = f"<nav class=bc aria-label='パンくず'><a href='../index.html'>トップ</a> › <a href='../compare/index.html'>比較記事</a> › {esc(crumb.get(f.stem) or (title if len(title) <= 40 else title[:39] + '…'))}</nav>"
        # 見出しにidを付けて目次を作る（記事のみ・見出し4つ以上）
        toc = ""
        if not is_manga:
            heads = []
            def addid(mm):
                attrs, txt = mm.group(1), mm.group(2)
                plain = re.sub(r"<[^>]+>", "", txt).strip()
                if plain in ("ほかの比較記事", "関連記事", "関連する記事") or not plain:
                    return mm.group(0)
                hid = re.search(r"id=['\"]?([\w-]+)", attrs)
                hid = hid.group(1) if hid else f"s{len(heads) + 1}"
                heads.append((hid, plain))
                return f"<h2 id={hid}{re.sub(r'id=[^ >]+', '', attrs)}>{txt}</h2>"
            t = re.sub(r"<h2([^>]*)>(.*?)</h2>", addid, t, flags=re.S)
            if len(heads) >= 4 and "class=toc" not in t:  # 記事に手書きの目次があれば自動の目次は足さない（2つ出ないように）
                toc = "<nav class=toc aria-label='目次'><b>目次</b><ol>" + "".join(f"<li><a href='#{h}'>{esc(x[:50])}</a></li>" for h, x in heads) + "</ol></nav>"
        author = ("<div class=author><img src='../img/brand/logo_v8.png' width=44 height=44 alt='やまのて'>"
                  "<div><b>この記事を書いた人：やまのて管理人</b><br>価格・ポイント・レビューなど公開データをもとに、数字の条件で商品を選んでいます。使っていない商品の体験談は書きません。"
                  f"<a href='{'../../' if is_manga else '../'}about.html'>運営方針</a>" + ("" if is_manga else "・<a href='../compare-method.html'>比較のしかた</a>") + "</div></div>")
        if is_manga:
            author = author.replace("'../img/brand", "'../../img/brand")
        # 差し込み：パンくず＝main直後（ヘッダーの後）、目次＝h1の後の最初の段落群の後、書いた人＝フッター/関連記事の前
        t = t.replace("</head>", ART_CSS + "</head>", 1)
        mh = re.search(r"<!--/hdr-->|</header>", t)
        pos = mh.end() if mh else t.find("<main>") + 6
        t = t[:pos] + "<!--man-->" + bc + "<!--/man-->" + t[pos:]
        if toc:
            h1 = t.find("</h1>")
            nxt = t.find("<h2", h1)
            if h1 > 0 and nxt > 0:
                t = t[:nxt] + "<!--man-->" + toc + "<!--/man-->" + t[nxt:]
        anchor = min([i for i in (t.find("<!--related-->"), t.find("<!--ftr-->"), t.find("<footer")) if i > 0] or [t.rfind("</main>")])
        t = t[:anchor] + "<!--man-->" + author + "<!--/man-->" + t[anchor:]
        if t != o:
            f.write_text(t, encoding="utf-8"); n += 1
    return n


OTHER_BC = {
    "manga/index.html": [("トップ", "index.html"), ("やまのてマンガ", None)],
    "manga/faq.html": [("トップ", "index.html"), ("やまのてマンガ", "manga/index.html"), ("よくある質問", None)],
    "manga/theme/free-now.html": [("トップ", "index.html"), ("やまのてマンガ", "manga/index.html"), ("いま無料で読めるマンガ", None)],
    "manga/store-compare.html": [("トップ", "index.html"), ("やまのてマンガ", "manga/index.html"), ("電子書籍ストア比較", None)],
    "manga/new-releases.html": [("トップ", "index.html"), ("やまのてマンガ", "manga/index.html"), ("マンガ新刊の発売日カレンダー", None)],
    "manga/theme/always-free.html": [("トップ", "index.html"), ("やまのてマンガ", "manga/index.html"), ("いつでも無料で読めるマンガ", None)],
    "manga/theme/adapted.html": [("トップ", "index.html"), ("やまのてマンガ", "manga/index.html"), ("アニメ化・ドラマ化されたマンガ", None)],
    "sale.html": [("トップ", "index.html"), ("セール日程", None)],
    "about.html": [("トップ", "index.html"), ("運営者情報", None)],
    "privacy.html": [("トップ", "index.html"), ("プライバシーポリシー・免責事項", None)],
    "compare-method.html": [("トップ", "index.html"), ("比較のしかた", None)],
}


def apply_other_breadcrumbs():
    n = 0
    for rel, items in OTHER_BC.items():
        f = SITE / rel
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        if "<!--redirect-->" in t:
            continue
        o = t
        t = re.sub(r"<!--obc-->.*?<!--/obc-->", "", t, flags=re.S)
        depth = rel.count("/")
        up = "../" * depth
        vis = " › ".join((f"<a href='{up}{h}'>{esc(nm)}</a>" if h else esc(nm)) for nm, h in items)
        ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": nm, "item": BASE + (h if h else rel).replace("index.html", "") if (h or rel) else BASE}
            for i, (nm, h) in enumerate(items)]}
        extra = ""
        if rel == "sale.html":
            extra = f"<p style='font-size:12px;color:#665d55;margin:4px 0'>更新日：{datetime.date.fromtimestamp(f.stat().st_mtime).isoformat()}　文：やまのて管理人（<a href='about.html'>運営者情報</a>）</p>"
        blk = f"<!--obc--><nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'>{vis}</nav>{jsonld(ld)}<!--/obc-->"
        mh = re.search(r"<!--/hdr-->|</header>", t)
        pos = mh.end() if mh else t.find("<main") + 6
        if pos < 7:   # ヘッダーも<main>も見つからないページには入れない（先頭に差し込んでHTMLを壊さない）
            continue
        t = t[:pos] + blk + t[pos:]
        if extra:
            h1e = t.find("</h1>")
            if h1e > 0:
                t = t[:h1e + 5] + "<!--obc-->" + extra + "<!--/obc-->" + t[h1e + 5:]
        if t != o:
            f.write_text(t, encoding="utf-8"); n += 1
    return n


# ---------- 導線（2026-11-14）：楽天だけでなくYahoo!・Amazonも／古い記事に「すぐ見る」／セールページの上にボタン ----------
import urllib.parse as _up
_CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
def yahoo_search(q):
    return "https://ck.jp.ap.valuecommerce.com/servlet/referral?sid=3784510&pid=892726197&vc_url=" + _up.quote("https://shopping.yahoo.co.jp/search?p=" + _up.quote(q), safe="")
def amazon_search(q):
    return f"https://www.amazon.co.jp/s?k={_up.quote(q)}&tag={_CFG.get('amazon_tag','')}"
def _query(name):
    q = re.sub(r"^\s*\d+\.\s*", "", name)
    q = re.sub(r"[（(【\[].*?[）)】\]]", " ", q)
    q = q.replace("｜", " ").replace("…", " ")
    words = [w for w in re.split(r"[\s　]+", q) if w]
    out = ""
    for w in words:
        if len(out) + len(w) > 28:
            break
        out += (" " if out else "") + w
    return out or q[:28]
FLOW_CSS = "<style id=flowcss>.hist{display:block;margin-top:4px;font-size:13px;font-weight:700;color:#0f766e}.hist small{display:block;font-weight:400;font-size:11px;color:#5f5f5f}.buybox{background:#fffaf5;border:1px solid #f3d9c4;border-radius:14px;padding:12px 14px 4px;margin:14px 0 22px}.bbh{margin:0 0 8px!important;font-weight:800;font-size:15px}.bbh span{display:block;font-weight:400;font-size:12px;color:#5f5f5f}.btns{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin:8px 0 12px}.btns a{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-height:62px;margin:0!important;padding:10px 26px 10px 12px!important;border-radius:12px!important;font-size:17px!important;font-weight:900!important;text-decoration:none!important;line-height:1.25;box-shadow:0 4px 0 rgba(0,0,0,.22);transition:transform .08s,filter .15s}.btns a:hover{filter:brightness(1.07)}.btns a:active{transform:translateY(3px);box-shadow:0 1px 0 rgba(0,0,0,.22)}.btns a:focus-visible{outline:3px solid #2563eb;outline-offset:2px}.btns a small{font-size:13px;font-weight:700;opacity:.95}.btns a small.pt{font-size:12px;font-weight:800;background:rgba(255,255,255,.22);border-radius:99px;padding:1px 8px}.btns a .sn{display:flex;align-items:center;gap:6px}.btns a em{font-style:normal;font-size:11px;background:#fff;color:#bf0000;border-radius:99px;padding:1px 7px}.btns .r{background:#bf0000!important;color:#fff!important}.btns .y{background:#d4002a!important;color:#fff!important}.btns .a{background:#ff9900!important;color:#111!important}.btns .a em{color:#b45309}.btns a:after{content:'›';position:absolute;right:12px;top:50%;transform:translateY(-55%);font-size:24px;font-weight:700}.mini{padding:7px 14px!important;font-size:13px!important}.quick{background:#fff7ed;border:1px solid #fdba74;border-radius:12px;padding:10px 16px;margin:12px 0}.quick b{display:block;margin-bottom:4px}.quick li{margin:3px 0}.quick a.go{font-weight:800;color:#bf0000}</style>"


def apply_flow():
    n = 0
    for f in sorted((SITE / "articles").glob("*.html")):
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        if "<!--redirect-->" in t:
            continue
        o = t
        t = re.sub(r"<style id=flowcss>.*?</style>", "", t, flags=re.S)
        t = re.sub(r"<!--qk-->.*?<!--/qk-->", "", t, flags=re.S)
        t = re.sub(r"<!--ms-->.*?<!--/ms-->", "", t, flags=re.S)
        t = t.replace("</head>", FLOW_CSS + "</head>", 1)
        items = []
        def addbtn(mm):
            before = t[:mm.start()]
            hs = re.findall(r"<h[23][^>]*>(.*?)</h[23]>", before[-6000:], flags=re.S)  # 一番近い見出し（h3があればh3＝商品名。h2だと節名が並ぶ 2026-11-16）
            name = re.sub(r"<[^>]+>", "", hs[-1]).strip() if hs else ""
            blk = mm.group(0)
            if "hb.afl.rakuten" not in blk or not name:
                return blk
            rl = re.search(r"href='([^']+)'", blk).group(1)
            items.append((name, rl))
            return blk   # 検索リンクは付けない（同じ商品が出ないため）。3モールの直リンクは gen_articles が付ける
        t = re.sub(r"<p class=btns>.*?</p>", addbtn, t, flags=re.S)
        # 最初の購入ボタンが遅い記事（手書きの記事）には、上に「すぐ見る」を置く
        body = t[t.find("<body"):]
        plain = re.sub(r"<[^>]+>", "", body)
        first = body.find("hb.afl.rakuten")
        ratio = len(re.sub(r"<[^>]+>", "", body[:first])) / max(1, len(plain)) if first > 0 else 1
        if items and ratio > 0.3 and "<!--cmp-->" not in t:
            lis = "".join("<li>" + esc(re.sub(r"^\s*\d+\.\s*", "", nm)[:40]) + "　<a class=go href='" + esc(html.unescape(u)) + "' rel='sponsored nofollow noopener' target=_blank>楽天で見る →</a></li>" for nm, u in items[:8])
            box = f"<!--qk--><div class=quick><b>この記事で紹介している商品（すぐ見る）</b><ul>{lis}</ul></div><!--/qk-->"
            pos = t.find("<nav class=toc")
            if pos < 0:
                pos = t.find("<h2")
            t = t[:pos] + box + t[pos:]
        if t != o:
            f.write_text(t, encoding="utf-8"); n += 1
    # セール日程ページ：上にお店のボタン
    f = SITE / "sale.html"
    if f.exists():
        t = f.read_text(encoding="utf-8"); t = re.sub(r"<!--salebtn-->.*?<!--/salebtn-->", "", t, flags=re.S)
        rak = f"https://hb.afl.rakuten.co.jp/hgc/{_CFG['affiliate_id']}/?pc=" + _up.quote("https://www.rakuten.co.jp/", safe="")
        yah = "https://ck.jp.ap.valuecommerce.com/servlet/referral?sid=3784510&pid=892726197&vc_url=" + _up.quote("https://shopping.yahoo.co.jp/", safe="")
        amz = f"https://www.amazon.co.jp/blackfriday?tag={_CFG.get('amazon_tag', '')}"  # 検索結果ではなく公式のセール会場
        st = "display:inline-block;margin:4px 8px 4px 0;padding:9px 16px;border-radius:99px;font-weight:800;text-decoration:none;font-size:14px"
        btn = (f"<!--salebtn--><p><a style='{st};background:#bf0000;color:#fff' href='{esc(rak)}' rel='sponsored nofollow noopener' target=_blank>楽天市場を見る</a>"
               f"<a style='{st};background:#d4002a;color:#fff' href='{esc(yah)}' rel='sponsored nofollow noopener' target=_blank>Yahoo!ショッピングを見る</a>"
               f"<a style='{st};background:#ff9900;color:#111' href='{esc(amz)}' rel='sponsored nofollow noopener' target=_blank>Amazonを見る</a>"
               f"<a style='{st};background:#fff;color:#bf0000;border:2px solid #bf0000' href='articles/black-friday-2026.html'>ブラックフライデーのおすすめ →</a></p><!--/salebtn-->")
        h1e = t.find("</h1>")
        nxt = t.find("<h2", h1e)
        if h1e > 0 and nxt > 0:
            t = t[:nxt] + btn + t[nxt:]
            f.write_text(t, encoding="utf-8")
    return n


def write_compare_hub():
    """比較記事の専用入口：compare/index.html（マンガの /manga/ と同じ考え方。記事のURLは変えない）。カテゴリは data/article_categories.json。"""
    cat = json.loads((HERE / "data" / "article_categories.json").read_text(encoding="utf-8"))
    cards = {}
    for c in re.findall(r"<a class=ha .*?</a>", article_cards(), re.S):
        m = re.search(r"href='articles/([^']+)\.html'", c)
        if m:
            cards[m.group(1)] = c
    bf = SITE / "articles" / "black-friday-2026.html"
    if bf.exists():
        t = bf.read_text(encoding="utf-8"); mt = re.search(r"<title>(.*?)</title>", t)
        hp = hero_path(bf.name)
        cards["black-friday-2026"] = (f"<a class=ha href='articles/black-friday-2026.html'><span class=tag>セール</span>"
                                      + (f"<img src='{esc(hp)}' alt='' loading=lazy>" if hp else "") + f"<b>{esc(mt.group(1) if mt else 'ブラックフライデー2026')}</b></a>")
    def fix(c):
        c = c.replace("href='articles/", "href='../articles/")
        return re.sub(r"<img src='(?!https?:|/|\.\./)", "<img src='../", c)
    # 新着順（公開した日時の新しい順）。上に「新着」の段、カテゴリの中も新しい順（2026-11-23 持ち主「新着順を上のほうに」）
    pf = HERE / "data" / "article_posted.json"
    posted = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else {}
    order = sorted(cards, key=lambda k: (posted.get(k, ""), k), reverse=True)
    today = datetime.date.today()
    def newtag(k):
        try:
            d = datetime.datetime.fromisoformat(posted[k]).date()
        except Exception:
            return ""
        return f"<span class=newb>NEW {d.month}/{d.day}</span>" if (today - d).days <= 7 else f"<span class=dtb>{d.month}/{d.day}公開</span>"
    def dec(k):
        c = fix(cards[k]); t = newtag(k)
        return c.replace("<span class=tag>", f"<span class=tag>", 1).replace("</a>", f"{t}</a>", 1) if t else c
    placed, secs = set(), ""
    latest = order[:6]
    secs += f"<h2 class=cmph>🆕 新着の比較記事<small>（新しい順・{len(latest)}本）</small></h2><div class=hgrid>{''.join(dec(k) for k in latest)}</div>"
    for name, slugs in cat.items():
        ks = [k for k in order if k in slugs]
        placed.update(ks)
        if ks:
            secs += f"<h2 class=cmph>{esc(name)}<small>（{len(ks)}本）</small></h2><div class=hgrid>{''.join(dec(k) for k in ks)}</div>"
    rest = [k for k in order if k not in placed]
    if rest:
        secs += f"<h2 class=cmph>その他<small>（{len(rest)}本）</small></h2><div class=hgrid>{''.join(dec(k) for k in rest)}</div>"
    total = len(cards)
    title = f"比較記事の一覧（全{total}本）｜家電・美容・日用品・通信・サービスをカテゴリ別に｜やまのて"
    desc = f"やまのての比較記事{total}本を、家電・美容・日用品・通信・サービスなどカテゴリ別にまとめました。楽天・Yahoo!・Amazonの実質価格・レビューで商品を比べています。"
    url = BASE + "compare/index.html"
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url, "description": desc,
          "isPartOf": {"@type": "WebSite", "name": "やまのて", "url": BASE}}
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "トップ", "item": BASE}, {"@type": "ListItem", "position": 2, "name": "比較記事", "item": url}]}
    head = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)}</title>"
            f"<meta name=description content='{esc(desc)}'><link rel=canonical href='{url}'>"
            f"<meta property=og:type content=website><meta property=og:title content=\"{esc(title)}\"><meta property=og:description content=\"{esc(desc)}\"><meta property=og:url content='{url}'>"
            f"<meta property=og:image content='{BASE}img/brand/x_header.png'><meta name=twitter:card content=summary_large_image>"
            f"{STATIC_CSS}{jsonld(ld)}{jsonld(bc)}<style>.cmph{{font-size:18px;margin:24px 0 8px;padding-left:10px;border-left:5px solid #bf0000}}.cmph small{{font-weight:400;font-size:13px;margin-left:6px;color:var(--mut,#665d55)}}.newb,.dtb{{margin:0 12px 10px;align-self:flex-start;font-size:11px;font-weight:800;border-radius:99px;padding:1px 8px}}.newb{{background:#bf0000;color:#fff}}.dtb{{color:var(--mut,#665d55);border:1px solid var(--line,#e7e5e4)}}</style></head>")
    body = (f"<body><main><!--hdr-->{CSS}{header('../')}<!--/hdr-->"
            f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='../index.html'>トップ</a> › 比較記事</nav>"
            f"<h1 style='font-size:22px;margin:8px 0 6px'>比較記事の一覧（全{total}本）</h1>"
            f"<p style='font-size:14px;color:var(--mut,#665d55);margin:0 0 6px'>楽天・Yahoo!・Amazonの価格・ポイント・レビューで、商品やサービスを比べた記事を、カテゴリ別にまとめました。価格・ポイント・レビュー数は定期的に更新しています（<a href='../compare-method.html'>比較のしかた</a>）。</p>"
            f"{secs}{footer('../')}</main></body></html>")
    out = SITE / "compare"; out.mkdir(exist_ok=True)
    (out / "index.html").write_text(head + body, encoding="utf-8")
    return total


def run_all():
    write_header_tpl()
    write_static()
    apply_index()
    write_compare_hub()
    apply_pages()
    for nm in ("about.html", "privacy.html"):  # ヘッダーも入れる
        pass
    n = apply_trust()
    apply_top_quick()
    write_404()
    apply_related()
    apply_article_manners()
    apply_other_breadcrumbs()
    apply_flow()
    apply_basics()
    try:  # GA4のタグ（全ページ）。site/bot/ga.py（クラウドと共通）
        import importlib.util
        _sp = importlib.util.spec_from_file_location("ga", SITE / "bot" / "ga.py")
        _ga = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_ga); _ga.apply(str(SITE))
    except Exception as e:
        print("GA4タグを入れられず", e)
    return n


if __name__ == "__main__":
    print("trust", run_all(), "pages")
