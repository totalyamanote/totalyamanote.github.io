"""全ページに Googleアナリティクス4（GA4）のタグを入れる（2026-11-14 坂田さん承認）。

何度実行しても同じ（<!--ga4-->〜<!--/ga4--> を入れ直すだけ）。生成スクリプトがページを作り直したあとに必ず通す。
- 手元：gen_hub.run_all() の最後
- クラウド：daily.yml・manga.yml の SEO点検の前
広告リンク（rel に sponsored を含むリンク）のクリックを `affiliate_click` イベント（店・リンク先・ページ）として送る。
サイト内の検索は `search` イベント（検索した言葉）として送る。
使い方：python bot/ga.py [サイトのフォルダ（省略時はリポジトリ直下）]
"""
import glob
import importlib.util
import os
import re
import sys
from pathlib import Path

GA_ID = "G-KMYVSH7X05"
# 自分たちの確認は数に入れない（2026-11-27 坂田さん）：
#   端末ごとに一度 https://totalyamanote.jp/?noga=1 を開くと、その端末では数えない（戻すときは ?noga=0）。
#   点検でページを枠の中に読み込んだとき（iframe）と、自動操作のブラウザも数えない。
NOGA = ("<script>try{var q=location.search;if(/[?&]noga=1/.test(q))localStorage.setItem('noga','1');if(/[?&]noga=0/.test(q))localStorage.removeItem('noga');"
        "if(localStorage.getItem('noga')==='1'||window.self!==window.top||navigator.webdriver)window['ga-disable-" + GA_ID + "']=true}catch(e){}</script>")
# 解析の本体は、ページの表示が終わってから読み込む（2026-11-29 坂田さん了解「OK」。写真の表示と取り合わないように）。
# 表示が終わる前に帰った人は数に入らない。表示が長引くときは5秒で読み込む。それまでの記録（gtagの呼び出し）はためておいて送る。
LOADER = ("<script>(function(){var d=0;function l(){if(d)return;d=1;var s=document.createElement('script');s.async=true;"
          "s.src='https://www.googletagmanager.com/gtag/js?id=" + GA_ID + "';document.head.appendChild(s)}"
          "if(document.readyState==='complete')l();else{addEventListener('load',l);setTimeout(l,5000)}})()</script>")
SNIPPET = (
    "<!--ga4-->" + NOGA + LOADER +
    "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());var g=/^\\/(game|fashion|video|manga|articles|compare|instagram)\\//.exec(location.pathname),cg=g?g[1]:'top';gtag('config','" + GA_ID + "',{content_group:cg});"
    "document.addEventListener('click',function(e){var t=e.target.closest?e.target:null;if(!t)return;var n=t.closest('a[href*=\\\"x.com/totalyamanote\\\"],a[href*=\\\"threads.com/@totalyamanote\\\"],a[href*=\\\"bsky.app/profile/totalyamanote\\\"],a[href*=\\\"instagram.com/totalyamanote\\\"]');"
    "if(n){gtag('event','sns_follow_click',{network:/x\\.com/.test(n.href)?'X':/threads/.test(n.href)?'Threads':/instagram/.test(n.href)?'Instagram':'Bluesky',page_path:location.pathname});return}"
    "var a=t.closest('a[rel~=sponsored]');if(!a)return;var h=a.href,sec=a.closest('section[id],div[id]'),"
    "s=/rakuten/.test(h)?'楽天':/amazon\\.co\\.jp/.test(h)?'Amazon':/pid=892746726/.test(h)?'ブックライブ':/valuecommerce/.test(h)?'Yahoo!':/a8mat=4BGK83\\+E39C6Q\\+4J34/.test(h)?'ゲオ':/a8\\.net/.test(h)?'A8':/linksynergy/.test(h)?'リンクシェア':'その他';"
    "var hs=document.querySelectorAll('h2,h3'),hd='',hid='';for(var i=0;i<hs.length;i++){if(hs[i].compareDocumentPosition(a)&4){hd=hs[i].textContent.trim().slice(0,40);if(hs[i].id)hid=hs[i].id}}"
    "var nm=a.querySelector('.zn,.nm,.pn'),br=a.querySelector('.zb'),rk=a.querySelector('.zrk,.rkn,.rkb'),it=(nm?nm.textContent:'').trim().slice(0,60);"
    "gtag('event','affiliate_click',{store:s,link_url:h.slice(0,100),page_path:location.pathname,section:sec&&sec.id?sec.id:hid,heading:hd,content_group:cg,item_title:it||document.title.split('｜')[0].slice(0,60),item_brand:br?br.textContent.trim().slice(0,40):'',rank:rk?rk.textContent.trim().slice(0,3):''})},true);"
    # サイト内の検索（打ち終わって1.5秒後に、検索した言葉を送る。2026-11-29 坂田さん「全部計測できるように」）
    "document.addEventListener('input',function(e){var i=e.target;if(!i||i.type!=='search')return;clearTimeout(window.__sq);window.__sq=setTimeout(function(){var v=(i.value||'').trim().slice(0,60);"
    "if(v.length>=2&&v!==window.__lq){window.__lq=v;gtag('event','search',{search_term:v,page_path:location.pathname})}},1500)},true);</script><!--/ga4-->"
)
# 上のメニュー：スマホで「メニュー」の文字が縦につぶれないように（2026-11-27）
HDRFIX = ("<style id=hdrfix>header.hbar .hdrop{flex:none}header.hbar .hdrop>summary{white-space:nowrap}header.hbar .hsecbtn{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}"
          "@media (max-width:420px){header.hbar{gap:5px;flex-wrap:nowrap}header.hbar .hlogo{font-size:16px;gap:5px}header.hbar .hlogo img{width:32px;height:32px}"
          "header.hbar .hsecbtn{margin-left:0;padding:5px 6px}header.hbar .hdrop>summary{padding:8px 9px;gap:4px}}</style>")
