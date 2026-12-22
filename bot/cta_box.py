"""「ふるさと納税」「自動投入洗剤」の記事の途中に、購入への入口を1ブロックだけ入れる（2026-12-22）。
洗剤＝記事内の各商品の実質価格と楽天・Yahoo!ボタンを毎回読み直して作る（値段は毎朝の更新に追従）。
ふるさと納税＝比較表の直下。年末の駆け込み（12/31）の一言＋楽天・ふるなび。何度回しても同じ。"""
import html, os, re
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
    block = (f"<!--cta--><div style='{BOX}'><p style='margin:0 0 6px;font-weight:900;font-size:15px;line-height:1.5'>表で決めたら、返礼品を探す（今年分は12/31まで）</p>"
             f"<div style='display:flex;gap:8px;flex-wrap:wrap'><a href='{rak.group(1)}' rel='sponsored nofollow noopener' target=_blank style='{st};background:#bf0000'>楽天ふるさと納税 ›</a>"
             f"<!--vc:2142798--><a href='https://furunavi.jp/' rel='noopener' target=_blank style='{st};background:#047a44'>ふるなび ›</a><!--/vc--></div>"
             f"<p style='margin:6px 0 0;font-size:12px'><a href='#sim'>寄付できる上限の目安はこちら ↓</a></p></div><!--/cta-->")
    out = _put(s, block, r"<li>「—」は公式ページで見つからなかったもの。.*?</ul>\s*")
    if out is None:
        return "ふるさと: 位置が見つからず見送り"
    p.write_text(out, encoding="utf-8")
    return "ふるさと: ok"


def apply():
    return [laundry(), furusato()]


if __name__ == "__main__":
    print(apply())
