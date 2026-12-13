"""動画ページ：site/video/index.html（U-NEXT・アクセストレード提携中）

元データ：data/unext_titles.json（2026-11-24にU-NEXT公式で確認した配信状況）。確認できたものだけ載せる。
U-NEXTガイドラインの守る点（2026.11.9改訂）：PR表記をファーストビュー／「無料で見放題」「無料で視聴」と書かない／
31日間無料トライアルを「期間限定・今だけ」と書かない／ポイント作品を見放題と書かない／
「本ページの情報は○○年○月時点のものです。最新の配信状況はU-NEXTサイトにてご確認ください。」を入れる／価格は税込／
作品画像・ポスターは使わない（原作マンガの表紙だけ）／日テレ・TBS・FOD系は載せない／リンクはジャンル別LP（アクセストレードのリンクコードそのまま）。
"""
import datetime
import re
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_hub as gh  # noqa: E402
import gen_manga as gm  # noqa: E402

esc = html.escape
D = json.loads((HERE / "data" / "unext_titles.json").read_text(encoding="utf-8"))
CK = datetime.date.fromisoformat(D["checked_at"])
W = json.loads((HERE / "data" / "manga_works.json").read_text(encoding="utf-8"))
LP_ANIME = "https://h.accesstrade.net/sp/cc?rk=0100ougc00p32l"   # アニメ用LP（ID1159212）
LP_NHK = "https://h.accesstrade.net/sp/cc?rk=0100oycr00p32l"     # NHK専用LP（ID1164267）。NHK作品はこのLPだけ
LP_MOVIE = "https://h.accesstrade.net/sp/cc?rk=0100ngf100p32l"   # 映画LP（ID1094365）
LP_GENERAL = "https://h.accesstrade.net/sp/cc?rk=0100fbyw00p32l" # 汎用LP「動画を見るならU-NEXT」（ID715352）
BY = {t["title"]: t for t in D["titles"]}
_pf = HERE / "data" / "video_posters.json"
POSTERS = json.loads(_pf.read_text(encoding="utf-8")) if _pf.exists() else {}   # 公式サイトの画像（tools/ingest_posters.py）。出典つきで載せる
SLUG = {'SPY×FAMILY': 'spy-family', 'ハイキュー!!': 'haikyu', 'キングダム': 'kingdom', 'ブルーロック': 'blue-lock', 'SAKAMOTO DAYS': 'sakamoto-days', '約束のネバーランド': 'yakusoku-neverland', '僕の心のヤバイやつ': 'boku-yaba', '彼女、お借りします': 'kanokari', 'ヒカルの碁': 'hikaru-no-go', 'シャングリラ・フロンティア': 'shangri-la-frontier', '新テニスの王子様': 'shin-tennis', 'ホタルの嫁入り': 'hotaru-no-yomeiri', '天国大魔境': 'tengoku-daimakyo', 'ザ・ファブル': 'the-fable', 'これは経費で落ちません！': 'keihi'}

# (U-NEXTの作品名, マンガ作品ID, 種別, ひと言（自分の言葉）, 話数の表記)
ITEMS = [
    ("SPY×FAMILY", "20206940", "見放題", "正体を隠したスパイ・殺し屋・超能力者の少女が「家族」を演じるスパイコメディ。", "シーズン1〜3、劇場版も見放題"),
    ("ハイキュー!!", "koboa07e80a4008139bebd5748703259b8b3", "見放題", "弱小だった烏野高校排球部が全国を目指す、青春バレーボール。", "1期〜TO THE TOPほか、劇場版・OVAも見放題"),
    ("キングダム", "kobodcf484ebabcb385ca9f45621f968b76b", "見放題", "戦災孤児の少年が、中華統一をめざす王とともに大将軍を目指す戦国大河。", "第1〜6シリーズ（実写映画2作も見放題）"),
    ("ブルーロック", "ebj495291", "見放題", "日本をW杯優勝に導くストライカーを1人だけ残す、サッカーの生き残り競争。", "第1期24話・VS. U-20 JAPAN 14話"),
    ("SAKAMOTO DAYS", "20206948", "見放題", "引退した伝説の殺し屋が、家族と商店の日常を守りながら戦うアクション。", "全22話"),
    ("約束のネバーランド", "ebj390133", "見放題", "楽園に見えた孤児院の裏を知った子どもたちの、脱走をめぐる頭脳戦。", "シーズン1・2（実写映画も見放題）"),
    ("僕の心のヤバイやつ", "ebj516901", "見放題", "教室の隅で過ごす男子と、クラスの人気者の少女の距離が縮まっていく青春ラブコメ。", "12話・13話の2シーズン"),
    ("彼女、お借りします", "ebj424599", "見放題", "フラれた大学生がレンタル彼女と出会い、嘘から始まる関係が動くラブコメ。", "シーズン1・3〜5（各12話）"),
    ("ヒカルの碁", "kB00AA6MPWU", "見放題", "囲碁の天才棋士の霊に取りつかれた小学生が、碁の世界を駆け上がる。", "全75話"),
    ("シャングリラ・フロンティア", "2509734", "見放題", "クソゲー好きの主人公が、神ゲーと呼ばれるVRゲームの世界を冒険するゲームファンタジー。", "シーズン1・2（各25話）"),
    ("新テニスの王子様", "ebj134503", "見放題", "日本代表合宿に集められた中学生たちが世界に挑む、テニスの新章。", "13話・U-17 WORLD CUP 13話ほか"),
    ("ホタルの嫁入り", "ebj769663", "見放題", "余命を告げられた令嬢が、命を狙った殺し屋に結婚を持ちかける物語。2026年の新作アニメ。", "毎週土曜に更新中（2026年12月10日時点で全9話）"),
    ("天国大魔境", "2509732", "ポイント", "文明が崩壊した世界で、外の世界と「天国」を目指す旅のSF。", "全13話（1話275円・税込）"),
    ("ザ・ファブル", "2509724", "見放題", "伝説の殺し屋が1年間「普通の人」として暮らす、ユーモアのあるクライムアクション。", "アニメ全25話・実写映画2作が見放題"),
]
NHK = ("これは経費で落ちません！", "kobo1e66bc136efa3aafa944dfc854a9f2b0", "ポイント", "経理部の森若さんが、社内の経費の謎を解いていく会社ドラマ（NHKドラマ）。", "全10話（1話220円・税込）")


PG_CSS = ("<style id=pgcss>.pg{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:10px 0 18px}"
          ".pc{display:flex;flex-direction:column;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;overflow:hidden;text-decoration:none;color:var(--fg);box-shadow:0 2px 6px rgba(0,0,0,.06)}"
          ".pc:hover{box-shadow:0 6px 16px rgba(0,0,0,.16);transform:translateY(-2px)}.pc .pi{position:relative;aspect-ratio:3/4;background:#222;overflow:hidden}"
          ".pc .pi img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center 30%}.pc .pi .bgb{position:absolute;inset:-12px;background-size:cover;background-position:center;filter:blur(12px) brightness(.75)}.pc .pi img.ld{object-fit:contain}.pc .pi.w{display:flex;flex-direction:column}.pc .pi.w img.wi{position:static;inset:auto;width:100%;height:auto;flex:none;aspect-ratio:auto}.pc .pi.w .wt{flex:1;display:flex;align-items:center;justify-content:center;padding:10px 8px;color:#fff;font-weight:900;font-size:15px;line-height:1.4;text-align:center}.pg.l{grid-template-columns:repeat(4,1fr)}.pc .pi.l{aspect-ratio:16/10}.pc .pi .tt{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;color:#fff;font-weight:900;text-align:center;padding:10px;font-size:14px;line-height:1.35}"
          ".pc .pi .tt i{font-style:normal;font-size:28px}.pc .pst2{color:#d97706;font-weight:900;padding:0 9px 2px;font-size:13px;white-space:nowrap}.pc .pst2 small{font-weight:700;color:var(--mut,#665d55);font-size:11px;margin-left:2px}.pc .pb{position:absolute;left:6px;top:6px;z-index:2;font-size:10px;font-weight:900;border-radius:99px;padding:2px 8px}.pb.ok{background:#16a34a;color:#fff}.pb.pt{background:#f59e0b;color:#111}"
          ".pc .pn{padding:8px 9px 4px;font-size:13px;font-weight:800;line-height:1.35;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.7em}"
          ".pc .pm{padding:0 9px 6px;font-size:11px;color:var(--mut,#665d55)}.pc .pgo{margin:auto 9px 9px;text-align:center;background:#111827;color:#fff;font-weight:900;font-size:12px;border-radius:99px;padding:6px 0}"
          ".vh{margin:0 -16px 14px;padding:20px 18px;color:#fff;background:linear-gradient(135deg,#111827,#6366f1)}.vh h1{margin:0 0 4px;font-size:24px;line-height:1.35}.vh p{margin:4px 0;font-size:14px;opacity:.95}"
          ".vh .chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.vh .chips a{background:rgba(255,255,255,.18);color:#fff;border-radius:99px;padding:6px 14px;font-weight:800;font-size:13px;text-decoration:none}"
          ".chips2{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 6px}.chips2 a{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:99px;padding:5px 13px;font-weight:800;font-size:13px;text-decoration:none;color:var(--fg)}.vsec{font-size:18px;margin:22px 0 4px;padding-left:10px;border-left:5px solid #6366f1}.vsec small{font-weight:400;font-size:12px;color:var(--mut,#665d55);margin-left:6px}"
          "@media(max-width:900px){.pg{grid-template-columns:repeat(4,1fr)}.pg.l{grid-template-columns:repeat(3,1fr)}}@media(max-width:700px){.pg{grid-template-columns:repeat(3,1fr);gap:8px}.pg.l{grid-template-columns:repeat(2,1fr)}.pc .pn{font-size:12px}}@media(max-width:480px){.pg{grid-template-columns:repeat(2,1fr)}}</style>")


def alt_of(po):
    return "（DVDのジャケット）" if po.get("buy") else "（公式サイトの画像）"


def pu(po, up=""):
    """ポスターの場所。お店の商品画像（楽天ブックスのジャケット）は https のまま使う。"""
    return po["img"] if po["img"].startswith("http") else up + po["img"]


def _tone(img):
    """横長画像の下の面の色：画像の平均色を暗くしたもの（上＝やや明るい、下＝濃い）。"""
    if img.startswith("http"):
        r, g_, b = next((v["tone"] for v in POSTERS.values() if v.get("img") == img and v.get("tone")), (45, 40, 40))
        return f"rgb({int(r*.55)},{int(g_*.55)},{int(b*.55)})", f"rgb({int(r*.30)},{int(g_*.30)},{int(b*.30)})"
    try:
        from PIL import Image as _I
        im = _I.open(HERE / "site" / img).convert("RGB").resize((1, 1))
        r, g_, b = im.getpixel((0, 0))
        return f"rgb({int(r*.55)},{int(g_*.55)},{int(b*.55)})", f"rgb({int(r*.30)},{int(g_*.30)},{int(b*.30)})"
    except Exception:
        return "#2b2f3a", "#15171d"


