"""data/item_features/<slug>.json（商品ごとの特徴バッジ＋他にない強み）を、比較記事に入れる。冪等（何度でも実行できる）。
 - 比較表：「特徴」列があれば中身を置き換え、なければ「レビュー・評価」の右に「特徴・他にない強み」列を足す
 - 目的別のおすすめ：各カードに強みを1文
 - 各商品の紹介：見出しの直後に「💡 他にない強み」の枠（バッジ＋1文）
使い方: python3 tools/apply_item_features.py [slug ...]   （省略すると item_features の全 slug）"""
import re, json, sys, html
from pathlib import Path
H = Path(__file__).resolve().parent.parent
ART = H / "site/articles"
FEAT = H / "data/item_features"
KEY = re.compile(r"(?:item\.rakuten\.co\.jp|store\.shopping\.yahoo\.co\.jp)%2F([a-z0-9_\-]+)%2F([A-Za-z0-9_\-]+?)(?:%2F|\.html|['\"&])")
CSS = ("<style id=itfeat>.ifb{display:inline-block;margin:2px 3px 2px 0;font-size:12px;font-weight:700;border:1px solid #b45309;"
       "color:#92400e;background:rgba(245,158,11,.12);border-radius:99px;padding:1px 8px}"
       ".ife{font-size:13px;margin:4px 0 0;line-height:1.5}"
       ".edgebox{background:rgba(245,158,11,.10);border:1px solid rgba(180,83,9,.45);border-radius:12px;padding:10px 14px;margin:10px 0}"
       ".edgebox b.t{display:block;margin-bottom:4px}.edgebox .ife{font-size:15px;font-weight:700}"
       ".ifrow td{border-top:0;background:rgba(245,158,11,.06)}.ifwrap{position:sticky;left:0;width:min(88vw,560px);box-sizing:border-box}"
       ".pkedge{font-size:12px;margin:2px 0 0;color:inherit;opacity:.9}</style>")

def esc(s): return html.escape(s, quote=False)
def keyof(seg):
    for m in KEY.finditer(seg):
        k = f"{m.group(1)}/{m.group(2)}"
        return k
    return None
def badges(f): return "".join(f"<span class=ifb>{esc(b)}</span>" for b in f.get("badges", []))

def apply(slug):
    p = ART / f"{slug}.html"; fp = FEAT / f"{slug}.json"
    if not p.exists() or not fp.exists(): return "skip"
    feats = {k: v for k, v in json.loads(fp.read_text(encoding="utf-8")).items() if v.get("badges") or v.get("edge")}
    h = p.read_text(encoding="utf-8")
    # 既に入っていれば一度外してから入れ直す（冪等）
    h = re.sub(r"<style id=itfeat>.*?</style>", "", h, flags=re.S)
    h = re.sub(r"<div class=edgebox>.*?</div></div>(?=\s*<!--price-->|\s*<div class=price>)", "", h, flags=re.S)
    h = re.sub(r"<div class=edgebox>(?:(?!</div>).)*?</div>", "", h, flags=re.S)
    h = re.sub(r"<p class=pkedge>.*?</p>", "", h, flags=re.S)
    n = {"cmp": 0, "pick": 0, "item": 0}
    # 1) 比較表：商品の行の下に、全幅の「特徴・他にない強み」行を足す（スマホでも横スクロールせず読める）。旧「特徴」列は外す
    t0 = h.find("<table class=cmp>")
    if t0 >= 0:
        t1 = h.index("</table>", t0); tbl = h[t0:t1]
        tbl = re.sub(r"<tr class=ifrow>.*?</tr>", "", tbl, flags=re.S)
        hdr = re.search(r"<tr>(?:<th.*?</th>)+</tr>", tbl, flags=re.S).group(0)
        ths = re.findall(r"<th.*?</th>", hdr, flags=re.S)
        old = next((i for i, t in enumerate(ths) if "特徴" in t), None)
        ncol = len(ths) - (1 if old is not None else 0)
        if old is not None:
            tbl = tbl.replace(ths[old], "", 1)
        def row(m):
            r = m.group(0)
            if r.startswith("<tr><th"): return r
            tds = re.findall(r"<td.*?</td>", r, flags=re.S)
            if old is not None and old < len(tds): del tds[old]
            f = feats.get(keyof(r))
            out = "<tr>" + "".join(tds) + "</tr>"
            if f:
                n["cmp"] += 1
                out += (f"<tr class=ifrow><td colspan={ncol}><div class=ifwrap>" + badges(f)
                        + (f"<p class=ife>{esc(f['edge'])}</p>" if f.get("edge") else "") + "</div></td></tr>")
            return out
        tbl2 = re.sub(r"<tr>.*?</tr>", row, tbl, flags=re.S)
        h = h[:t0] + tbl2 + h[t1:]
    # 2) 目的別のおすすめ
    def pick(m):
        seg = m.group(0); f = feats.get(keyof(seg))
        if f and f.get("edge"):
            n["pick"] += 1
            return seg.replace("<span class=sbtns>", f"<span class=pkedge>{esc(f['edge'])}</span><span class=sbtns>", 1) if False else re.sub(r"(<b>[^<]*</b>)", r"\1" + f"<p class=pkedge>{esc(f['edge'])}</p>", seg, count=1)
        return seg
    h = re.sub(r"<div class=pick>.*?</div>(?=<div class=pick>|</div>)", pick, h, flags=re.S)
    # 3) 各商品の紹介（h2 id=itemN の直後）
    def item(m):
        head = m.group(1); seg = m.group(2); f = feats.get(keyof(seg))
        if not f: return m.group(0)
        n["item"] += 1
        box = ("<div class=edgebox><b class=t>💡 他にない強み・特徴</b>" + badges(f) + (f"<p class=ife>{esc(f['edge'])}</p>" if f.get("edge") else "") + "</div>")
        return head + box + seg
    h = re.sub(r"(<h2 id=item\d+(?=[ >])[^>]*>.*?</h2>)(.*?)(?=<h2 id=item|<h2 id=s\d|\Z)", item, h, flags=re.S)
    # 3b) h2 id=itemN が無い手作りの記事：見出し（h2/h3）ごとに、直後の区間のリンクから商品を特定して枠を入れる
    if n["item"] == 0:
        def sec(m):
            head, seg = m.group(1), m.group(2)
            f = feats.get(keyof(seg[:6000]))
            if not f or "class=edgebox" in seg[:50]: return m.group(0)
            n["item"] += 1
            box = ("<div class=edgebox><b class=t>💡 他にない強み・特徴</b>" + badges(f) + (f"<p class=ife>{esc(f['edge'])}</p>" if f.get("edge") else "") + "</div>")
            return head + box + seg
        h = re.sub(r"(<h[23][^>]*>.*?</h[23]>)(.*?)(?=<h[23]|\Z)", sec, h, flags=re.S)
    # CSS
    h = h.replace("</head>", CSS + "</head>", 1) if "</head>" in h else CSS + h
    p.write_text(h, encoding="utf-8")
    return f"表{n['cmp']} 目的別{n['pick']} 商品{n['item']}"

if __name__ == "__main__":
    slugs = sys.argv[1:] or [f.stem for f in sorted(FEAT.glob("*.json"))]
    for s in slugs: print(s, apply(s))
