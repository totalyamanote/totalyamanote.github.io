"""「ふるさと納税」「自動投入洗剤」の記事の途中に、購入への入口を1ブロックだけ入れる（2026-12-22）。
洗剤＝記事内の各商品の実質価格と楽天・Yahoo!ボタンを毎回読み直して作る（値段は毎朝の更新に追従）。
ふるさと納税＝比較表の直下。年末の駆け込み（12/31）の一言＋楽天・ふるなび。何度回しても同じ。"""
import datetime, html, json, os, re
from pathlib import Path

SITE = Path(os.environ.get("SITE_DIR") or Path(__file__).resolve().parent.parent).resolve()
BOX = "border:2px solid #bf0000;border-radius:14px;background:var(--card,#fff);padding:10px 12px;margin:14px 0"


def _put(s, block, anchor_re):
    s = re.sub(r"<!--cta-->.*?<!--/cta-->", "", s, flags=re.S)
    m = re.search(anchor_re, s, flags=re.S)
    if not m:
        return None
    return s[:m.end()] + block + s[m.end():]


def laundry():
    p = SITE / "articles" / "laundry-auto-dosing.html"
    s = p.read_text(encoding="utf-8")
    body = re.sub(r"<!--cta-->.*?<!--/cta-->", "", s, flags=re.S)
    rows = ""
    for m in re.finditer(r"<h2 id=s\d+[^>]*>\s*(\d)\. (.*?)</h2>(.*?)(?=<h2 |$)", body, flags=re.S):
        n, title, sec = m.groups()
        r = re.search(r"<p class=btns>(.*?)</p>", sec, flags=re.S)
        if not r:
            continue
        links = re.findall(r"<a class=([ry]) href='([^']+)'", r.group(1))
        if not links:
            continue
        e = re.search(r"<span class=eff>✅?(実質¥[\d,]+)", sec)
        name = re.sub(r"[（(].*", "", html.unescape(re.sub(r"<[^>]+>", "", title))).strip()
        btn = "".join(f"<a href='{u}' rel='sponsored nofollow noopener' target=_blank style='flex:1 1 120px;text-align:center;padding:10px 8px;border-radius:10px;text-decoration:none;font-weight:900;font-size:14px;color:#fff;background:{'#bf0000' if c == 'r' else '#ff0033'}'>{'楽天で見る' if c == 'r' else 'Yahoo!で見る'} ›</a>"
                      for c, u in links)
        price = f"<b style='color:#bf0000;white-space:nowrap'>{e.group(1)}</b>" if e else ""
        rows += (f"<div style='border-top:1px solid var(--line,#e6dfd5);padding:8px 0'><div style='display:flex;justify-content:space-between;gap:8px;font-size:14px;line-height:1.5'>"
                 f"<span>{n}. {html.escape(name)}</span>{price}</div><div style='display:flex;gap:8px;flex-wrap:wrap;margin-top:6px'>{btn}</div></div>")
    if not rows:
        return "洗剤: 商品が読めず見送り"
    block = (f"<!--cta--><div style='{BOX}'><p style='margin:0 0 4px;font-weight:900;font-size:15px'>4商品をそのまま買うなら</p>"
             f"<p style='margin:0 0 4px;font-size:12px;color:#665d55'>実質価格は毎朝更新（価格−ポイント）。購入前に商品ページの内容量を確認してください。</p>{rows}</div><!--/cta-->")
    out = _put(s, block, r"<h2 id=s1[^>]*>結論.*?</div>\s*")
    if out is None:
        return "洗剤: 結論の位置が見つからず見送り"
    p.write_text(out, encoding="utf-8")
    return "洗剤: ok"


def furusato():
    p = SITE / "articles" / "furusato-sites-2026.html"
    s = p.read_text(encoding="utf-8")
    rak = re.search(r"href='(https://hb\.afl\.rakuten\.co\.jp/[^']+)'", s)
    if not rak:
        return "ふるさと: 楽天リンクなし"
    st = "flex:1 1 150px;text-align:center;padding:12px 8px;border-radius:10px;text-decoration:none;font-weight:900;font-size:14px;color:#fff"
    jst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()
    tail = "（今年分は12/31まで）" if jst <= datetime.date(2026, 12, 31) else ""  # 年が明けたら期限の一言は外す（2026-12-31）
    block = (f"<!--cta--><div style='{BOX}'><p style='margin:0 0 6px;font-weight:900;font-size:15px;line-height:1.5'>表で決めたら、返礼品を探す{tail}</p>"
             f"<div style='display:flex;gap:8px;flex-wrap:wrap'><a href='{rak.group(1)}' rel='sponsored nofollow noopener' target=_blank style='{st};background:#bf0000'>楽天ふるさと納税 ›</a>"
             f"<!--vc:2142798--><a href='https://furunavi.jp/' rel='noopener' target=_blank style='{st};background:#047a44'>ふるなび ›</a><!--/vc--></div>"
             f"<p style='margin:6px 0 0;font-size:12px'><a href='#sim'>寄付できる上限の目安はこちら ↓</a></p></div><!--/cta-->")
    out = _put(s, block, r"<li>「—」は公式ページで見つからなかったもの。.*?</ul>\s*")
    if out is None:
        return "ふるさと: 位置が見つからず見送り"
    p.write_text(out, encoding="utf-8")
    return "ふるさと: ok"