def pcard(href, name, slug=None, cover=None, status="見放題", meta="", i=0, land=False):
    """マンガサイトのような、表紙・ポスター中心のカード。"""
    po = POSTERS.get(slug) if slug else None
    g = GRADS[i % len(GRADS)]
    if po:
        up = "../" if href.startswith("w/") else "../../"
        wide = (not land) and po["w"] > po["h"] * 1.1   # 横長の画像は切らずに全体を見せる（縦長の公式ポスターが見つかるまでの暫定・持ち主「切れてるのはひどい」）   # 縦長のカードに横長の画像：全体が見えるように、ぼかした背景の上に置く
        if wide:   # 横長の画像：切らずに上にいっぱいに置き、下は画像の色の面に作品名（縦長のカードにそろえる・持ち主「全件縦長に」）
            c1, c2 = _tone(po["img"])
            img = (f"<img class=wi src='{esc(pu(po, up))}' alt='{esc(name)}{alt_of(po)}' loading=lazy width={po['w']} height={po['h']}>"
                   f"<span class=wt>{esc(name)}</span>")
            bgc = f"style='background:linear-gradient(180deg,{c1},{c2})'"
        else:
            _r = po["w"] / po["h"]
            if abs(_r - 0.75) > 0.015:   # 3:4からずれる縦長画像は切らずに全体を見せる（2026-11-25 持ち主「切れてる画像をもれなく」）
                c1, c2 = _tone(po["img"])
                img = f"<img class=ld src='{esc(pu(po, up))}' alt='{esc(name)}{alt_of(po)}' loading=lazy width={po['w']} height={po['h']} style='object-position:center'>"
                bgc = f"style='background:linear-gradient(180deg,{c1},{c2})'"
            else:
                img = f"<img src='{esc(pu(po, up))}' alt='{esc(name)}{alt_of(po)}' loading=lazy width={po['w']} height={po['h']}>"
                bgc = "style='background:#111'"
    elif cover:
        img = f"<img src='{esc(cover)}' alt='原作マンガ『{esc(name)}』の表紙' loading=lazy>"
        bgc = ""
    else:
        img = f"<div class=tt style='background-image:linear-gradient(145deg,{g})'><i>🎬</i>{esc(name[:26])}</div>"
        bgc = ""
    bd = "<span class='pb ok'>見放題</span>" if status == "見放題" else "<span class='pb pt'>ポイント作品</span>"
    _rt = ((REVIEWS.get(slug) or {}).get("rating") or {}).get("score") if slug else None
    _stt = ""
    if _rt:   # 星評価をカードの画像の右上に（2026-11-24 持ち主「トップ画像・トップ面にも星評価を」）
        _stt = f"<div class=pst2>★{float(_rt):.1f}<small>（{int((REVIEWS.get(slug) or {}).get('rating', {}).get('count') or 0):,}件）</small></div>"
    return (f"<a class=pc href='{href}'><div class='pi{' l' if land else ''}{' w' if (po and wide) else ''}' {bgc}>{bd}{img}</div><div class=pn>{esc(name)}</div>{_stt}<div class=pm>{esc(meta)}</div><div class=pgo>くわしく見る ›</div></a>")


VH_CSS = ("<style id=vhcss>.vtop{position:sticky;top:0;z-index:10;margin:0 -16px;padding:8px 16px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px 14px;background:rgba(255,255,255,.95);border-bottom:1px solid var(--line,#e7e5e4)}"
          ".vlogo{display:flex;align-items:center;gap:10px;text-decoration:none;font-weight:900;font-size:18px;letter-spacing:.02em;color:inherit!important}.vlogo small{display:block;font-size:10px;font-weight:800;color:var(--mut,#665d55);letter-spacing:.14em;line-height:1}"
          ".vlinks{display:flex;flex:1 0 auto;justify-content:flex-end;align-items:center;gap:12px;white-space:nowrap;overflow-x:auto;scrollbar-width:none}.vlinks a{flex:none;font-size:13px;font-weight:700;text-decoration:none;color:var(--mut,#665d55);padding:4px 0}"
          ".vlinks a:hover{color:#4f46e5}.vlinks .sep{width:1px;height:14px;background:var(--line,#e7e5e4);flex:none}.vlinks a.mbtn{color:#fff;background:#be123c;border-radius:99px;padding:5px 12px;font-weight:900;box-shadow:0 2px 0 rgba(0,0,0,.18)}"
          ".vlinks a.sbtn{color:#fff;background:linear-gradient(135deg,#0f766e,#22c55e);border-radius:99px;padding:5px 12px;font-weight:900;box-shadow:0 2px 0 rgba(0,0,0,.18)}.vlinks a.cur{color:#4f46e5}"
          "@media (max-width:700px){.vlinks{order:3;flex-basis:100%;justify-content:space-between;gap:4px 6px;flex-wrap:wrap;overflow:visible;border-top:1px solid var(--line,#e7e5e4);padding-top:4px}.vlinks a{font-size:11px;padding:4px 0}.vlinks .sep{display:none}.vlinks a.mbtn,.vlinks a.sbtn{padding:4px 7px;font-size:11px;box-shadow:none}}@media (max-width:360px){.vlinks a{font-size:10px}.vlinks a.mbtn,.vlinks a.sbtn{padding:3px 5px;font-size:10px}}</style>")


def vnav(vup):
    """動画ページ共通の下部ナビ（内部リンクを増やし、どのページからも一覧・特集へ行けるように）。"""
    return ("<p class=note style='margin:16px 0 4px'><b>やまのて動画</b>　" + "　".join(f"<a href='{vup}{u}'>{t}</a>" for u, t in (
        ("index.html", "作品一覧"), ("movie.html", "映画"), ("drama.html", "ドラマ"), ("anime.html", "アニメ"), ("theme/mihoudai.html", "見放題の作品"),
        ("theme/manga-origin.html", "原作がマンガの作品"), ("faq.html", "Q&amp;A"))) + "</p>")


def vheader(vup, rup):
    """全ページ共通のメニュー（物販サイトと同じ形式・検索窓つき）＋動画の中の小さなメニュー。呼び出し側が <!--hdr--> で囲む。vup＝動画フォルダへの相対、rup＝サイトのルートへの相対。"""
    return gh.HDR_CSS + gh.header(rup)


def cover_img(w):
    if w.get("real_id"):
        u = gm.cover(w, "001", "M")
    else:
        u = (w.get("covers") or {}).get("1", "")
    return u


def card(name, wid, kind, blurb, eps, lp):
    w = W[wid]
    img = cover_img(w)
    badge = "<span class='bd ok'>見放題</span>" if kind == "見放題" else "<span class='bd pt'>ポイント作品（有料）</span>"
    mpage = f"../manga/w/{wid}.html"
    vpage = f"w/{SLUG[name]}.html"
    return (f"<div class=vc><a class=cv href='{vpage}'>" + (f"<img src='{esc(img)}' alt='原作マンガ『{esc(w['title'])}』の表紙' loading=lazy width=86>" if img else "") + "</a>"
            f"<div class=vb><h3><a href='{vpage}'>{esc(name)}</a> {badge}</h3><p>{esc(blurb)}</p><p class=ep>{esc(eps)}</p>"
            f"<p class=lk><a class=vbtn href='{vpage}'>作品の紹介を見る ›</a> <a class=vm href='{mpage}'>原作マンガ</a></p></div></div>")


CSS = ("<style>.bd{display:inline-block;font-size:11px;font-weight:800;border-radius:99px;padding:2px 9px;margin-left:6px;vertical-align:middle}"
       ".bd.ok{background:#dcfce7;color:#166534}.bd.pt{background:#fef3c7;color:#92400e}"
       ".vgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:12px;margin:10px 0 18px}"
       ".vc{display:flex;gap:12px;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:14px;padding:12px}"
       ".vc .cv img{width:86px;height:auto;border-radius:6px;box-shadow:0 3px 10px rgba(0,0,0,.25);display:block}"
       ".vb{min-width:0}.vb h3{margin:0 0 4px;font-size:16px}.vb p{margin:3px 0;font-size:13px}.vb .ep{color:var(--mut,#665d55);font-size:12px}"
       ".vbtn{display:inline-block;background:#111;color:#fff!important;font-weight:900;font-size:13px;border-radius:99px;padding:7px 16px;text-decoration:none}"
       ".vm{font-size:12px;margin-left:8px}.vbox{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-left:5px solid #111;border-radius:12px;padding:12px 16px;margin:12px 0;font-size:13px}"
       ".vbox ul{margin:6px 0 0;padding-left:1.3em}.prbar{font-size:12px;background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;padding:6px 12px;margin:6px 0 10px}</style>")


_cf = HERE / "data" / "video_cast.json"
CAST = json.loads(_cf.read_text(encoding="utf-8")) if _cf.exists() else {}   # slug -> {synopsis, characters, staff, sources}
HERO_CSS = ("<style id=vherocss>.vhero{margin:0 -16px 16px;padding:22px 18px 18px;color:#fff;background:linear-gradient(135deg,var(--g1,#111827),var(--g2,#6366f1))}"
            ".vhero .wrap{display:flex;gap:16px;align-items:flex-end;max-width:760px;margin:auto}.vhero .pv img{width:128px;height:auto;border-radius:6px;box-shadow:0 6px 18px rgba(0,0,0,.4);display:block;background:#222}"
            ".vhero .pv .cr{display:block;font-size:10px;opacity:.8;margin-top:3px;max-width:128px}.vhero h1{margin:4px 0;font-size:24px;line-height:1.35;text-shadow:0 1px 3px rgba(0,0,0,.3)}"
            ".vhero p{margin:4px 0;font-size:14px;opacity:.95}.vhero .kick{display:inline-block;font-size:11px;font-weight:900;letter-spacing:.1em;background:rgba(255,255,255,.2);border-radius:99px;padding:2px 12px}"
            ".vhero .badge{display:inline-block;font-size:11px;font-weight:800;background:rgba(255,255,255,.18);border-radius:99px;padding:2px 10px;margin:2px 4px 2px 0}"
            ".vhero .bd{margin-left:0}.vhero .go{display:inline-block;margin-top:8px;background:#fff;color:#111!important;font-weight:900;border-radius:99px;padding:9px 20px;text-decoration:none}"
            ".vcast{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}.vcast div{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:10px 14px}"
            ".vcast .av{display:flex;align-items:center;justify-content:center;width:120px;height:120px;border-radius:50%;margin:6px auto 8px;color:#fff;font-size:48px;font-weight:900;background:linear-gradient(135deg,var(--g1,#7c3aed),var(--g2,#f472b6));box-shadow:0 3px 10px rgba(0,0,0,.2)}.vcast img{display:block;margin:0 auto 6px;width:100%;max-width:200px;height:200px;object-fit:contain;background:#f4f4f5;border-radius:10px}.vcast .cr2{display:block;text-align:center;font-size:10px;color:var(--mut,#665d55);margin-bottom:4px}.vcast .rl{display:block;font-size:15px;line-height:1.75;margin-top:4px}.vcast b{display:block;font-size:16px;color:var(--acc,#bf0000)}.vcast small{display:block;color:var(--mut,#665d55);font-size:13px;margin-top:2px}"
            ".vtbl{width:100%;border-collapse:collapse}.vtbl th,.vtbl td{border-bottom:1px solid var(--line,#e7e5e4);padding:8px;text-align:left;vertical-align:top;font-size:14px}.vtbl th{white-space:nowrap;color:var(--mut,#665d55);width:7em}"
            "@media(max-width:560px){.vcast,.chars{grid-template-columns:repeat(2,1fr)!important;gap:8px}.vcast>div,.chars>div{padding:8px 8px!important}.vcast img{height:auto;aspect-ratio:1/1;max-width:100%}.vcast .av{width:88px;height:88px;font-size:36px}.vcast b{font-size:15px}.vcast small{font-size:13px}.vcast .rl{font-size:14px;line-height:1.7}.vcast .cr2{font-size:10px}.ch img.cp{max-width:100%!important;max-height:170px!important}.vhero .wrap{align-items:flex-start}.vhero .pv img{width:96px}.vhero h1{font-size:20px}}</style>")


def _rank_anime(name):
    return [i[0] for i in ITEMS].index(name) if name in [i[0] for i in ITEMS] else 0


def slug_kind_anime(slug):
    return slug.startswith("a-") or any(x["slug"] == slug and x["kind"] == "アニメ映画" for x in load_extra())


SYN3, REV1 = {}, {}
for _n, _d in (("video_syn3.json", SYN3), ("video_rev1.json", REV1)):
    try:
        _d.update(json.loads((HERE / "data" / _n).read_text(encoding="utf-8")))
    except Exception:
        pass
