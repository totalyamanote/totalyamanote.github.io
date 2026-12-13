"""比較記事の各商品の「特徴・差別化ポイント」を書くための材料（商品ページの本文・レビュー要約・既存の強み）を data/item_packets/<slug>/ に書き出す。"""
import re,json,subprocess,html,sys
from pathlib import Path
H=Path(__file__).resolve().parent.parent
SITE=H/'site'/'articles'
R=json.loads((H/'data'/'item_reviews.json').read_text(encoding='utf-8'))
SP=json.loads((H/'data'/'item_specs.json').read_text(encoding='utf-8')) if (H/'data'/'item_specs.json').exists() else {}
def page(k):
    b=subprocess.run(['curl','-s','-L','-m','40','-A','Mozilla/5.0',f'https://item.rakuten.co.jp/{k}/'],capture_output=True).stdout
    best=''
    for enc in ('euc-jp','utf-8','cp932'):
        t=b.decode(enc,errors='ignore')
        title=re.search(r'<title>(.*?)</title>',t,re.S)
        t=re.sub(r'(?is)<(script|style).*?</\1>',' ',t); t=re.sub(r'<[^>]+>','\n',t); t=html.unescape(t); t=re.sub(r'[ \t　]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
        if len(re.findall(r'[ぁ-ん]',t))>len(re.findall(r'[ぁ-ん]',best)): best=t
    return best
slugs=sys.argv[1:] or [f.stem for f in SITE.glob('*.html')]
for slug in slugs:
    t=(SITE/f'{slug}.html').read_text(encoding='utf-8')
    keys=[]
    for m in re.finditer(r"item\.rakuten\.co\.jp%2F([^%]+)%2F([^%]+)%2F",t):
        k=f"{m.group(1)}/{m.group(2)}"
        if k not in keys: keys.append(k)
    if not keys: continue
    d=H/'data'/'item_packets'/slug; d.mkdir(parents=True,exist_ok=True)
    for k in keys:
        txt=page(k)
        rec=R.get(k) or {}
        body=f"# {k}\n## 商品ページの本文（先頭）\n{txt[:3200]}\n\n## 既存の強み・声（要約）\n{json.dumps({x:rec.get(x) for x in ('unique','good','bad','for','maker')},ensure_ascii=False)[:1800]}\n\n## 確認済みの仕様\n{json.dumps(SP.get(k),ensure_ascii=False)}\n"
        (d/(k.replace('/','__')+'.txt')).write_text(body,encoding='utf-8')
    print(slug,len(keys))
