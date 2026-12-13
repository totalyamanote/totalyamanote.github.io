"""プロテインの比較表：「特徴（日本製など）」の列を、1食あたり・1ヶ月（1日2食×30日）・たんぱく質（1食）に置き換える。冪等。
数値は data/item_specs.json（商品ページの表記から計算・2026/11/22確認）。1ヶ月＝1食あたり×60食。"""
import re
from pathlib import Path
P = Path(__file__).resolve().parent.parent / "site/articles/protein.html"
KEY = re.compile(r"(?:item\.rakuten\.co\.jp|store\.shopping\.yahoo\.co\.jp)%2F([a-z0-9_\-]+)%2F")
N = "<span class=note>確認できず</span>"
# shop: (1食の量, 1食あたり, 1ヶ月, たんぱく質/食)
D = {
 "toyomarket":  ("32g", "1kg 約191円<br>700g 約251円", "約11,500円<br>約15,000円", "21.4g"),
 "takeuchi-labo": ("30g想定", "約172〜196円", "約10,300〜11,800円", None),
 "realstyle4u": (None, None, None, None),
 "babycresco":  ("32g", "1kg 約172円<br>700g 約251円", "約10,300円<br>約15,100円", None),
 "livlaboratories": ("35g", "1個 約216円<br>3個 約199円", "約13,000円<br>約11,900円", "21g"),
 "import-garden": ("約30g", "約149円", "約8,900円", None),
}
h = P.read_text(encoding="utf-8")
if "1ヶ月（1日2食）" not in h:
    t0 = h.index("<table class=cmp>"); t1 = h.index("</table>", t0)
    tbl = h[t0:t1]
    tbl = tbl.replace("<th>特徴（商品ページの表記）</th>", "<th>1食あたり<br><span class=note>（1食の量）</span></th><th>1ヶ月（1日2食）</th><th>たんぱく質（1食）</th>", 1)
    def row(m):
        r = m.group(0)
        if r.startswith("<tr><th"): return r
        k = (KEY.findall(r) or [""])[0]
        amt, one, mon, pro = D.get(k, (None,)*4)
        if one:
            cells = (f"<td class=num><b class=effv>{one}</b><br><span class=note>1食 {amt}</span></td>"
                     f"<td class=num><b>{mon}</b></td><td class=num>{pro or N}</td>")
        else:
            cells = f"<td colspan=3 class=note>商品ページに1食の量などの表記を確認できませんでした</td>"
        return re.sub(r"<td>(?:<span class=fb>[^<]*</span>)+</td>|<td><span class=note>—</span></td>", cells, r, count=1)
    tbl = re.sub(r"<tr>.*?</tr>", row, tbl, flags=re.S)
    note = "<p class=note>1ヶ月＝1日2食×30日（60食）で計算。1食の量は各商品ページの表記（30g想定の商品は商品ページの食数から）。たんぱく質は商品ページに表記があるものだけです。味・容量・個数で変わります（2026年11月22日時点）。</p>"
    h = h[:t0] + tbl + h[t1:]
    h = h.replace("</table></div>", "</table></div>" + note, 1) if h.find("</table></div>", t0) > 0 else h
P.write_text(h, encoding="utf-8")
print("ok", h.count("1ヶ月（1日2食）"))