ONELINER = {}
try:
    ONELINER = json.loads((HERE / "data" / "video_oneliner.json").read_text(encoding="utf-8"))
except Exception:
    ONELINER = {}
REVIEWS = {}
try:
    REVIEWS = json.loads((HERE / "data" / "video_reviews.json").read_text(encoding="utf-8"))
except Exception:
    REVIEWS = {}


def review_section(slug):
    """視聴者の評価（星・件数・出どころ）と声の要約。ネタバレ・本文の引用なし。読みやすく：星は大きく、声は『良い声／気になる声』の短い箇条書き（2026-11-25 持ち主「レビューを見やすく・読むのがしんどい」）"""
    r = REVIEWS.get(slug)
    if not r:
        return ""
    rt = r.get("rating") or {}
    star = ""
    if rt.get("score"):
        sc, mx = float(rt["score"]), float(rt.get("max") or 5)
        n = max(0, min(5, round(sc / mx * 5)))
        star = (f"<div class=rvs><span class=stars aria-hidden=true>{'★' * n}{'☆' * (5 - n)}</span> <b>{sc:.1f}</b><span class=mx>/ {mx:g}</span></div>"
                f"<div class=rvsrc>{esc(rt.get('source', ''))}・{int(rt.get('count') or 0):,}件・{esc(str(rt.get('date', ''))[:10])}時点</div>")
    tags = "".join(f"<span class=rvt>{esc(t)}</span>" for t in (r.get("tags") or [])[:5])
    good, bad = [], []
    _sm = re.sub(r"(が|を)?(楽しむ|評価する|褒める|好む)?声がある一方[、で]*", lambda m: (m.group(1) or "") + (m.group(2) or "") + "声があります。一方、", r.get("summary") or "")
    _sm = re.sub(r"(声が多い|声が多く|声も多く)(あります)?[、]?一方で?[、]?", "声が多いです。一方、", _sm)
    for sn in [x.strip() for x in re.split(r"(?<=。)", _sm) if x.strip()]:
        t = re.sub(r"^(一方で?、?|ただ、?|また、?)", "", sn)
        if sn.startswith(("一方", "ただ")) or re.search(r"(意見|声)も(一部に)?(見られ|あり)", sn) and not sn.startswith(r.get("title", "\0")):
            bad.append(t)
        else:
            good.append(t)
    def _ul(items):
        out = []
        for it in items:
            # 「〜が多いです。」の長文を、読点で区切って短くする
            parts = [x for x in re.split(r"(?<=、)", it) if x]
            out.append("<li>" + "<wbr>".join(esc(x) for x in parts) + "</li>")
        return "<ul>" + "".join(out) + "</ul>"
    sm = ""
    if good:
        sm += f"<div class='rvb g'><b>👍 良い声</b>{_ul(good)}</div>"
    # 短所（気になる声）は載せない（2026-11-25 持ち主「短所コメント不要」）
    css = ("<style>.rvs{font-size:34px;line-height:1.2;margin:2px 0 2px}.rvs .stars{color:#f59e0b;letter-spacing:2px;font-size:28px}.rvs b{margin-left:8px}.rvs .mx{font-size:16px;color:var(--mut,#665d55);margin-left:4px}"
           ".rvsrc{font-size:13px;color:var(--mut,#665d55);margin:0 0 12px}"
           ".rvt{display:inline-block;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:99px;padding:3px 12px;font-size:13px;margin:0 6px 6px 0}"
           ".rvb{margin:12px 0 0;padding:12px 14px;border-radius:12px;background:var(--bg2,rgba(127,127,127,.08))}.rvb b{display:block;font-size:15px;margin-bottom:4px}"
           ".rvb ul{margin:0;padding-left:1.1em}.rvb li{font-size:15px;line-height:1.8;margin:2px 0}.rvb.g{border-left:4px solid #16a34a}.rvb.b{border-left:4px solid #f59e0b}"
           ".rvn{font-size:11px;color:var(--mut,#665d55);margin-top:10px;line-height:1.6}</style>")
    if REV1.get(slug) and not r.get("top"):   # 評価の声は1行（2026-11-25 持ち主「評価部分は一行で」）
        sm = f"<p class=rv1>{esc(REV1[slug])}</p>"
        tags = ""
        css += "<style>.rv1{margin:8px 0 0;font-size:16px;line-height:1.7;font-weight:700}</style>"
    _top = ""
    if r.get("top"):   # トップコメント（いいね数の多い順・ネタバレなし）（2026-11-25 持ち主「トップコメント載せよう」）
        _cards = "".join(f"<div class=rvc><b>「{esc(x.get('h',''))}」</b><p>{esc(x.get('b',''))}</p>" + (f"<span class=rvn2>いいね {int(x['n']):,}</span>" if x.get('n') else "") + "</div>" for x in r["top"][:3])
        _top = (f"<h3 class=rvh3>トップコメント</h3><div class=rvcs>{_cards}</div>")
        css += ("<style>.rvh3{font-size:15px;margin:14px 0 4px}.rvc{margin:8px 0;padding:10px 14px;border-radius:10px;background:var(--bg2,rgba(127,127,127,.08))}"
                ".rvc b{display:block;font-size:15px}.rvc p{margin:4px 0;font-size:15px;line-height:1.8}.rvn2{font-size:12px;color:var(--mut,#665d55)}</style>")
    _sm_show = "" if r.get("top") else sm
    return (f"{css}<h2>{'視聴者の評価と声' if r.get('summary') or r.get('top') else '視聴者の評価'}</h2><div class=vbox>{star}<div>{tags}</div>{_sm_show}{_top}"
            + (f"<p class=rvn>評価の数字は上記サイトの公開情報をもとにしています（シリーズ作品は記載のシーズンの数字）。{'声の要約は当サイトがまとめたもので、結末などのネタバレは含みません。' if r.get('summary') else ''}</p>" if not r.get("top") else "") + "</div>")


def credit_html(ch):
    """人物画像の出どころ。Wikimedia の写真は、元のページと利用条件へのリンクを付ける（利用条件の決まり・2026-11-27）。"""
    cr = esc(ch.get("credit") or "公式サイト")
    if not ch.get("license_url"):
        return cr
    return (f"<a href='{esc(ch.get('page', ''))}' rel='nofollow noopener' target=_blank>{cr}</a>"
            f"・<a href='{esc(ch['license_url'])}' rel='license nofollow noopener' target=_blank>利用条件</a>")


def cast_section(slug):
    c = CAST.get(slug) or {}
    chars = c.get("characters") or []
    if not chars:
        return ""
    # 公式の顔写真がある人物を先に並べる。写真が3人以上いる作品は、写真のある人物だけを載せる（持ち主「入れられるキャラに変更」2026-11-24）
    # 役の説明が確認できない人物は出さない（2026-11-25 持ち主「空白はなしにして」）。ただし3人未満になるときは、写真のある人物から順に足す
    _vis = [ch for ch in chars if (ch.get("role") or "").strip()]
    if len(_vis) < 3:
        _rest = sorted([ch for ch in chars if not (ch.get("role") or "").strip()], key=lambda ch: 0 if ch.get("img") else 1)
        _vis = _vis + _rest[:3 - len(_vis)]
        _vis = [ch for ch in chars if ch in _vis]
    chars = _vis
    chars = sorted(chars, key=lambda ch: 0 if ch.get("img") else 1)
    if sum(1 for ch in (c.get("characters") or []) if ch.get("img")) >= 2:   # 顔写真が2人以上あれば、写真のない人物は載せない（2026-11-27 持ち主）
        chars = [ch for ch in chars if ch.get("img")]
    cards = ""
    for ch in chars:
        act = ch.get("actor") or ""
        if ch.get("img"):
            im = f"<img src='../../{esc(ch['img'])}' alt='{esc(ch['name'])}（公式サイトの画像）' loading=lazy width=200 height=200><span class=cr2>出典：{credit_html(ch)}</span>"
        elif slug in NOPHOTO:   # 写真なしで載せる作品：役名・出演者・役の説明だけ（頭文字の丸も出さない）
            im = ""
        else:   # 公式の顔写真が無い人物は、名前の頭文字の丸アイコンでそろえる（マンガサイトと同じ・2026-11-24 持ち主「顔がないのをどうにかできない？」）
            gi = sum(ord(c_) for c_ in ch["name"]) % len(GRADS)
            g1, g2 = GRADS[gi].split(",")
            im = f"<span class=av style='--g1:{g1};--g2:{g2}'>{esc(ch['name'][:1])}</span>"
        cards += f"<div>{im}<b>{esc(ch['name'])}</b>" + (f"<small>{'声の出演' if slug_kind_anime(slug) else '出演'}：{esc(act)}</small>" if act else "") + f"<span class=rl>{esc(ch.get('role', ''))}</span></div>"
    return f"<h2>登場人物・キャスト</h2><div class=vcast>{cards}</div>"


def top_cta(lp, status_ok):
    """ページ上部のU-NEXTボタン（あらすじの上）（2026-11-25 月10万円に向けた施策：購入・登録の導線を上に）。
    表現は『31日間の無料トライアルがあります（条件は公式サイトで確認）』まで。『今だけ』『期間限定』『無料で見放題』は書かない。"""
    st = "U-NEXTで見放題の対象" if status_ok else "U-NEXTのポイント作品（別料金）"
    return ("<style>.vcta{display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;margin:12px 0 4px;padding:12px 14px;border-radius:12px;border:2px solid #111;background:var(--card,#fff)}"
            ".vcta a{display:inline-block;background:#111;color:#fff!important;font-weight:900;font-size:16px;border-radius:99px;padding:10px 22px;text-decoration:none}"
            ".vcta span{font-size:13px;line-height:1.6}</style>"
            f"<div class=vcta><a href='{lp}' rel='sponsored nofollow noopener' target=_blank>U-NEXTで見る ›</a>"
            f"<span>{st}。31日間の無料トライアルがあります（条件は公式サイトで確認）。<small>【PR】</small></span></div>")


def syn_html(t, slug=None):
    """あらすじをさらに読みやすく：1文ごとに区切り、読点ごとに改行（短い行で目で追える）。最初の1文は大きく（2026-11-25 持ち主「あらすじまだ読むのがしんどい・もっと見やすく」）"""
    sents = [x.strip() for x in re.split(r"(?<=。)", t or "") if x.strip()]
    if not sents:
        return ""
    def _lines(x):
        parts = [p for p in re.split(r"(?<=、)", x) if p]
        # 短すぎる行は前の行にくっつける（1行が8字未満にならないように）
        out = []
        for p in parts:
            if out and len(p) < 8:
                out[-1] += p
            else:
                out.append(p)
        return "<br>".join(esc(p) for p in out)
    css = ("<style>.syn{font-size:16px;line-height:2}.syn p{margin:0 0 2px}"
           ".syn p.lead{font-weight:800;font-size:17px}.syn p.lead small{display:block;font-size:12px;font-weight:700;color:var(--acc,#bf0000)}</style>")
    one = ONELINER.get(slug) if slug else None
    s3 = SYN3.get(slug) if slug else None
    if one and s3 and len(s3) >= 2:   # あらすじは3行（ひとこと＋2行）（2026-11-25 持ち主「あらすじは3行で」）
        body = (f"<p class=lead>{esc(one)}</p>"
                + "".join(f"<p>{esc(x)}</p>" for x in s3[:2]))
    elif one:   # 先頭に「ひとことで言うと」を太字で（2026-11-25 持ち主）
        body = f"<p class=lead>{esc(one)}</p>" + "".join(f"<p>{_lines(x)}</p>" for x in sents)
    else:
        body = "".join(f"<p{' class=lead' if i == 0 else ''}>{_lines(x)}</p>" for i, x in enumerate(sents))
    return f"{css}<div class=syn>{body}</div>"


def synopsis_section(slug, fallback=""):
    c = CAST.get(slug) or {}
    t = c.get("synopsis") or fallback
    return f"{syn_html(t, slug)}" if t else ""