# 違い型の記事：結論（冒頭の図）の直下に「買うならこの数点」。商品は kaden_stores.json（キー vs_<記事名>）＝型番一致・報酬あり・税込・毎朝更新（2026-12-22）
VS = {
    "oled-vs-lcd": [("K-55XR80M2", "有機EL", "ソニー BRAVIA 8 II K-55XR80M2（55V型）"), ("TV-55Z95C", "有機EL", "パナソニック VIERA TV-55Z95C（55V型）"),
                    ("K-55XR70M2", "液晶", "ソニー BRAVIA 7 II K-55XR70M2（55V型）")],
    "drum-vs-tategata": [("NA-LX127FL", "ドラム式", "パナソニック ななめドラム NA-LX127FL（洗濯12kg）"), ("NA-FA10K6", "縦型", "パナソニック FAシリーズ NA-FA10K6（洗濯10kg）"),
                         ("BW-V100P", "縦型", "日立 ビートウォッシュ BW-V100P（洗濯10kg）")],
    "ih-vs-micom-rice-cooker": [("SR-N210E", "IH", "パナソニック IHジャー炊飯器 SR-N210E（5.5合）"), ("SR-A110D", "マイコン", "パナソニック マイコン炊飯器 SR-A110D（5.5合）"),
                                ("NL-DT10", "マイコン", "象印 極め炊き NL-DT10（5.5合）")],
}
VS_CSS = ("<style>.ctv{border:2px solid #1d4ed8;border-radius:14px;padding:12px 14px;margin:14px 0;background:#fff;color:#111}.ctv h3{margin:0 0 4px;font-size:16px}.ctv .sub{margin:0 0 8px;font-size:12px;color:#555}"
          ".ctv .it{border-top:1px solid #e7e5e4;padding:8px 0}.ctv .it>b{display:block;font-size:14px;margin-bottom:6px;line-height:1.5}.ctv .it>b i{font-style:normal;font-size:11px;color:#fff;background:#1d4ed8;border-radius:6px;padding:1px 6px;margin-right:6px}"
          ".ctv .bt{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px}.ctv .bt a{display:flex;flex-direction:column;align-items:center;gap:1px;border:2px solid #1d4ed8;border-radius:14px;padding:7px 6px;"
          "text-align:center;text-decoration:none;color:#1d4ed8;background:#fff;line-height:1.35}.ctv .bt a span{font-size:13px;font-weight:900}.ctv .bt a b{font-size:19px;color:#111}.ctv .bt small{font-size:11px;font-weight:700;color:#555}</style>")


def vs_block(data, key, items, today):
    fresh = (today - datetime.timedelta(days=2)).isoformat()   # 値段は2日以内に調べたものだけ。過ぎた商品は出さず、2点未満ならブロックごと出さない
    rows, day = [], None
    for model, tag, name in items:
        p = next((x for x in data.get(key, []) if x["model"] == model), None)
        if not p or p.get("checked", "") < fresh:
            continue
        st = sorted([x for x in p.get("stores", []) if x.get("price") and x.get("url")], key=lambda x: x["price"])[:2]
        if not st:
            continue
        day = max(day or "", p["checked"])
        btn = "".join(f"<a href='{html.escape(x['url'], quote=True)}' rel='sponsored nofollow noopener' target=_blank aria-label='{html.escape(model)}を{html.escape(x['store'])}（{x['mall']}）で見る'>"
                      f"<span>{html.escape(x['store'])}<small>{x['mall']}</small></span><b>¥{x['price']:,}</b>"
                      + (f"<small>{html.escape(x['postage'])}</small>" if x.get("postage") else "") + "</a>" for x in st)
        rows.append(f"<div class=it><b><i>{html.escape(tag)}</i>{html.escape(name)}</b><div class=bt>{btn}</div></div>")
    if len(rows) < 2 or not day:
        return ""
    d = datetime.date.fromisoformat(day)
    return (f"<!--ctv-->{VS_CSS}<section class=ctv><h3>買うならこの{len(rows)}点</h3>"
            f"<p class=sub>【PR】楽天市場・Yahoo!ショッピングの家電量販店ショップ（広告リンク）。同じ型番・税込・{d.month}/{d.day}時点・安い順。色は店により異なります。</p>{''.join(rows)}</section><!--/ctv-->")


def vs_picks():
    f = SITE / "bot/data/kaden_stores.json"
    if not f.exists():
        return "違い型: データなし"
    data, out = json.loads(f.read_text(encoding="utf-8")), []
    for slug, items in VS.items():
        p = SITE / "articles" / f"{slug}.html"
        if not p.exists():
            continue
        t0 = p.read_text(encoding="utf-8")
        t = re.sub(r"<!--ctv-->.*?<!--/ctv-->", "", t0, flags=re.S)
        b = vs_block(data, "vs_" + slug, items, datetime.date.today())
        if b and "<!--/mascot:hook-->" in t:
            t = t.replace("<!--/mascot:hook-->", "<!--/mascot:hook-->" + b, 1)
        if t != t0:
            p.write_text(t, encoding="utf-8")
        out.append(f"{slug}:{'あり' if b else 'なし'}")
    return "違い型 " + " ".join(out)


def apply():
    return [laundry(), furusato(), vs_picks()]


if __name__ == "__main__":
    print(apply())
