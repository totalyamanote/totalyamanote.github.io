"""サービス比較記事（AIエージェント・ふるさと納税・格安スマホ・BF通販）に、サービスごとの特徴バッジと「他にない強み」を入れる。冪等。
 data/item_features/<slug>.json：キー＝サービス名（表の1列目の表記）→ {badges, edge}
 - 比較表の直後に「サービスごとの他にない強み」カード一覧（全サービス）
 - 各サービスの見出し（h2/h3）に名前が入っていれば、その直後に「💡 他にない強み」の枠
使い方: python3 tools/apply_service_features.py [slug ...]"""
import re, json, sys, html
from pathlib import Path
H = Path(__file__).resolve().parent.parent
ART = H / "site/articles"; FEAT = H / "data/item_features"
SLUGS = ["ai-agent-compare-2026", "furusato-sites-2026", "mobile-ymobile-linemo-uq", "black-friday-ec-compare-2026"]
CSS = ("<style id=svfeat>.ifb{display:inline-block;margin:2px 3px 2px 0;font-size:12px;font-weight:700;border:1px solid #b45309;color:#92400e;"
       "background:rgba(245,158,11,.12);border-radius:99px;padding:1px 8px}.ife{font-size:13px;margin:4px 0 0;line-height:1.5}"
       ".edgebox{background:rgba(245,158,11,.10);border:1px solid rgba(180,83,9,.45);border-radius:12px;padding:10px 14px;margin:10px 0}"
       ".edgebox b.t{display:block;margin-bottom:4px}.edgebox .ife{font-size:15px;font-weight:700}"
       ".svgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:10px;margin:12px 0}"
       ".svgrid .edgebox{margin:0}.svgrid .edgebox b.t{font-size:15px}.svgrid .ife{font-size:14px}</style>")
def esc(s): return html.escape(s, quote=False)
def bd(f): return "".join(f"<span class=ifb>{esc(b)}</span>" for b in f.get("badges", []))

def apply(slug):
    p = ART / f"{slug}.html"; fp = FEAT / f"{slug}.json"
    if not p.exists() or not fp.exists(): return "skip"
    feats = {k: v for k, v in json.loads(fp.read_text(encoding="utf-8")).items() if v.get("badges") or v.get("edge")}
    h = p.read_text(encoding="utf-8")
    h = re.sub(r"<style id=svfeat>.*?</style>", "", h, flags=re.S)
    h = re.sub(r"<h3>サービスごとの「他にない強み」</h3><div class=svgrid id=svgrid>.*?</div></div><!--/svgrid-->", "", h, flags=re.S)
    h = re.sub(r"<div class=edgebox data-sv=1>.*?</div>", "", h, flags=re.S)
    # 1) 表の直後にカード一覧
    t0 = h.index("<table class=cmp"); t1 = h.index("</table>", t0)
    end = h.find("</div>", t1)  # class=scroll の閉じ
    cards = "".join(f"<div class=edgebox data-sv=1><b class=t>{esc(k)}</b>{bd(v)}" + (f"<p class=ife>{esc(v['edge'])}</p>" if v.get('edge') else "") + "</div>" for k, v in feats.items())
    grid = f"<h3>サービスごとの「他にない強み」</h3><div class=svgrid id=svgrid>{cards}</div><!--/svgrid-->"
    h = h[:end + 6] + grid + h[end + 6:]
    # 2) 各サービスの見出しの直後
    n = 0
    def head(m):
        nonlocal n
        txt = re.sub(r"<[^>]+>", "", m.group(0))
        for k, v in feats.items():
            if k in txt or txt.replace(" ", "").startswith(k.replace(" ", "")):
                n += 1
                return m.group(0) + (f"<div class=edgebox data-sv=1><b class=t>💡 他にない強み・特徴</b>{bd(v)}" + (f"<p class=ife>{esc(v['edge'])}</p>" if v.get('edge') else "") + "</div>")
        return m.group(0)
    # 「サービスごと…」の節以降の h3 だけ対象（FAQの h3 を避ける）
    s3 = re.search(r"<h2 id=s3[^>]*>", h)
    if s3:
        head_end = h.find("<h2 id=faq", s3.start())
        head_end = head_end if head_end > 0 else len(h)
        seg = re.sub(r"<h3[^>]*>.*?</h3>", head, h[s3.start():head_end], flags=re.S)
        h = h[:s3.start()] + seg + h[head_end:]
    h = h.replace("</head>", CSS + "</head>", 1)
    p.write_text(h, encoding="utf-8")
    return f"カード{len(feats)} 見出し{n}"

if __name__ == "__main__":
    for s in (sys.argv[1:] or SLUGS): print(s, apply(s))