def hero_html(name, kindlabel, badge, poster, tags, lp, credit="", grad_i=0):
    g = GRADS[grad_i % len(GRADS)].split(",")
    pv = f"<div class=pv>{poster}" + (f"<span class=cr>画像出典：{esc(credit)}</span>" if credit and poster else "") + "</div>" if poster else ""
    tg = "".join(f"<span class=badge>{esc(t)}</span>" for t in tags if t)
    return (f"<div class=vhero style='--g1:{g[0]};--g2:{g[1]}'><div class=wrap>{pv}<div><span class=kick>{esc(kindlabel)}</span><h1>{esc(name)}</h1>"
            f"<div>{badge}{tg}</div></div></div></div>")


def balanced(s):
    return all(s.count(a) == s.count(b) for a, b in (("（", "）"), ("「", "」"), ("『", "』"), ("【", "】"), ("(", ")")))


def whole_sentences(s, limit):
    """文の途中で切らずに、入るところまでの文を返す（入らなければ空）。2026-11-29 検索の説明文が途中で切れていたのを直した。"""
    out = ""
    for part in re.findall(r"[^。！？!?]*[。！？!?]+[」』）)]*", (s or "").strip()):
        if len(out) + len(part) > limit:
            break
        out += part
    out = out if balanced(out) else ""
    return out if not out or out.endswith(("。", "」", "』", "）", ")")) else out + " "


# 検索で押されていた作品は題名を変えない（2026-12-04）
VT_KEEP = ("ハイキュー", "約束のネバーランド", "蛍の嫁入り", "ホタルの嫁入り")


def vtitle(name, tail, status=""):
    """検索の題名。「作品名＋配信の答え（見放題かポイントか）」を先に置き、長い作品名のときはサイト名を付けない（2026-12-04 題名に答えを入れる）。"""
    if status == "見放題" and not name.startswith(VT_KEEP):
        t = f"{name}の配信はU-NEXTで見放題｜{tail}"
    elif status and status.startswith("ポイント") and not name.startswith(VT_KEEP):
        t = f"{name}の配信はU-NEXTのポイント作品｜{tail}"
    else:
        t = f"{name}の配信状況｜U-NEXTで見る・{tail}"
    return t + "｜やまのて動画" if len(t) <= 36 else t


def work_page(name, wid, kind, blurb, eps, lp):
    w = W[wid]
    d = f"{CK.year}年{CK.month}月{CK.day}日"
    slug = SLUG[name]
    url = f"{gh.BASE}video/w/{slug}.html"
    t = BY.get(name, {})
    title = vtitle(name, "話数・原作マンガ", kind)
    _ep = eps if len(eps) <= 30 else eps.split("（")[0]
    _ep = f"話数（{_ep}）" if _ep and len(_ep) <= 30 and balanced(_ep) else "話数"
    desc = f"{name}はU-NEXTで{'見放題の対象' if kind == '見放題' else 'ポイント作品（有料）'}です（{CK.month}/{CK.day}確認）。{_ep}、あらすじ、登場人物、原作マンガの情報をまとめました。"
    badge = "<span class='bd ok'>見放題</span>" if kind == "見放題" else "<span class='bd pt'>ポイント作品（有料）</span>"
    img = cover_img(w)
    chars = ""
    cs = []
    _chs = w.get("characters", [])
    if sum(1 for c in _chs if len(c) > 3 and c[3]) >= 2:   # 画像が2人以上あれば、画像のない人物は載せない（2026-11-27 持ち主）
        _chs = [c for c in _chs if len(c) > 3 and c[3]]
    for c in _chs:
        c = list(c) + ["", "", "", "", ""]
        n, r, v, cimg, ccr = c[:5]
        if cimg:
            im = f"<img class=cp src='{gh.BASE}{esc(cimg)}' alt='{esc(n)}（公式キャラクター画像）' loading=lazy><span class=note>出典：{esc(ccr or '公式サイト')}</span>"
        else:
            im = ""
        cs.append(f"<div class=ch>{im}<b>{esc(n)}</b>{esc(r)}</div>")
    if cs:
        chars = "<h2>登場人物</h2><div class=chars>" + "".join(cs) + "</div>"
    if kind == "見放題":
        a1 = f"{d}時点で、U-NEXTでは見放題の対象です（{eps}）。見放題の範囲・配信期間は変わることがあるので、U-NEXTの作品ページで確認してください。"
    else:
        a1 = f"{d}時点で、U-NEXTではポイント作品（有料）として配信されています（{eps}）。月額プランの見放題には含まれません。"
    vols = w.get("volumes", "")
    qa = [(f"{name}はU-NEXTで見放題？", a1),
          (f"{name}の原作マンガは何巻まで出ている？", f"当サイトの確認では「{vols}」です。最新の巻数は各電子書籍ストアで確認してください。" if vols else "各電子書籍ストアで確認してください。"),
          ("31日間の無料トライアルはある？", "U-NEXTには、新規登録の方向けに31日間の無料トライアルがあります（条件は公式サイトで確認してください）。ポイント作品・レンタル作品は、トライアル期間中も別料金がかかります。")]
    faq = "<h2>よくある質問</h2>" + "".join(f"<div class=vbox><p style='margin:0'><b>Q. {esc(q)}</b></p><p style='margin:6px 0 0'>A. {esc(a)}</p></div>" for q, a in qa)
    _ai = next((k for k, it in enumerate(ITEMS) if it[0] == name), 0)
    others = [ITEMS[(_ai + d) % len(ITEMS)] for d in (1, 2, 3, -1, -2, 4)]
    rel = PG_CSS + "<h2>ほかのアニメ</h2><div class=pg>" + "".join(
        pcard(f"{SLUG[n]}.html", n, SLUG[n], cover_img(W[_w]), _k, _e.split("（")[0][:18], j) for j, (n, _w, _k, b, _e) in enumerate(others)) + "</div>"
    _po = POSTERS.get(SLUG[name])
    if _po:
        poster = poster_tag(SLUG[name], name, "../../", 128)
        _cr = _po["credit"]
    else:
        poster = (f"<a href='../../manga/w/{wid}.html'><img src='{esc(img)}' alt='原作マンガ『{esc(w['title'])}』の表紙' loading=lazy width=128></a>" if img else "")
        _cr = ""
    hero = hero_html(name, "アニメ", badge, poster, [t_ for t_ in w.get("tags", [])[:3]], lp, _cr, _rank_anime(name))
    syn = w.get("synopsis") or w.get("hook") or blurb
    info = [("種類", "アニメ（原作：マンガ）"), ("配信状況", "見放題" if kind == "見放題" else "ポイント作品（有料）"), ("話数", eps)]
    if w.get("author"):
        info.append(("原作者", w["author"]))
    if w.get("volumes"):
        info.append(("原作の巻数", w["volumes"]))
    table = "".join(f"<tr><th>{esc(a_)}</th><td>{esc(b_)}</td></tr>" for a_, b_ in info)
    body = (f"<body><main><!--hdr-->{vheader('../', '../../')}<!--/hdr-->"
            f"<p class=prbar>PR｜このページはアフィリエイト広告（アクセストレード・U-NEXT）を利用しています。</p>"
            f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='../../index.html'>トップ</a> › <a href='../index.html'>動画</a> › {esc(name)}</nav>"
            f"{CSS}<style>.chars{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}}.chars div{{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:10px 14px}}"
            f".chars b{{display:block;color:var(--acc,#bf0000)}}.ch img.cp{{max-width:200px;max-height:240px;object-fit:contain;background:#f4f4f5;display:block;margin:0 auto 4px;border-radius:6px}}.ch .note{{display:block;text-align:center;margin-bottom:6px;font-size:11px}}</style>{HERO_CSS}{hero}"
            f"{top_cta(lp, kind == '見放題')}{syn_html(syn, SLUG[name])}"
            f"<h2>作品情報</h2><div class=vbox><table class=vtbl>{table}</table></div>"
            f"{chars}{review_section(SLUG[name])}"
            f"<h2>{esc(name)}の配信状況</h2><div class=vbox><ul><li>{esc(a1)}</li><li>月額プラン：2,189円（税込）。見放題・ポイント作品の別は、U-NEXTの作品ページで確認できます。</li></ul></div>"
            f"<h2>原作マンガを読む</h2><p>映像の前に原作を読みたい方は、<a href='../../manga/w/{wid}.html'>『{esc(w['title'])}』のマンガ紹介ページ</a>へ（あらすじ・登場人物・無料で読めるストアをまとめています）。</p>"
            f"{rel}"
            f"<p class=note style='font-size:12px'>本ページの情報は{esc(d)}時点のものです。最新の配信状況はU-NEXTサイトにてご確認ください。配信状況は{esc(d)}にU-NEXTの公式サービスサイトで確認しました。紹介は当サイトの言葉でまとめたものです。内容と価格は変わることがあるため、申し込む前に公式サイトで確認してください。</p>"
            f"{vnav('../')}{gh.footer('../../')}</main></body></html>")
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "url": url, "inLanguage": "ja", "dateModified": D["checked_at"],
          "author": {"@type": "Person", "name": "やまのて管理人", "url": gh.BASE + "about.html"},
          "publisher": {"@type": "Organization", "name": "やまのて", "logo": {"@type": "ImageObject", "url": gh.BASE + "img/brand/logo_400.png"}}}
    ld["datePublished"] = VIDEO_ADDED.get(SLUG[name], "2026-11-23")
    ld["about"] = {"@type": "TVSeries", "name": name}
    if POSTERS.get(SLUG[name]): ld["image"] = [pu(POSTERS[SLUG[name]], gh.BASE)]
    fq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "トップ", "item": gh.BASE}, {"@type": "ListItem", "position": 2, "name": "動画", "item": gh.BASE + "video/index.html"},
        {"@type": "ListItem", "position": 3, "name": name, "item": url}]}
    head = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)}</title>"
            f"<meta name=description content='{esc(desc)}'><link rel=canonical href='{url}'>"
            f"<meta property=og:type content=article><meta property=og:title content=\"{esc(title)}\"><meta property=og:description content=\"{esc(desc)}\"><meta property=og:url content='{url}'>"
            f"<meta property=og:image content='{pu(POSTERS[SLUG[name]], gh.BASE) if POSTERS.get(SLUG[name]) else gh.BASE + 'img/brand/x_header.png'}'><meta name=twitter:card content=summary_large_image>"
            f"{gh.STATIC_CSS}{gh.jsonld(ld)}{gh.jsonld(bc)}</head>")
    out = HERE / "site" / "video" / "w"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{slug}.html").write_text(head + body, encoding="utf-8")


LP_KOREA = "https://h.accesstrade.net/sp/cc?rk=0100kz6g00p32l"     # 韓流ドラマ専用LP（ID978712）
LP_WEST = "https://h.accesstrade.net/sp/cc?rk=0100l48100p32l"      # 海外ドラマ訴求専用LP（ID985249）
SKIP = ("みなと商事", "千葉くん", "妻を引退", "余命10年", "ソードアート", "きのう何食べた", "力の強い女", "FBI：特別捜査班")   # 放送局が確認できない／あらすじが確認できない作品は載せない
REL = {"SPY×FAMILY": ("spy-family", "20206940"), "ハイキュー": ("haikyu", "koboa07e80a4008139bebd5748703259b8b3"), "ブルーロック": ("blue-lock", "ebj495291"),
       "キングダム": ("kingdom", "kobodcf484ebabcb385ca9f45621f968b76b"), "ザ・ファブル": ("the-fable", "2509724")}