FIXPAT = re.compile(r"<style id=hdrfix>.*?</style>", re.S)
# 小さい元画像を引き伸ばさない（登場人物の画像・小さいロゴ。2026-11-29 坂田さん「画像サイズ 粗さ 全部対応」）
IMGFIX = ("<style id=imgfix>.vcast img,.ch img.cp,.relg img[src*='img/stores/']{object-fit:scale-down!important}</style>")
IMGPAT = re.compile(r"<style id=imgfix>.*?</style>", re.S)
LOGOALT = re.compile(r"(img/brand/logo_v\d+\.png'[^>]*?)alt=''")   # ロゴ画像の説明文（検索と読み上げ向け）
PAT = re.compile(r"<!--ga4-->.*?<!--/ga4-->", re.S)


def _ogcard():
    """リンク画像の差し替え（bot/ogcard.py）。"""
    spec = importlib.util.spec_from_file_location("ogcard", Path(__file__).resolve().parent / "ogcard.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def apply(root=".", only=None):
    light = Path(root).resolve().parent / "tools" / "img_light.py"   # 手元だけ：新しい写真を、絵はそのままで軽くする（2026-11-29）
    if only is None and light.exists():
        try:
            spec = importlib.util.spec_from_file_location("img_light", light)
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.main()
        except Exception as e:  # noqa: BLE001
            print("画像の軽量化に失敗（そのまま進める）", e)
    n = 0
    if only is None:   # 比較記事のいらない説明書きは、毎回ここで外す（2026-11-30）
        spec = importlib.util.spec_from_file_location("declutter", Path(__file__).resolve().parent / "declutter.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        print("いらない説明書きを外した", m.apply(root), "ページ")
        spec = importlib.util.spec_from_file_location("source_links", Path(__file__).resolve().parent / "source_links.py")   # 出典の欄の素のお店リンクを広告リンクに
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        print("お店への素のリンクを広告リンクにした", m.apply(root), "ページ")
        spec = importlib.util.spec_from_file_location("kaden_buttons", Path(__file__).resolve().parent / "kaden_buttons.py")   # 家電の商品に、家電量販店のボタン（2026-12-01）
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        print("家電量販店のボタン", m.apply(root), "ページ")
    og = _ogcard()
    files = glob.glob(os.path.join(root, "*.html")) + glob.glob(os.path.join(root, "articles", "*.html")) + glob.glob(os.path.join(root, "compare", "*.html")) + glob.glob(os.path.join(root, "video", "**", "*.html"), recursive=True) + glob.glob(os.path.join(root, "manga", "**", "*.html"), recursive=True) + glob.glob(os.path.join(root, "game", "**", "*.html"), recursive=True) + glob.glob(os.path.join(root, "fashion", "*.html")) + glob.glob(os.path.join(root, "furusato", "*.html")) + glob.glob(os.path.join(root, "instagram", "*.html"))
    for p in (only or files):
        if os.path.basename(p).startswith("google"):
            continue
        t = Path(p).read_text(encoding="utf-8")
        if "</head>" not in t:
            continue
        t2 = og.swap(root, p, IMGPAT.sub("", FIXPAT.sub("", PAT.sub("", LOGOALT.sub(r"\1alt='やまのて'", t)))).replace("</head>", HDRFIX + IMGFIX + SNIPPET + "</head>", 1))
        if t2 != t:
            Path(p).write_text(t2, encoding="utf-8")
            n += 1
    return n


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1])
    print("GA4タグ", apply(root), "ページ")
