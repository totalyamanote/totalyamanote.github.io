"""加湿器の比較記事に「1ヶ月の電気代」を入れる（比較表の列＋各商品の仕様表の行）。何度実行しても同じ結果（冪等）。
数値は記事内「電気代で比べる」表の消費電力（商品ページ表記）から。1日8時間×30日・31円/kWh。"""
import re
from pathlib import Path
P = Path(__file__).resolve().parent.parent / "site/articles/humidifier.html"
# shop（楽天/Yahoo!のURLに出る店名）→ (消費電力, 1ヶ月の電気代)
DATA = {
 "liberesta":  ("最小12W（ヒーターOFF）〜最大235W（ヒーターON）", "89〜1,748円"),
 "quads":      ("弱240W〜強500W", "1,786〜3,720円"),
 "gracevally": ("24〜27W", "179〜201円"),
 "delishop":   (None, None),
 "switchbot":  ("約15W", "約112円"),
 "dondon":     ("約15W（ヒーターOFF・加湿量小）〜約280W（ヒーターON・加湿量強）", "112〜2,083円"),
}
KEY = re.compile(r"(?:item\.rakuten\.co\.jp|store\.shopping\.yahoo\.co\.jp)%2F([a-z0-9_\-]+)%2F")
h = P.read_text(encoding="utf-8")

# 1) 比較表（class=cmp の最初の表）：見出しに列を足し、各行の「特徴」セルの後ろに入れる
if "1ヶ月の電気代" not in h.split("<h2 id=elec")[0]:
    t0 = h.index("<table class=cmp>"); t1 = h.index("</table>", t0)
    tbl = h[t0:t1]
    tbl = tbl.replace("<th>特徴（商品ページの表記）</th>", "<th>特徴（商品ページの表記）</th><th>1ヶ月の電気代（目安）</th>", 1)
    def row(m):
        r = m.group(0)
        if r.startswith("<tr><th"): return r
        k = (KEY.findall(r) or [""])[0]
        w, c = DATA.get(k, (None, None))
        cell = f"<td class=num><b class=effv>{c}</b></td>" if c else "<td class=note>消費電力の表記を確認できず</td>"
        # 特徴セル（<span class=fb>…を含む td）の直後に挿入
        return re.sub(r"(</span></td>)(<td><span class=sbtns>)", r"\1" + cell + r"\2", r, count=1)
    tbl = re.sub(r"<tr>.*?</tr>", row, tbl, flags=re.S)
    h = h[:t0] + tbl + h[t1:]

# 2) 各商品の仕様表（class=spec）に 消費電力・1ヶ月の電気代の目安 を足す
def item(m):
    seg = m.group(0)
    if "1ヶ月の電気代の目安" in seg: return seg
    k = (KEY.findall(seg) or [""])[0]
    w, c = DATA.get(k, (None, None))
    if c:
        add = f"<tr><th>消費電力</th><td>{w}（商品ページの表記）</td></tr><tr><th>1ヶ月の電気代の目安</th><td><b>{c}</b>（1日8時間×30日・31円/kWhで計算）</td></tr>"
    else:
        add = "<tr><th>消費電力・電気代</th><td>商品ページに消費電力の表記を確認できませんでした（購入前にショップで確認してください）</td></tr>"
    return seg.replace("</table>", add + "</table>", 1) if "<table class=spec>" in seg else seg
h = re.sub(r"<h2 id=item\d+ .*?(?=<h2 id=item|<h2 id=s11)", item, h, flags=re.S)
P.write_text(h, encoding="utf-8")
print("done", h.count("1ヶ月の電気代の目安"), "spec rows;", h.count("1ヶ月の電気代（目安）"), "cmp header")