# 人気順（2026-11-24 持ち主「人気作を優先して掲載」）。一覧・トップ・関連の並びはこの順
POP = ["鬼滅の刃", "君の名は", "すずめの戸締まり", "天気の子", "呪術廻戦", "トップガン", "SPY×FAMILY", "怪盗グルー", "ワイルド・スピード", "進撃の巨人", "キングダム2", "ハイキュー",
       "ブルーロック", "ミッション：インポッシブル", "ハリー・ポッター", "るろうに剣心", "鋼の錬金術師", "ザ・ファブル", "ジョン・ウィック", "ユーフォニアム", "聲の形",
       "財閥家の末息子", "太陽の末裔", "ドクターX", "きのう何食べた", "力の強い女", "女神降臨", "赤い袖先", "ウォーキング・デッド", "FBI", "名探偵モンク", "CSI", "S.W.A.T.",
       "ジ・オファー", "イエロージャケッツ", "南くんが恋人", "瑞草洞", "ソンジェ"]


def _rank(name):
    for i, k in enumerate(POP):
        if k in name:
            return i
    return 999


def _sid(u):
    import re as _re
    m = _re.search(r"SID(\d+)", u or "")
    return m.group(1) if m else ""


GATE_FROM = "2026-11-27"   # この日以降に足す作品は、全部そろってから載せる（2026-11-27 持ち主「薄い情報はダメ」）


_np = HERE / "data" / "video_nophoto_ok.json"
NOPHOTO = set(json.loads(_np.read_text(encoding="utf-8"))) if _np.exists() else set()   # 人物の写真なしで載せてよいと持ち主が決めた作品（2026-11-27・韓国ドラマ3作品）


def complete(slug):
    """公式の縦長ポスター・人物の顔の画像2枚以上（2026-12-01 持ち主「動画は二人分で」）・視聴者の声（要約と3件）がそろっているか。"""
    chars = (CAST.get(slug) or {}).get("characters") or []
    r = REVIEWS.get(slug) or {}
    pics = sum(1 for c in chars if (c.get("name") if slug in NOPHOTO else c.get("img")))
    return slug in POSTERS and pics >= 2 and bool(r.get("summary")) and len(r.get("top") or []) >= 3


def load_extra():
    out = []
    for key, kinds in (("dramas", "ドラマ"), ("movies", "映画"), ("anime_tv", "アニメ")):
        f = HERE / "data" / f"unext_{key}.json"
        if not f.exists():
            continue
        for x in json.loads(f.read_text(encoding="utf-8")):
            if any(k in x["title"] for k in SKIP) or x.get("status") not in ("見放題", "ポイント") or not _sid(x.get("title_url")):
                continue
            x = dict(x)
            x["cat"] = kinds
            x["slug"] = ({"ドラマ": "d-", "映画": "m-", "アニメ": "a-"}[kinds]) + _sid(x["title_url"])
            t = x["title"].replace("（2012）", "").replace("\u3000", " ")
            t = re.split(r"[ 　]*[～〜]", t)[0].strip()
            if len(t) > 28 and " " in t and not t.startswith("Thunderbolt Fantasy"):   # 英語の題名が途中で切れるため
                t = t.split(" ")[0]
            x["name"] = t
            x["added"] = VIDEO_ADDED.get(x["slug"], "2026-11-23")
            if x["added"] >= GATE_FROM and not complete(x["slug"]):   # そろうまでは、一覧にもページにも出さない
                (HERE / "site" / "video" / "w" / f"{x['slug']}.html").unlink(missing_ok=True)
                continue
            k = x["kind"]
            x["lp"] = LP_KOREA if k == "韓国ドラマ" else LP_WEST if k == "海外ドラマ" else LP_MOVIE if k in ("邦画", "洋画") else LP_ANIME if k in ("アニメ映画", "テレビアニメ") else LP_GENERAL
            out.append(x)
    _p = [x for x in out if x["slug"] in POSTERS]   # 画像のある作品を先に。並びは「足した順」と「人気順」を交互（2026-11-24 持ち主）
    out = interleave(_p) + interleave([x for x in out if x["slug"] not in POSTERS])
    return out


try:
    VIDEO_ADDED = json.loads((HERE / "data" / "video_added.json").read_text(encoding="utf-8"))   # 作品を足した日（削除はしない・足した作品をトップに出す）
except Exception:
    VIDEO_ADDED = {}


def _score(slug):
    try:
        return float(((REVIEWS.get(slug) or {}).get("rating") or {}).get("score") or 0)
    except (TypeError, ValueError):
        return 0.0


def _good(slug):
    """視聴者の評価が4.0以上（2026-11-24 持ち主「レビュー4.0以上を最優先・いいのを載せたい」）"""
    return 1 if _score(slug) >= 4.0 else 0


def interleave(xs):
    """表示順：『足した順（新しい順）』と『人気順』を交互に並べる（2026-11-24 持ち主「追加した順と人気順の交互でいい」）。重複は飛ばす。"""
    a = sorted(xs, key=lambda x: (x.get("added", ""), _good(x["slug"]), _score(x["slug"]), -_rank(x["name"])), reverse=True)
    b = sorted(xs, key=lambda x: (_rank(x["name"]), -_score(x["slug"])))
    out, seen = [], set()
    for i in range(max(len(a), len(b))):
        for lst in (a, b):
            if i < len(lst) and lst[i]["slug"] not in seen:
                seen.add(lst[i]["slug"]); out.append(lst[i])
    return out


LOW_SCORE = 3.5   # 評価がこの値以下の作品は、トップ・動画トップの段には出さず、一覧ページにだけ残す（2026-11-24 持ち主「トップに出てこないように、一覧に引っ込めとく」）


def _show_top(slug):
    sc = _score(slug)
    return sc == 0 or sc > LOW_SCORE


def _by_release():
    """表示順：毎月1日〜14日は人気順、15日〜末は公開順（新しい年が先）（2026-11-24 持ち主「前半は人気順、後半2週は公開順」）"""
    import datetime as _d
    return _d.date.today().day >= 15


def _yr(x):
    try:
        return int(str(x.get("year") or 0)[:4])
    except ValueError:
        return 0


def x_badge(x):
    return "<span class='bd ok'>見放題</span>" if x["status"] == "見放題" else "<span class='bd pt'>ポイント作品（有料）</span>"


def x_meta(x):
    bits = [x["kind"]]
    if x.get("year"):
        bits.append(f"{x['year']}年")
    if x.get("runtime") and "未確認" not in x["runtime"]:
        bits.append(x["runtime"])
    if x.get("seasons"):
        bits.append(x["seasons"])
    return "・".join(bits)


def poster_tag(slug, name, up="", w=86):
    po = POSTERS.get(slug)
    if not po:
        return ""
    return (f"<img src='{esc(pu(po, up))}' alt='{esc(name)}{alt_of(po)}' loading=lazy width={w} style='aspect-ratio:{po['w']}/{po['h']};object-fit:cover;height:auto'>")


def x_card(x):
    po = poster_tag(x["slug"], x["name"], "../", 86)
    cv = f"<a class=cv href='w/{x['slug']}.html'>{po}</a>" if po else ""
    return (f"<div class=vc>{cv}<div class=vb><h3><a href='w/{x['slug']}.html'>{esc(x['name'])}</a> {x_badge(x)}</h3><p>{esc(x['summary'])}</p>"
            f"<p class=ep>{esc(x_meta(x))}</p><p class=lk><a class=vbtn href='w/{x['slug']}.html'>作品の紹介を見る ›</a></p></div></div>")


def x_page(x, allx):
    d = f"{CK.year}年{CK.month}月{CK.day}日"
    name = x["name"]
    url = f"{gh.BASE}video/w/{x['slug']}.html"
    title = vtitle(name, "あらすじ・キャスト", x["status"])
    _syn = ((CAST.get(x["slug"]) or {}).get("synopsis") or x["summary"])
    _head = f"{name}はU-NEXTで{'見放題の対象' if x['status'] == '見放題' else 'ポイント作品（有料）'}です（{CK.month}/{CK.day}確認）。"
    _facts = f"{x['year']}年の{x['cat']}。" if x.get("year") else ""
    _len = x.get("seasons") or (x.get("runtime") if "未確認" not in (x.get("runtime") or "") else "") or ""
    if _facts and _len and len(_len) <= 24 and balanced(_len):
        _facts = f"{x['year']}年の{x['cat']}（{_len}）。"
    _tail = "あらすじ・登場人物・キャスト・みんなの評価をまとめました。"
    _room = 120 - len(_head) - len(_facts) - len(_tail)
    desc = _head + _facts + whole_sentences(_syn, max(_room, 0)) + _tail
    rel_m = next(((s, w) for k, (s, w) in REL.items() if k in name), None)
    orig = x.get("original") or ""
    rows = [("種類", x["kind"]), ("配信状況", "見放題" if x["status"] == "見放題" else "ポイント作品（有料）")]
    if x.get("year"):
        rows.append(("公開・放送", f"{x['year']}年"))
    if x.get("runtime") and "未確認" not in x["runtime"]:
        rows.append(("上映時間", x["runtime"]))
    if x.get("seasons"):
        rows.append(("話数", x["seasons"]))
    if orig and "未確認" not in orig:
        rows.append(("原作", orig))
    table = "".join(f"<tr><th>{esc(a)}</th><td>{esc(b)}</td></tr>" for a, b in rows)
    if x["status"] == "見放題":
        a1 = f"{d}時点で、U-NEXTでは見放題の対象です。配信期間は変わることがあるので、U-NEXTの作品ページで確認してください。"
    else:
        a1 = f"{d}時点で、U-NEXTではポイント作品（有料）として配信されています。月額プランの見放題には含まれません。"
    qa = [(f"{name}はU-NEXTで見放題？", a1),
          ("31日間の無料トライアルはある？", "U-NEXTには、新規登録の方向けに31日間の無料トライアルがあります（条件は公式サイトで確認してください）。ポイント作品・レンタル作品は、トライアル期間中も別料金がかかります。")]
    faq = "<h2>よくある質問</h2>" + "".join(f"<div class=vbox><p style='margin:0'><b>Q. {esc(q)}</b></p><p style='margin:6px 0 0'>A. {esc(a)}</p></div>" for q, a in qa)
    # 関連作品：同じ種類（ドラマ／映画）の中で、並びの前後をぐるっと回して6作品（どの作品ページも、同じ数だけ内部リンクを受ける）
    _cat = [y for y in allx if y["cat"] == x["cat"]]
    _i = next((k for k, y in enumerate(_cat) if y["slug"] == x["slug"]), 0)
    same = [_cat[(_i + d) % len(_cat)] for d in (1, 2, 3, -1, -2, 4) if len(_cat) > 6][:6] or [y for y in _cat if y["slug"] != x["slug"]][:6]
    rel = (PG_CSS + "<h2>あわせて見たい作品</h2><div class='pg" + "" + "'>" + "".join(pcard(f"{y['slug']}.html", y["name"], y["slug"], None, y["status"], x_meta(y), j, x["cat"] == "ドラマ") for j, y in enumerate(same)) + "</div>") if same else ""
    mg = ""
    if rel_m:
        slug, wid = rel_m
        mg = (f"<h2>原作マンガ・アニメ</h2><p>この作品の原作マンガは<a href='../../manga/w/{wid}.html'>マンガ紹介ページ</a>、アニメは<a href='{slug}.html'>アニメの配信状況</a>で紹介しています。</p>")
    cat_url = {"ドラマ": "../drama.html", "アニメ": "../anime.html"}.get(x["cat"], "../movie.html")
    po = POSTERS.get(x["slug"])
    poster = poster_tag(x["slug"], name, "../../", 128) if po else ""
    buy = (po or {}).get("buy")   # お店の商品画像を使う作品：画像はその商品ページへのリンクにする（楽天の決まり）
    if buy and poster:
        poster = f"<a href='{esc(buy)}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(name)}のDVDを楽天ブックスで見る'>{poster}</a>"
    ads = "アクセストレード・U-NEXT・楽天" if buy else "アクセストレード・U-NEXT"
    gi = _rank(name) if _rank(name) < 999 else 3
    hero = hero_html(name, x["kind"], x_badge(x), poster, [f"{x['year']}年" if x.get("year") else "", x.get("seasons") or "", x.get("runtime") if x.get("runtime") and "未確認" not in x["runtime"] else ""], x["lp"], po["credit"] if po else "", gi)
    staff = (CAST.get(x["slug"]) or {}).get("staff") or ""
    if staff:
        table = f"<tr><th>スタッフ</th><td>{esc(staff)}</td></tr>" + table
    table = table.replace("<tr><th>", "<tr><th>")
    body = (f"<body><main><!--hdr-->{vheader('../', '../../')}<!--/hdr-->"
            f"<p class=prbar>PR｜このページはアフィリエイト広告（{ads}）を利用しています。</p>"
            f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='../../index.html'>トップ</a> › <a href='../index.html'>動画</a> › <a href='{cat_url}'>{x['cat']}</a> › {esc(name)}</nav>"
            f"{CSS}{HERO_CSS}{hero}"
            f"{top_cta(x['lp'], x['status'] == '見放題')}{synopsis_section(x['slug'], x['summary'])}"
            f"<h2>作品情報</h2><div class=vbox><table class=vtbl>{table}</table></div>"
            f"{cast_section(x['slug'])}{review_section(x['slug'])}"
            f"<h2>{esc(name)}の配信状況</h2><div class=vbox><ul><li>{esc(a1)}</li><li>月額プラン：2,189円（税込）。見放題・ポイント作品の別は、U-NEXTの作品ページで確認できます。</li></ul></div>"
            f"{mg}{rel}"
            f"<p class=note style='font-size:12px'>本ページの情報は{esc(d)}時点のものです。最新の配信状況はU-NEXTサイトにてご確認ください。配信状況は{esc(d)}にU-NEXTの公式サービスサイトで確認しました。あらすじ・紹介は当サイトの言葉でまとめたものです。内容と価格は変わることがあるため、申し込む前に公式サイトで確認してください。</p>"
            f"{vnav('../')}{gh.footer('../../')}</main></body></html>")
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "url": url, "inLanguage": "ja", "dateModified": D["checked_at"],
          "author": {"@type": "Person", "name": "やまのて管理人", "url": gh.BASE + "about.html"},
          "publisher": {"@type": "Organization", "name": "やまのて", "logo": {"@type": "ImageObject", "url": gh.BASE + "img/brand/logo_400.png"}}}
    ld["datePublished"] = VIDEO_ADDED.get(x["slug"], "2026-11-23")
    ld["about"] = {"@type": "Movie" if x["cat"] == "映画" else "TVSeries", "name": name}
    if POSTERS.get(x["slug"]): ld["image"] = [pu(POSTERS[x["slug"]], gh.BASE)]
    fq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "トップ", "item": gh.BASE}, {"@type": "ListItem", "position": 2, "name": "動画", "item": gh.BASE + "video/index.html"},
        {"@type": "ListItem", "position": 3, "name": x["cat"], "item": gh.BASE + {"ドラマ": "video/drama.html", "アニメ": "video/anime.html"}.get(x["cat"], "video/movie.html")},
        {"@type": "ListItem", "position": 4, "name": name, "item": url}]}
    head = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)}</title>"
            f"<meta name=description content='{esc(desc)}'><link rel=canonical href='{url}'>"
            f"<meta property=og:type content=article><meta property=og:title content=\"{esc(title)}\"><meta property=og:description content=\"{esc(desc)}\"><meta property=og:url content='{url}'>"
            f"<meta property=og:image content='{pu(POSTERS[x['slug']], gh.BASE) if POSTERS.get(x['slug']) else gh.BASE + 'img/brand/x_header.png'}'><meta name=twitter:card content=summary_large_image>"
            f"{gh.STATIC_CSS}{gh.jsonld(ld)}{gh.jsonld(bc)}</head>")
    (HERE / "site" / "video" / "w" / f"{x['slug']}.html").write_text(head + body, encoding="utf-8")


def x_list_page(cat, allx):
    d = f"{CK.year}年{CK.month}月{CK.day}日"
    items = [x for x in allx if x["cat"] == cat]
    file = "drama.html" if cat == "ドラマ" else "movie.html"
    url = f"{gh.BASE}video/{file}"
    title = f"U-NEXTで配信中の{cat}{len(items)}作品｜見放題かポイント作品かを紹介｜やまのて動画"
    desc = f"【{CK.month}/{CK.day}確認】U-NEXTで配信されている{cat}{len(items)}作品を、種類別に紹介。見放題かポイント作品か、公開年、話数・上映時間、あらすじ、登場人物・キャストを作品ごとにまとめています。"
    if cat == "ドラマ":   # 「U-NEXT ドラマ一覧」で表示されるのに押されない（2026-12-06）
        nm = sum(1 for x in items if x["status"] == "見放題")
        part = "すべて見放題" if nm == len(items) else f"見放題{nm}作品"
        count = f"{len(items)}作品はすべて見放題" if nm == len(items) else f"見放題{nm}作品・ポイント作品{len(items) - nm}作品"
        title = f"U-NEXTのドラマ一覧{len(items)}作品｜{part}【あらすじ・キャスト】｜やまのて動画"
        desc = f"【{CK.month}/{CK.day}確認】U-NEXTで見られるドラマの一覧。{count}。海外・国内などの種類別に、公開年・話数・あらすじ・キャストを作品ごとにまとめています。"
    secs = ""
    kinds = []
    for x in items:
        if x["kind"] not in kinds:
            kinds.append(x["kind"])
    for k in kinds:
        secs += f"<h2 class=vsec>{esc(k)}<small>{sum(1 for x in items if x['kind'] == k)}作品</small></h2><div class=pg>{''.join(pcard('w/' + x['slug'] + '.html', x['name'], x['slug'], None, x['status'], x_meta(x), i, False) for i, x in enumerate(items) if x['kind'] == k)}</div>"
    body = (f"<body><main><!--hdr-->{vheader('', '../')}<!--/hdr-->"
            f"<p class=prbar>PR｜このページはアフィリエイト広告（アクセストレード・U-NEXT）を利用しています。</p>"
            f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='../index.html'>トップ</a> › <a href='index.html'>動画</a> › {cat}</nav>"
            f"{CSS}{PG_CSS}<h1 style='font-size:20px;margin:10px 0 6px'>{cat}一覧</h1>"
            f"{secs}"
            f"<p class=note style='font-size:12px'>本ページの情報は{esc(d)}時点のものです。最新の配信状況はU-NEXTサイトにてご確認ください。配信状況は{esc(d)}にU-NEXTの公式サービスサイトで確認しました。配信は入れ替わるため、申し込む前に公式サイトで確認してください。</p>"
            f"{vnav('')}{gh.footer('../')}</main></body></html>")
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url, "description": desc, "inLanguage": "ja", "dateModified": D["checked_at"],
          "isPartOf": {"@type": "WebSite", "name": "やまのて", "url": gh.BASE}}
    il = {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i, "name": x["name"], "url": f"{gh.BASE}video/w/{x['slug']}.html"} for i, x in enumerate(items, 1)]}
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "トップ", "item": gh.BASE}, {"@type": "ListItem", "position": 2, "name": "動画", "item": gh.BASE + "video/index.html"},
        {"@type": "ListItem", "position": 3, "name": cat, "item": url}]}
    head = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)}</title>"
            f"<meta name=description content='{esc(desc)}'><link rel=canonical href='{url}'>"
            f"<meta property=og:type content=website><meta property=og:title content=\"{esc(title)}\"><meta property=og:description content=\"{esc(desc)}\"><meta property=og:url content='{url}'>"
            f"<meta property=og:image content='{gh.BASE}img/brand/x_header.png'><meta name=twitter:card content=summary_large_image>"
            f"{gh.STATIC_CSS}{gh.jsonld(ld)}{gh.jsonld(il)}{gh.jsonld(bc)}</head>")
    (HERE / "site" / "video" / file).write_text(head + body, encoding="utf-8")


VMORE_CSS = ("<style id=vmorecss>.vhead{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:22px 0 6px}.vhead .vsec{margin:0;min-width:0}"
             ".vmore{flex:none;white-space:nowrap;font-size:13px;font-weight:900;text-decoration:none;color:#4338ca!important;border:1.5px solid #6366f1;border-radius:99px;padding:6px 12px;background:var(--card,#fff)}</style>")


def sec_head(sid, title, small, file, cat):
    """項目の題名の右横に「一覧を見る」（2026-11-27 持ち主）。"""
    return (f"<div class=vhead><h2 class=vsec id={sid}>{title}<small>{small}</small></h2>"
            f"<a class=vmore href='{file}' aria-label='{cat}の一覧を見る'>一覧を見る ›</a></div>")


def gen_extra_section(key, label, items):
    return ""


def extra_hub():
    allx = load_extra()
    out = ""
    for cat, file, ic in (("ドラマ", "drama.html", "📺"), ("映画", "movie.html", "🎬")):   # ランキングの下はアニメ→ドラマ→映画（2026-11-26 持ち主）
        xs = interleave([x for x in allx if x["cat"] == cat])
        xt = [x for x in xs if _show_top(x["slug"])]   # 評価が低い作品は一覧ページにだけ残す
        if xs:
            out += (sec_head('movie' if cat == '映画' else 'drama', f"{ic} {cat}", f"全{len(xs)}作品", file, cat)
                    + f"<div class=pg>{''.join(pcard('w/' + x['slug'] + '.html', x['name'], x['slug'], None, x['status'], x_meta(x), i, False) for i, x in enumerate(xt[:8]))}</div>")
    return out


TOP_PICKS = [("keihi", "ドラマ"), ("d-0094033", "ドラマ"), ("d-0103424", "ドラマ"), ("d-0028118", "ドラマ"),
             ("m-0125020", "映画"), ("m-0075359", "映画"), ("m-0159138", "映画"), ("m-0029295", "映画")]
TOP_CSS = ("<style id=vtopcss>.vt .tp .pst{position:absolute;right:6px;top:6px;z-index:2;font-size:11px;font-weight:900;border-radius:99px;padding:2px 8px;background:rgba(17,24,39,.82);color:#fbbf24}.vt{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:8px 0 10px}"
           ".vt a.tv{display:flex;flex-direction:column;text-decoration:none;color:var(--fg);background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;overflow:hidden}"
           ".vt .tp{position:relative;aspect-ratio:4/3;display:flex;flex-direction:column;gap:2px;align-items:center;justify-content:center;text-align:center;color:#fff;font-weight:900;font-size:15px;line-height:1.35;padding:10px;background-size:cover;background-position:center}"
           ".vt .tp i{font-style:normal;font-size:26px;line-height:1}.vt .tp b{font-size:13px;text-shadow:0 2px 6px rgba(0,0,0,.55)}.vt .tp img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}"
           ".vt .tk{position:absolute;left:6px;top:6px;font-size:10px;font-weight:900;background:#111;color:#fff;border-radius:99px;padding:2px 8px;z-index:1}"
           ".vt .tn{font-size:12px;font-weight:800;padding:6px 8px 8px;line-height:1.35}.vt .tn .tt{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.7em}.vt .tn .ts{display:block;font-size:13px;white-space:nowrap}.vt .tn small{display:block;font-weight:600;color:var(--mut,#665d55);font-size:11px}"
           "@media(max-width:700px){.vt{grid-template-columns:repeat(2,1fr)}}</style>")
GRADS = ["#1d4ed8,#38bdf8", "#be123c,#fb7185", "#0f766e,#14b8a6", "#7c3aed,#f472b6", "#b45309,#f59e0b", "#111827,#6366f1", "#15803d,#84cc16", "#9a3412,#fb923c"]


def top_block():
    ex = load_extra()
    allx = {x["slug"]: x for x in ex}
    def _win(cat):   # トップは「足したばかりの作品」を新しい順に4本ずつ（同じ日に足したものは人気順）。作品は削除せず、一覧に残る（持ち主 2026-11-24）
        pool = [x for x in ex if x["cat"] == cat and x["slug"] in POSTERS]
        return [(x["slug"], cat) for x in interleave([x for x in pool if _show_top(x["slug"])])[:4]]
    picks = _win("ドラマ") + _win("映画")
    cards = ""
    for i, (slug, cat) in enumerate(picks):
        if slug == "keihi":
            name, wid = NHK[0], NHK[1]
            href, kind = "video/w/keihi.html", "ドラマ"
            sub = "NHKドラマ・ポイント作品"
        else:
            x = allx.get(slug)
            if not x:
                continue
            name, href = x["name"], f"video/w/{slug}.html"
            wid = next((w for k, (sl, w) in REL.items() if k in name), None)
            sub = f"{x['kind']}・{'見放題' if x['status'] == '見放題' else 'ポイント作品'}"
        img = cover_img(W[wid]) if wid and wid in W else ""
        po = POSTERS.get(slug)
        short = name if len(name) <= 22 else name[:21] + "…"
        _rt = ((REVIEWS.get(slug) or {}).get("rating") or {}).get("score")
        _st = f"<span class=pst>★{float(_rt):g}</span>" if _rt else ""
        _stn = (f"<span class=ts><b style='color:#d97706'>★{float(_rt):.1f}</b><small style='display:inline;font-weight:700'>（{int(((REVIEWS.get(slug) or {}).get('rating') or {}).get('count') or 0):,}件）</small></span>") if _rt else ""
        if po:
            tp = (f"<div class=tp style='background:#222'><span class=tk>{cat}</span><img src='{esc(po['img'])}' alt='{esc(short)}（公式サイトの画像）' loading=lazy style='object-position:center 25%'></div>")
        elif img:
            tp = f"<div class=tp style='background:#222'><span class=tk>{cat}</span><img src='{esc(img)}' alt='原作マンガ『{esc(W[wid]['title'])}』の表紙' loading=lazy></div>"
        else:
            tp = f"<div class=tp style='background-image:linear-gradient(145deg,{GRADS[i % len(GRADS)]})'><span class=tk>{cat}</span><i>{'📺' if cat == 'ドラマ' else '🎬'}</i><b>{esc(short)}</b></div>"
        cards += f"<a class=tv href='{href}'>{tp}<div class=tn><span class=tt>{esc(name)}</span>{_stn}<small>{esc(sub)}</small></div></a>"
    return ("<!--hubv-->" + TOP_CSS + "<div class=hsec id=video style='margin-top:28px'><h2>🎬 動画（ドラマ・映画）</h2>"
            "<p class=note style='margin:0 0 6px'>U-NEXTで配信中のドラマ・映画を、見放題かポイント作品かの別つきで紹介。</p>"
            f"<div class=vt>{cards}</div>"
            "<p style='margin:4px 0 0'><a href='video/index.html'>動画のトップ</a>　<a href='video/drama.html'>ドラマ一覧</a>　<a href='video/movie.html'>映画一覧</a></p>"
            f"<p class=note style='font-size:11px;margin:4px 0 0'>PR｜アフィリエイト広告（U-NEXT）を利用しています。情報は{CK.year}年{CK.month}月{CK.day}日時点です。最新の配信状況はU-NEXTサイトにてご確認ください。</p></div><!--/hubv-->")


def insert_top():
    import re as _re
    blk = "<!--hubv--><!--/hubv-->"   # 2026-11-25 持ち主「トップの動画の段は非表示（物販トップを軽く）」。top_block() は残してある
    (HERE / "site" / "bot" / "hub" / "hubv.html").write_text(blk, encoding="utf-8")
    f = HERE / "site" / "index.html"
    t = f.read_text(encoding="utf-8")
    t = _re.sub(r"<!--hubv-->.*?<!--/hubv-->", "", t, flags=_re.S)   # 動画の段は、比較記事の段のすぐ下に置く（2026-11-24 持ち主「比較記事を動画の上に」）
    if "<!--/hubart-->" in t:
        t = t.replace("<!--/hubart-->", "<!--/hubart-->" + blk, 1)
    else:
        t = t.replace("<!--hubm-->", blk + "<!--hubm-->", 1)
    f.write_text(t, encoding="utf-8")


MANGA_ORIGIN = {"m-0075359", "m-0044717", "m-0002936", "m-0042855", "d-0094033", "d-0062254", "d-0124993", "m-0125020", "m-0159138", "m-0157267", "m-0078792", "m-0205789", "m-0201307"}


SHORT_H1 = {"movie.html": "映画一覧", "drama.html": "ドラマ一覧", "anime.html": "アニメ一覧", "theme/mihoudai.html": "見放題の作品", "theme/manga-origin.html": "原作がマンガの作品"}


def _gen_page(rel, depth, title, desc, h1, intro, secs_html, extra_ld=None, crumbs=()):
    """マンガサイトのような一覧・特集ページの共通部分。rel＝video/からの相対パス。depth＝video/からの深さ。"""
    d = f"{CK.year}年{CK.month}月{CK.day}日"
    vup = "../" * depth
    rup = "../" * (depth + 1)
    _head = (f"<div class=vh><h1>{esc(h1)}</h1><p>{esc(intro)}</p></div>" if rel == "faq.html" else f"<h1 style='font-size:20px;margin:10px 0 6px'>{esc(SHORT_H1.get(rel, h1))}</h1>")
    url = f"{gh.BASE}video/{rel}"
    bcl = [{"@type": "ListItem", "position": 1, "name": "トップ", "item": gh.BASE}, {"@type": "ListItem", "position": 2, "name": "やまのて動画", "item": gh.BASE + "video/index.html"}]
    for i, (nm, u) in enumerate(crumbs, 3):
        bcl.append({"@type": "ListItem", "position": i, "name": nm, "item": u})
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": bcl}
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url, "description": desc, "inLanguage": "ja", "dateModified": D["checked_at"],
          "isPartOf": {"@type": "WebSite", "name": "やまのて", "url": gh.BASE}}
    head = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)}</title>"
            f"<meta name=description content='{esc(desc)}'><link rel=canonical href='{url}'>"
            f"<meta property=og:type content=website><meta property=og:title content=\"{esc(title)}\"><meta property=og:description content=\"{esc(desc)}\"><meta property=og:url content='{url}'>"
            f"<meta property=og:image content='{gh.BASE}img/brand/x_header.png'><meta name=twitter:card content=summary_large_image>"
            f"{gh.STATIC_CSS}{gh.jsonld(ld)}{gh.jsonld(bc)}{extra_ld or ''}</head>")
    crumb_html = "".join(f" › {esc(n)}" for n, _u in crumbs)
    body = (f"<body><main><!--hdr-->{vheader(vup, rup)}<!--/hdr-->"
            f"<p class=prbar>PR｜このページはアフィリエイト広告（アクセストレード・U-NEXT）を利用しています。</p>"
            f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='{rup}index.html'>トップ</a> › <a href='{vup}index.html'>やまのて動画</a>{crumb_html}</nav>"
            f"{CSS}{PG_CSS}{_head}{secs_html}"
            f"<p class=note style='font-size:12px'>本ページの情報は{esc(d)}時点のものです。最新の配信状況はU-NEXTサイトにてご確認ください。配信状況は{esc(d)}にU-NEXTの公式サービスサイトで確認しました。配信は入れ替わるため、申し込む前に公式サイトで確認してください。</p>"
            f"{vnav(vup)}{gh.footer(rup)}</main></body></html>")
    out = HERE / "site" / "video" / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(head + body, encoding="utf-8")


def _anime_cards(href_pre):
    return "".join(pcard(f"{href_pre}w/{SLUG[n]}.html", n, SLUG[n], cover_img(W[wid]), k, e.split("（")[0][:18], i) for i, (n, wid, k, b_, e) in enumerate(ITEMS))


def anime_new(allx):
    """あとから足したアニメ（新作）。足した日と公開の年が新しい順（2026-11-27 持ち主「新作を中心に」）。"""
    return sorted([x for x in allx if x["cat"] == "アニメ"], key=lambda x: (x.get("added", ""), x.get("year", ""), _score(x["slug"])), reverse=True)


def _x_cards(xs, href_pre, land=False):
    return "".join(pcard(f"{href_pre}w/{x['slug']}.html", x["name"], x["slug"], None, x["status"], x_meta(x), i, land) for i, x in enumerate(xs))


def build_extra_pages():
    allx = load_extra()
    # アニメ一覧（新作を先に、そのあと原作マンガのある作品）
    _an = anime_new(allx)
    _n = len(ITEMS) + len(_an)
    _gen_page("anime.html", 0, f"アニメ{_n}作品をU-NEXTで見る｜新作と原作マンガのあるアニメの配信状況｜やまのて動画",
              f"【{CK.month}/{CK.day}確認】新作アニメと、SPY×FAMILY・ハイキュー!!・キングダムなど原作マンガのあるアニメ、あわせて{_n}作品を、U-NEXTの配信状況（見放題かポイント作品か）つきで紹介。",
              "アニメ（新作と原作マンガのある作品）", "新しく追加した作品が先です。画像は各作品の公式サイトなどの画像です。原作マンガのある作品は、作品ページから原作マンガのページにも行けます。",
              f"<h2 class=vsec>✨ アニメ<small>{_n}作品</small></h2><div class=pg>{_x_cards(_an, '')}{_anime_cards('')}</div>", crumbs=(("アニメ", gh.BASE + "video/anime.html"),))
    # 見放題
    ok = [x for x in allx if x["status"] == "見放題"]
    mv = [x for x in ok if x["cat"] == "映画"]; dr = [x for x in ok if x["cat"] == "ドラマ"]
    an = [i for i in ITEMS if i[2] == "見放題"]
    secs = (f"<h2 class=vsec>🎬 映画<small>{len(mv)}作品</small></h2><div class=pg>{_x_cards(mv, '../')}</div>"
            f"<h2 class=vsec>📺 ドラマ<small>{len(dr)}作品</small></h2><div class=pg>{_x_cards(dr, '../')}</div>"
            f"<h2 class=vsec>✨ アニメ<small>{len(an)}作品</small></h2><div class=pg>"
            + "".join(pcard(f"../w/{SLUG[n]}.html", n, SLUG[n], cover_img(W[wid]), k, e.split("（")[0][:18], i) for i, (n, wid, k, b_, e) in enumerate(ITEMS) if k == "見放題") + "</div>"
            "<p class=note>ポイント作品（有料）は、見放題には含まれません。各作品ページで、見放題かポイント作品かを確認できます。</p>")
    _gen_page("theme/mihoudai.html", 1, f"U-NEXTで見放題のドラマ・映画・アニメ{len(mv) + len(dr) + len(an)}作品｜やまのて動画",
              f"【{CK.month}/{CK.day}確認】U-NEXTで「見放題」と確認できたドラマ・映画・アニメを一覧に。月額プランの見放題の範囲かどうかを、作品ごとにまとめました。人気作から順に。",
              f"U-NEXTで見放題の作品（{len(mv) + len(dr) + len(an)}作品）", "月額プランの見放題として配信されていると確認できた作品です。配信期間は変わることがあります。",
              secs, crumbs=(("見放題の作品", gh.BASE + "video/theme/mihoudai.html"),))
    # 原作がマンガ
    org = [x for x in allx if x["slug"] in MANGA_ORIGIN]
    secs = (f"<h2 class=vsec>🎬 映画・ドラマ<small>{len(org)}作品</small></h2><div class=pg>{_x_cards([x for x in org if x['cat'] == '映画'], '../')}</div>"
            f"<div class=pg>{_x_cards([x for x in org if x['cat'] == 'ドラマ'], '../')}</div>"
            f"<h2 class=vsec>✨ アニメ<small>{len(ITEMS)}作品</small></h2><div class=pg>{_anime_cards('../')}</div>")
    _gen_page("theme/manga-origin.html", 1, "原作がマンガのドラマ・映画・アニメ｜U-NEXTの配信状況つき｜やまのて動画",
              f"【{CK.month}/{CK.day}確認】原作がマンガのアニメ・実写映画・ドラマを、U-NEXTの配信状況（見放題かポイント作品か）つきで紹介。原作マンガのあらすじ・登場人物のページにも行けます。",
              "原作がマンガの作品", "映像になったマンガ作品を、アニメ・映画・ドラマでまとめました。原作を読んでから見るのも、見てから原作に行くのもおすすめです。",
              secs, crumbs=(("原作がマンガの作品", gh.BASE + "video/theme/manga-origin.html"),))
    # Q&A
    qa = [("見放題とポイント作品（有料）の違いは？", "見放題は、月額プランの範囲で追加料金なく見られる作品です。ポイント作品・レンタル作品は別料金で、U-NEXTのポイント（1ポイント1円・税込相当）を使います。作品ごとの区別は、U-NEXTの作品ページで確認できます。"),
          ("月額料金はいくら？", "月額プランは2,189円（税込）です（2026年11月時点）。料金は変わることがあるので、申し込む前にU-NEXTの公式サイトで確認してください。"),
          ("31日間の無料トライアルはある？", "新規登録の方向けに、31日間の無料トライアルがあります（条件は公式サイトで確認してください）。ポイント作品・レンタル作品は、トライアル期間中も、ポイントが足りない分は別料金がかかります。"),
          ("配信されている作品は、いつまで見られる？", "配信作品は入れ替わり、期限が来ると配信が終わります。見たい作品の配信期間・話数は、U-NEXTの作品ページで確認してください。"),
          ("このサイトの配信情報は、どうやって確認している？", f"U-NEXTの公式サービスサイトで、作品ごとに、見放題かポイント作品か、話数、公開年を確認しています（{CK.year}年{CK.month}月{CK.day}日確認）。あらすじは当サイトの言葉でまとめています。"),
          ("アニメの原作マンガは、どこで読める？", "当サイトの「やまのてマンガ」で、原作マンガのあらすじ・登場人物・無料で読めるストアを紹介しています。各作品ページから行けます。")]
    fq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    secs = "".join(f"<div class=vbox><p style='margin:0'><b>Q. {esc(q)}</b></p><p style='margin:6px 0 0'>A. {esc(a)}</p></div>" for q, a in qa)
    _gen_page("faq.html", 0, "U-NEXTのよくある質問｜見放題とポイント作品の違い・料金・無料トライアル｜やまのて動画",
              f"U-NEXTの見放題とポイント作品（有料）の違い、月額料金、31日間の無料トライアルの考え方、配信期間・話数の確認方法を、{CK.month}/{CK.day}時点の情報でまとめました。動画を選ぶ前に。",
              "U-NEXTのよくある質問", "動画を見る前に知っておきたい、料金とトライアル、見放題の見分け方です。", secs, extra_ld=gh.jsonld(fq), crumbs=(("Q&A", gh.BASE + "video/faq.html"),))


def _norm_t(s):
    import re as _r
    return _r.sub(r"[\s　・：:!！?？〜~\-－「」『』（）()\[\]【】。、,，.．]", "", s).lower()


def ng_guard(names):
    """U-NEXTが訴求を禁止している「日テレ作品・TBSオンデマンド・FOD」の作品欄（data/unext_ng_titles.json・2026-11-24に全件取得）と照合。
    載せる作品名が1件でも一致したら止める（規約違反で提携解除・成果却下になるため）。"""
    f = HERE / "data" / "unext_ng_titles.json"
    if not f.exists():
        return
    d = json.loads(f.read_text(encoding="utf-8"))
    ng = {}
    for k in ("nittere", "tbs", "fod"):
        for t in d.get(k, []):
            ng[_norm_t(t)] = (k, t)
    hits = []
    for n in names:
        nn = _norm_t(n)
        for key, (k, t) in ng.items():
            if len(key) >= 4 and (nn == key or (len(nn) >= 5 and (nn in key or key in nn))):
                hits.append((n, k, t))
    if hits:
        raise SystemExit("U-NEXTの訴求禁止欄（日テレ/TBS/FOD）に一致する作品があります：" + str(hits[:5]))


def rank_block():
    """人気ランキング TOP5：U-NEXT公式の「人気ランキング」（https://video.unext.jp/ranking）から。当サイトにページがない作品も載せる（2026-11-25 持ち主）。
    日テレ・TBS・FOD系（禁止リスト）とVIVANT系・バラエティは出さない。ページがある作品は当サイトのページへ、ない作品はU-NEXTの紹介（アフィリエイト）へ。"""
    try:
        R = json.loads((HERE / "data" / "video_rank_multi.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    cells = ""
    n = 0
    for o in R["order"]:
        slug = o["slug"]
        po = POSTERS.get(slug)
        x = next((e for e in load_extra() if e["slug"] == slug), None)
        if not po or not x:
            continue
        n += 1
        nm = re.sub(r"[ 　]*[…。]+$", "", x["name"])
        nm = nm if len(nm) <= 22 else nm[:21] + "…"
        card_ = pcard(f"w/{slug}.html", nm, slug, None, x["status"], o["why"], n)
        cells += card_.replace("<a class=pc ", f"<a class='pc rkcard' data-rk={n} ", 1).replace("<div class=pn>", f"<span class=rkb>{n}</span><div class=pn>", 1) if False else card_.replace("<a class=pc href", f"<a class='pc rkcard' data-rk='{n}' href", 1)
    if n < 5:
        return ""
    css = ("<style>.rkcard{position:relative}.rkcard .pb{top:auto;bottom:6px}.rkcard::before{content:attr(data-rk);position:absolute;top:6px;left:6px;z-index:3;background:#f59e0b;color:#111;font-weight:900;font-size:16px;min-width:28px;height:28px;border-radius:99px;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 4px rgba(0,0,0,.3)}</style>")
    return (f"{css}<h2 class=vsec id=ranking>🏆 人気ランキング TOP5<small>　複数サイトの人気を総合（{R['fetched']}時点）</small></h2><div class=pg>{cells}</div>")


def trend_block():
    """いま検索が伸びている作品（data/work_trend.json）。"""
    import sys as _s; _s.path.insert(0, str(HERE / "tools")); import work_trend as wt
    by = {x["slug"]: x for x in load_extra()}
    cells = "".join(f"<div class=tcell>{pcard('w/' + e['id'] + '.html', by[e['id']]['name'], e['id'], None, by[e['id']]['status'], x_meta(by[e['id']]), i)}{wt.why_html(e)}</div>"
                    for i, e in enumerate(wt.entries("video")) if e["id"] in by and e["id"] in POSTERS)
    return f"{wt.CSS}<h2 class=vsec id=trend>🔥 注目の作品</h2>{wt.note()}<div class=pg>{cells}</div>" if cells else ""


def build():
    d_ = f"{CK.year}年{CK.month}月{CK.day}日"
    title = "やまのて動画｜ドラマ・映画・アニメをU-NEXTで見る 配信状況・あらすじを作品ごとに紹介"
    desc = f"【{CK.month}/{CK.day}確認】U-NEXTで配信中のドラマ・映画を、見放題かポイント作品かの配信状況つきで1作品ずつ紹介。原作のマンガがある作品は、原作マンガのページにも行けます。"
    url = gh.BASE + "video/index.html"
    extra = extra_hub()
    _an = anime_new(load_extra())
    anime_total = len(ITEMS) + len(_an)
    _an_top = [x for x in _an if x["slug"] in POSTERS and _show_top(x["slug"])][:8]
    anime_grid = _x_cards(_an_top, "") + "".join(pcard(f"w/{SLUG[n]}.html", n, SLUG[n], cover_img(W[wid]), k, e.split("（")[0][:18], i) for i, (n, wid, k, b_, e) in enumerate(ITEMS[:8 - len(_an_top)]))
    body = (f"<body><main><!--hdr-->{vheader('', '../')}<!--/hdr-->"
            f"<p class=prbar>PR｜このページはアフィリエイト広告（アクセストレード・U-NEXT）を利用しています。</p>"
            f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='../index.html'>トップ</a> › 動画</nav>"
            f"{CSS}{PG_CSS}<h1 style='font-size:20px;margin:10px 0 6px'>やまのて動画</h1>"
            f"<div class=chips2><a href='#trend'>🔥 注目</a><a href='#anime'>✨ アニメ</a><a href='#drama'>📺 ドラマ</a><a href='#movie'>🎬 映画</a><a href='theme/mihoudai.html'>✅ 見放題の作品</a><a href='theme/manga-origin.html'>📚 原作がマンガの作品</a></div>"
            f"{trend_block()}"
            f"{rank_block()}"
            f"{VMORE_CSS}{sec_head('anime', '✨ アニメ', f'全{anime_total}作品', 'anime.html', 'アニメ')}<div class=pg>{anime_grid}</div>"
            f"{extra}"
            f"<div class=vbox><b>U-NEXTについて</b><ul><li>月額プラン：2,189円（税込）。新規登録の方には、31日間の無料トライアルがあります（トライアル登録の条件は公式サイトで確認してください）。</li>"
            f"<li>「見放題」の作品は月額プランの範囲で見られます。「ポイント作品・レンタル作品」は別料金で、U-NEXTのポイント（1ポイント1円・税込相当）を使います。トライアル期間中も、ポイント作品の不足分は有料です。</li>"
            f"<li>配信する作品は入れ替わります。見たい作品の配信終了日・話数は、必ずU-NEXTの作品ページで確認してください。</li></ul></div>"
            f"<p>マンガが原作のアニメは、原作マンガのページからも行けます。<a href='../manga/theme/adapted.html'>アニメ化・ドラマ化されたマンガ</a>の一覧へ。</p>"
            f"<p class=note style='font-size:12px'>本ページの情報は{esc(d_)}時点のものです。最新の配信状況はU-NEXTサイトにてご確認ください。配信状況（見放題・ポイント作品の別、話数）は{esc(d_)}にU-NEXTの公式サービスサイトで確認しました。作品の紹介は、当サイトの言葉でまとめたものです。画像は各作品の公式サイトのものです（出典は各ページに表示）。内容と価格は変わることがあるため、申し込む前に公式サイトで確認してください。</p>"
            f"{vnav('')}{gh.footer('../')}</main></body></html>")
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url, "description": desc, "inLanguage": "ja",
          "dateModified": D["checked_at"], "isPartOf": {"@type": "WebSite", "name": "やまのて", "url": gh.BASE},
          "author": {"@type": "Person", "name": "やまのて管理人", "url": gh.BASE + "about.html"}}
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "トップ", "item": gh.BASE}, {"@type": "ListItem", "position": 2, "name": "動画", "item": url}]}
    head = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)}</title>"
            f"<meta name=description content='{esc(desc)}'><link rel=canonical href='{url}'>"
            f"<meta property=og:type content=website><meta property=og:title content=\"{esc(title)}\"><meta property=og:description content=\"{esc(desc)}\"><meta property=og:url content='{url}'>"
            f"<meta property=og:image content='{gh.BASE}img/brand/x_header.png'><meta name=twitter:card content=summary_large_image>"
            f"{gh.STATIC_CSS}{gh.jsonld(ld)}{gh.jsonld(bc)}</head>")
    out = HERE / "site" / "video"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(head + body, encoding="utf-8")
    for n, wid, k, b, e in ITEMS:
        work_page(n, wid, k, b, e, LP_ANIME)
    allx = load_extra()
    (HERE / "site" / "video" / "w").mkdir(parents=True, exist_ok=True)
    for x in allx:
        x_page(x, allx)
    for cat in ("ドラマ", "映画"):
        x_list_page(cat, allx)
    ng_guard([x["name"] for x in load_extra()] + [i[0] for i in ITEMS])
    build_extra_pages()
    insert_top()
    print("動画ページ", len(ITEMS), "作品＋ドラマ・映画", len(allx), "作品")


if __name__ == "__main__":
    build()
