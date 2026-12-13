# -*- coding: utf-8 -*-
"""比較記事を、楽天の公開データ（API）から自動で作る（site/articles/<slug>.html）。

- 体験談は書かない。書くのは：選び方の基準（一般論）／楽天のレビュー数・評価・価格・ポイント倍率（API）／商品ページへのリンク。
- 価格は9,800円（税込）まで。レビュー300件以上・評価4.3以上の商品を、レビュー数の多い順に最大5つ。バリエーション商品は「〜」を付ける。
- 価格ブロック（<!--price-->…<!--/price-->）は、run_daily.py の update_articles が毎朝更新する。
- 使い方：python3 gen_articles.py [--n 3]   1回に作る本数（既に作った題材は飛ばす）。記録：data/articles_generated.json
"""
import argparse
import datetime
import html
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rakuten import Rakuten, SEARCH_URL, big_image, load_config
RANKING_URL_ = "https://openapi.rakuten.co.jp/ichibaranking/api/IchibaItem/Ranking/20220601"  # noqa: E402

SITE = HERE / "site"
REG = HERE / "data" / "articles_generated.json"

# slug, 検索語, 記事の題材（◯◯の…）, 選び方の基準（一般論）3つ, ジャンル
TOPICS = [
    # ★食品（2026-11-25 EC市場の分析：食品が最大・最速・楽天の報酬率4%。米・魚介・惣菜に市場の裏付け）。体験談は書かず、表記・価格・レビューだけ
    ("shinmai", "新米 10kg 白米", "新米（10kg）", ["産地・品種（コシヒカリなど）・産年（令和8年産か）と、精米日の表記を確認する", "1kgあたりの値段（価格÷重さ）で比べる。5kg×2袋などは総重量に直す", "無洗米か白米か、玄米・分づきの選択肢があるかを確認する"], "食品"),
    ("musenmai", "無洗米 5kg", "無洗米", ["産地・品種と、産年（令和8年産か）の表記を確認する", "1kgあたりの値段（価格÷重さ）で比べる。送料と、まとめ買いの割引も見る", "ふだんの消費量に合う容量（2kg・5kg・10kg）を選ぶ。保存期間は精米日から数えるので、多すぎない量が安心"], "食品"),
    ("kani", "ズワイガニ ポーション 1kg", "ズワイガニ（ポーション・むき身）", ["内容量（g）と、殻を除いた正味の量の表記を、商品ページで確認する", "生冷凍かボイル済みか、解凍の方法を確認する。100gあたりの値段（価格÷内容量）で比べる", "年末は配送日の指定ができるか、受付の締切日を、ショップの表記で確認する"], "食品"),
    ("osechi", "おせち 2027 二人前 三段", "おせち（2027年用・二人前〜五人前）", ["人数・段数・品数と、1人あたりの値段（価格÷人数）で比べる", "冷凍か冷蔵か、受け取り日（12/30・12/31など）と、解凍にかかる時間を確認する", "ご祝い膳（和風・洋風・中華）の内容と、アレルギー表示を商品ページで確認する"], "食品"),
    ("mineral-water", "ミネラルウォーター 2L 箱", "ミネラルウォーター（2L・まとめ買い）", ["軟水か硬水か（硬度の表記）と、産地を確認する", "1Lあたりの値段（価格÷総容量）で比べる。本数と送料も見る", "置き場所と、重さ（1箱6本で約12kg）を確認する"], "食品"),
    ("drip-coffee", "ドリップコーヒー 100杯", "ドリップコーヒー（個包装）", ["1杯あたりの値段（価格÷杯数）で比べる。杯数が違うので必ず割り算する", "1杯あたりのコーヒー粉の量（g）と、豆の種類・焙煎度（浅煎り・深煎り）の表記を確認する", "個包装の数と、賞味期限の表記を確認する"], "食品"),
    ("pet-sheet", "ペットシーツ 犬 トイレシート", "ペットシーツ", ["ペットの体の大きさとトイレトレーに合うサイズ（レギュラー・ワイド・スーパーワイド）を選ぶ", "厚さ（薄型・厚型）と、1回のおしっこの量で選ぶ。多頭飼いや大型犬は厚型が安心", "1枚あたりの値段（価格÷枚数）と、消臭・抗菌の表記を確認する"], "ペット"),
    # ★家電（9,800円以内）と冬物を先に作る：1件あたりの報酬が大きい／いま検索される（2026-11-14 方針）
    # ★売れるジャンル優先（tools/genre_scout.py 2026-11-14：2モールで同じ商品があり、人気×価格が高い順）
    ("protein", "プロテイン ホエイ", "プロテイン", ["たんぱく質の種類（ホエイ・ソイ・カゼインなど）と、1回分のたんぱく質量を、商品ページで確認する", "容量が違うので、1kgあたりの値段（価格÷容量）で比べる", "味の種類・溶けやすさ・甘味料（人工甘味料の有無）は、商品ページとレビューで確認する"], "健康"),
    ("toothpaste", "歯磨き粉", "歯磨き粉", ['年齢・目的（ふだん使い・ホワイトニング用など）に合う商品かを、商品ページの表記で確認する', '1本あたりの値段（価格÷本数）と、容量（g）を確認する', '味・香り（ミント系・フルーツ系など）や、研磨剤・発泡剤の有無は、商品ページとレビューで確認する'], "日用品"),
    ("hair-iron", "ヘアアイロン ストレート", "ストレートヘアアイロン", ["プレートの幅（細め・太め）を、髪の長さと使い方（前髪・全体）で選ぶ", "最高温度と、温度を何段階で選べるかを確認する", "海外対応（電圧）・自動電源オフ・コードの長さを確認する"], "家電"),
    ("ceramic-heater", "セラミックヒーター 小型", "小型セラミックヒーター", ["消費電力（W）と、強弱の切り替えを確認する。電気代の目安にもなる", "人感センサー・転倒時自動オフ・タイマーなどの安全機能を確認する", "置く場所（足元・洗面所・デスク下）に合う大きさと重さを確認する"], "家電"),
    ("hot-carpet", "ホットカーペット 1畳", "ホットカーペット（1畳）", ["同じ1畳でも寸法とコードの長さは少し違う。敷く場所と、上に敷くカバー（別売り）の大きさを確認する", "切り忘れタイマーや暖房面の切り替えは、同じシリーズでも1畳には付かないことがある。サイズごとの機能を確認する", "消費電力（W）と電気代の目安を確認する。目安の単価（円/kWh）は商品ページごとに違う"], "家電"),
    ("circulator", "サーキュレーター", "サーキュレーター", ["使う部屋の広さ（適用畳数）と、首振りの方向（左右・上下）を確認する", "風量の段階と、運転音の表記を確認する", "分解して洗えるか（お手入れ）と、リモコンの有無を確認する"], "家電"),
    ("futon-dryer", "布団乾燥機", "布団乾燥機", ["ホース式（マット不要）かマット式かを、片づけの手間と温まり方で選ぶ", "ノズルの数と、靴乾燥などの付属品を確認する", "消費電力（W）・タイマー・ホースの長さが、使う場所に合うかを確認する"], "家電"),
    ("hand-blender", "ハンドブレンダー", "ハンドブレンダー", ["付属品（チョッパー・泡立て器・カップ）で、できることを確認する", "回転の速さの段階と、連続して使える時間を確認する", "洗えるパーツと、食洗機に入れられるかを確認する"], "家電"),
    ("electric-shaver", "メンズシェーバー 電気", "メンズ電気シェーバー", ["刃の枚数と方式（回転式・往復式）を、商品ページで確認する", "お風呂で使えるか（防水の表記）と、充電方式・1回の充電で使える時間を確認する", "替刃の値段と、交換の目安を確認すると、使い続けたときの費用が分かる"], "家電"),
    ("electric-toothbrush", "電動歯ブラシ", "電動歯ブラシ", ["方式（音波式・回転式など）と、モードの数を確認する", "替えブラシの値段と、交換の目安（何か月ごとか）を確認する", "充電方式と、1回の充電で使える日数を確認する"], "家電"),
    ("electric-blanket", "電気毛布", "電気毛布", ["掛け・敷きの兼用か、サイズ（シングルなど）を確認する", "丸洗いできるか、洗濯表示を確認する", "温度調節の段階と、ダニ対策（高温運転）・タイマーの有無を確認する"], "家電"),
    ("humidifier", "加湿器", "加湿器", ["加湿方式（超音波式・スチーム式・気化式など）と、お手入れの方法を確認する", "タンクの容量と、連続で使える時間を確認する", "使う部屋の広さに合う加湿量か、商品ページの適用畳数を確認する"], "家電"),
    ("drum-detergent", "洗濯洗剤 液体 詰め替え", "洗濯洗剤（液体）", ["100mlあたりの値段（価格÷総容量）で比べる。袋数とmlが商品ごとに違うので、必ず総容量に直す", "洗濯機での使用量の目安と、水量あたりの量を商品ページで確認する", "香り・蛍光増白剤の有無・部屋干し向けかなど、表記の違いを確認する"], "日用品"),
    ("drum-softener", "柔軟剤 詰め替え", "柔軟剤（詰め替え）", ["100mlあたりの値段（価格÷総容量）で比べる。袋数とmlが商品ごとに違うので、必ず総容量に直す", "香りの強さの好みと、無香料・微香があるかを確認する", "詰め替え用が、手持ちのボトルに対応するか確認する"], "日用品"),
    ("hair-dryer", "ドライヤー 大風量", "ヘアドライヤー", ["風量（m³/分）と、消費電力（W）を確認する", "重さと、折りたたみできるかを確認する", "温風・冷風の切り替えや、マイナスイオン等の機能は、商品ページの表記で確認する"], "家電"),
    ("mobile-battery", "モバイルバッテリー", "モバイルバッテリー", ["容量（mAh）と、自分のスマホを何回充電できるかの目安を確認する", "出力（W）と、端子（USB-C・USB-A）が自分の機器に合うかを確認する", "PSEマークの表示と、重さを確認する"], "家電"),
    ("wireless-earphones", "ワイヤレスイヤホン", "ワイヤレスイヤホン", ["ノイズキャンセリングが必要かを決める", "1回の充電とケース込みの再生時間を確認する", "防水の等級と、2台同時につなげるかを確認する"], "家電"),
    ("storage-box", "収納ボックス 折りたたみ", "折りたたみ収納ボックス", ["置く場所の内寸を測り、外寸が入るかを確認する", "フタの有無と、積み重ねできるかを確認する", "素材（布・プラスチック）と、耐荷重の表記を確認する"], "インテリア"),
    ("bath-towel", "バスタオル ホテル仕様", "ホテル仕様のバスタオル", ["サイズ（cm）と、重さ（g）を確認する。重いほど厚手の目安", "素材（綿100%など）と、洗濯表示を確認する", "枚数セットの場合は、1枚あたりの値段で比べる"], "インテリア"),
    ("washer-stand", "洗濯機 かさ上げ台", "洗濯機のかさ上げ台", ["置く場所の寸法（防水パンの内寸・排水口の位置）を先に測る", "支える重さ（洗濯機の質量＋水・洗濯物）に対応しているか、商品ページの耐荷重を確認する", "振動や音を減らしたい場合は、防振・防音の表記があるものを選ぶ"], "日用品"),
    ("water-filter-cartridge", "浄水器 カートリッジ 交換", "ポット型浄水器の交換カートリッジ", ["自分が使っているポット本体の型番に対応しているか、商品ページの適合表を確認する", "交換目安（期間・ろ過量）と、1か月あたりの費用で比べる", "まとめ買いは、1個あたりの値段が下がりやすい"], "日用品"),
    ("toilet-paper-bulk", "トイレットペーパー まとめ買い", "トイレットペーパーのまとめ買い", ["ロール数だけでなく、1ロールの長さ（m）と、シングルかダブルかを確認する", "1ロールあたりの値段（価格÷ロール数）で比べる", "置き場所と、送料無料の条件を確認する"], "日用品"),
    ("cleansing-oil", "クレンジングオイル", "クレンジングオイル", ["落とすメイクの種類（ウォータープルーフなど）に対応しているか、商品ページの表記を確認する", "容量あたりの値段（価格÷mL）で比べる", "肌に合うかは個人差があるので、成分表示と、使用上の注意を確認する"], "スキンケア"),
    ("wearable-blanket", "着る毛布", "着る毛布（ルームウェア）", ["サイズ展開と、着丈の表記を確認する（身長に合うか）", "素材（フリース、マイクロファイバーなど）と、洗濯表示を確認する", "ポケット・フードなどの有無を、商品ページで確認する"], "インテリア"),
    ("hand-cream-gift", "ハンドクリーム ギフト", "ハンドクリームのギフトセット", ["香りの種類と、無香料があるかを確認する", "容量と本数のセット内容を確認する", "ギフト包装・のしの対応を、ショップの表記で確認する"], "スキンケア"),
    ("dishwasher-detergent", "食洗機 洗剤 タブレット", "食洗機用の洗剤", ["使っている食洗機の種類（据え置き型・ビルトイン）に対応しているか確認する", "1回あたりの値段（価格÷個数）で比べる", "すすぎや乾燥の補助剤が必要かを、商品ページで確認する"], "日用品"),
    ("softener-refill", "柔軟剤 詰め替え まとめ買い", "柔軟剤の詰め替え", ["香りの種類と、無香料があるかを確認する", "容量あたりの値段（価格÷mL）で比べる", "詰め替え用が、手持ちのボトルに対応するか確認する"], "日用品"),
    ("hair-oil", "ヘアオイル", "ヘアオイル", ["洗い流さないタイプかを確認し、髪の長さに合う使用量の目安を確認する", "容量あたりの値段で比べる", "香りと、成分表示を確認する"], "スキンケア"),
    ("coffee-maker", "コーヒーメーカー", "コーヒーメーカー（ドリップ式）", ["一度にいれる杯数と、本体を置く場所の大きさ（ふたを開ける高さも）を確認する", "ポットがガラスかステンレスか、保温の方法と、電源が自動で切れるかを確認する", "水タンクやパーツが外して洗えるか（お手入れ）を確認する"], "家電"),
    ("electric-kettle", "電気ケトル", "電気ケトル", ["使う量に合う容量（0.8L・1.0L・1.2L）と、本体の重さ・大きさを確認する", "温度調節・保温が必要か、内側の素材（ステンレス・ガラス・プラスチック）を確認する", "ふたの外しやすさと、転倒時のお湯もれ・空焚き防止などの安全機能を確認する"], "家電"),
    ("body-scale", "体組成計", "体組成計・体重計", ["スマホのアプリに記録したいか、本体の画面で見られれば足りるかを決める", "体重の測定単位（50g・100gなど）と、はかれる項目を商品ページで確認する", "登録できる人数と自動で人を見分ける機能の有無を確認する"], "家電"),
    ("kotatsu", "こたつ テーブル", "こたつ（本体・小さめ）", ["天板の寸法と高さを、置く場所と使う人数で確認する", "天板の形（正方形・長方形・丸）と、ヒーターの種類・消費電力を確認する", "完成品か組み立てか、こたつ布団が別売りかを確認する"], "家電"),
    ("air-purifier", "空気清浄機", "空気清浄機（1万円以下）", ["置く部屋の広さに、適用の広さが合うかを確認する", "本体の大きさと重さ、運転音を確認する", "交換フィルターの目安の期間と、手に入りやすさを確認する"], "家電"),
    ("mens-wallet", "財布 メンズ 本革", "メンズ財布（本革・1万円以下）", ["形（二つ折り・長財布・小さい財布）を、入れるポケットやカバンと、お札を折りたくないかで選ぶ", "カードが何枚入るかと、小銭入れの形（ボックス型・L字ファスナーなど）を、商品ページの表記で確認する", "革の種類（牛革・栃木レザー・ブライドルレザーなど）と、名入れ・箱などの贈り物の対応を確認する"], "ファッション"),
    ("room-shoes", "ルームシューズ スリッパ 冬", "ルームシューズ・スリッパ（冬）", ["素材（ムートン・ウール・合皮など）と、洗えるかどうかを、商品ページの表記で確認する", "サイズの展開（cm）と、足の幅（ワイズ）や履き始めのフィット感の表記を確認する", "底の素材（すべりにくさ・床の音）と、使う場面（家・来客用・長時間の立ち仕事）で選ぶ"], "ファッション"),
]

esc = html.escape
TITLE_HINT = {"room-shoes": "素材・サイズ・底・洗えるかで比較", "mens-wallet": "形・カードの枚数・革の種類で比較", "drip-coffee": "1杯あたりの値段・種類・粉の量で比較", "air-purifier": "適用の広さ・大きさ・運転音で比較", "kotatsu": "天板の大きさ・ヒーター・消費電力で比較", "wireless-earphones": "ノイキャン・再生時間・防水で比較", "electric-toothbrush": "方式・モード・充電・替えブラシで比較", "body-scale": "スマホ連動・測定項目・大きさで比較", "electric-kettle": "容量・温度調節・安全機能で比較", "coffee-maker": "ポット・保温・お手入れで比較", "futon-dryer": "マットの有無・ノズル・消費電力で比較", "dishwasher-detergent": "タブレット・ジェルを1回あたりの値段で比較", "hair-iron": "プレート幅・温度・安全機能で比較", "ceramic-heater": "消費電力・安全機能・大きさで比較", "hot-carpet": "タイマー・電気代・大きさで比較", "circulator": "適用畳数・首振り・お手入れで比較", "hand-blender": "付属品・パワー・洗いやすさで比較", "pet-sheet": "厚さ・サイズ・1枚あたりの値段で比較", "electric-blanket": "洗える・掛け敷き兼用・メーカー別に比較", "electric-shaver": "パナソニック・ブラウン・日立などメーカー別に比較", "washer-stand": "高さ・耐荷重・防振の選び方と人気商品", "wearable-blanket": "サイズ・素材・洗濯の選び方と人気商品", "toilet-paper-bulk": "1ロールの値段・長さで比較", "water-filter-cartridge": "型番の適合・1か月の費用で比較", "cleansing-oil": "容量あたりの値段・成分で比較", "humidifier": "アイリスオーヤマ・山善・ドウシシャをメーカー別に比較", "hair-dryer": "風量・重さ・メーカー別に比較", "mobile-battery": "容量・出力・メーカー別に比較", "hot-water-bottle": "素材・容量・安全な使い方で比較", "electric-toothbrush": "方式・替えブラシの値段で比較"}  # 検索候補（サジェスト）で多い言葉に合わせた副題


def clean_name(n):
    n = re.sub(r"「[^」]{0,40}」", "", n)
    n = re.sub(r"[0-9０-９]+冠(達成)?[！!]*", "", n)
    n = re.sub(r"[【\[＼\(（][^】\]／\)）]{0,40}[】\]／\)）]", "", n)
    n = re.sub(r"レビュー[\d,万]+件(突破|超え|達成)?[！!]*", "", n)
    n = re.sub(r"(楽天|ランキング)?[0-9０-９]+位[＆&・]?(獲得|受賞)?", "", n)
    n = re.sub(r"(送料無料|あす楽|最安値?に?挑戦|公式|正規品|メーカー保証|ポイント[0-9０-９]+倍)[！!]*", "", n)
    n = re.sub(r"^(?:\s*(?:クーポンで[^ 　]*|BF限定|即納|冬の暮らし応援SALE)\s*)+", "", n)
    n = re.sub(r"\s+", " ", n).strip(" ・/！!★☆　")
    return n[:46] + ("…" if len(n) > 46 else "")


def block(it):
    price = int(it["itemPrice"])
    rate = int(it.get("pointRate") or 1)
    pt = price * rate // 100
    img = big_image(it).replace("_ex=300x300", "_ex=400x400")
    _y = it.get("_src") == "yahoo"
    rv = f"{'Yahoo!' if _y else '楽天'}・レビュー{int(it['reviewCount']):,}件 ★{it['reviewAverage']}"
    if _y:
        img = (it.get("mediumImageUrls") or [{}])[0].get("imageUrl", "")
    _pl = f"ポイント{rate}%（LINEヤフー連携時）" if _y else f"ポイント{rate}倍"
    return (f"<!--price--><div class=price><img src='{esc(img)}' alt='{esc(clean_name(it['itemName']))}' loading=lazy><div>"
            f"<span class=eff>✅実質¥{price - pt:,}〜</span>"
            f"<span class=calc>価格¥{price:,}〜 − {pt:,}pt〜（{_pl}）</span>"
            f"<span class=rv>{esc(rv)}</span></div></div><!--/price-->")


# 家電は「みんなが知っているメーカー」に限る（無名のキーワード詰め込み商品を避ける）。メーカーごとに検索して、各社1商品。
BRANDS = {
    "electric-shaver": ["パナソニック", "ブラウン", "フィリップス", "日立", "マクセル イズミ"],
    "electric-toothbrush": ["パナソニック ドルツ", "ブラウン オーラルB", "フィリップス ソニッケアー", "オムロン"],
    "electric-blanket": ["広電", "椙山紡織", "山善", "パナソニック"],
    "hair-dryer": ["パナソニック", "テスコム", "コイズミ", "シャープ"],
    "mobile-battery": ["Anker", "エレコム", "CIO", "マクセル"],
}
NG_ACC = re.compile(r"洗浄液|洗浄剤|名入れ|名前入り|専用|クリーン＆リニュー|ブラシヘッド|替刃|替え刃|替えブラシ|替ブラシ|交換用|互換|本パック|カバーのみ|ケースのみ|専用ケース|フィルター単品")


REQUIRE = {"mens-wallet": r"(?s)(?=.*メンズ)(?=.*(?:財布|ウォレット))", "pet-sheet": r"犬|猫|ペット|トイレシート", "water-filter-cartridge": r"ポット|ブリタ|Brita|BRITA|クリンスイ"}   # 題材に合わない商品（蛇口直結型など）を除く
EXCLUDE = {"mens-wallet": r"^(?:(?!財布).)*(?:カードケース|コインケース|キーケース|名刺入れ|スマホショルダー)", "pet-sheet": r"防水シーツ|おねしょ|ボックスシーツ|敷布団|マットレス", "water-filter-cartridge": r"蛇口直結|水栓一体|スパウトイン|据え?置き型|マイクロディスク|水筒|fill&go|フィルアンドゴー|互換", "humidifier": r"フィルター|カートリッジ|交換用|アロマオイル|洗浄剤|クエン酸|温湿度計|試薬|精製水|詰め替え|詰替", "wearable-blanket": r"ベビー|新生児|キッズ|子供用|こども"}


def model_tokens(it):
    return set(re.findall(r"[A-Z]{1,4}-?[A-Z]{0,3}[0-9]{2,}[A-Z0-9-]*", (it["itemName"] + " " + clean_caption(it.get("itemCaption", ""))[:400]).upper().replace("－", "-")))


GENERIC_KATA = {"カートリッジ", "セット", "クレンジング", "クレンジングオイル", "シェーバー", "トイレットペーパー", "ダブル", "シングル", "メンズ", "ブラック", "ホワイト",
                "プレゼント", "ギフト", "ポイント", "オイル", "ボトル", "タイプ", "サイズ", "ルームウェア", "ブランケット", "フリース", "マイクロファイバー", "レディース",
                "ブランド", "ランキング", "エントリー", "シリーズ", "スライド", "コントローラー", "パッケージ", "オーガニック", "ボタニカル", "ロール"}


LATIN_GENERIC = {"BRITA", "PHILIPS", "BRAUN", "PANASONIC", "ORGANIC", "CLEANSING", "SHAVER", "YAMAZEN", "WHITE", "BLACK", "SERIES", "ATTENIR", "FANCL"}


def kata_tokens(it):
    """商品名のカタカナから、一般語を除いた6文字のかたまり（同じ商品の別ショップを見分ける）"""
    nm = clean_name(it["itemName"])
    for g in sorted(GENERIC_KATA, key=len, reverse=True):
        nm = nm.replace(g, " ")
    runs = re.findall(r"[ァ-ヶー]{5,}", re.sub(r"(?<=[ァ-ヶー])[\s　]+(?=[ァ-ヶー])", "", nm))
    toks = {r[i:i + 5] for r in runs for i in range(len(r) - 4)}
    toks |= {w.upper() for w in re.findall(r"[A-Za-z]{5,}", nm) if w.upper() not in LATIN_GENERIC}
    toks.add("ID:" + it.get("itemCode", ":").split(":")[-1])   # 別ショップでも同じ商品番号
    return toks


DYN_GENERIC = set()   # その検索結果の多くの商品に出てくる語（＝一般語）。make() が毎回計算する


def same_product(it, items):
    mt = {t.replace("-", "") for t in model_tokens(it) if len(t) >= 5}
    kt = kata_tokens(it) - DYN_GENERIC
    for o in items:
        if mt & {t.replace("-", "") for t in model_tokens(o) if len(t) >= 5}:
            return True
        if kt & (kata_tokens(o) - DYN_GENERIC):
            return True
    return False


def fits(slug, it):
    txt = it["itemName"] + " " + clean_caption(it.get("itemCaption", ""))[:600]
    if slug in REQUIRE and not re.search(REQUIRE[slug], txt):
        return False
    if slug in EXCLUDE and re.search(EXCLUDE[slug], txt):
        return False
    return True


def ok(it, min_rv=300, min_avg=4.3, acc=False):
    return (int(it.get("reviewCount") or 0) >= min_rv and float(it.get("reviewAverage") or 0) >= min_avg
            and int(it["itemPrice"]) <= 9800 and not (acc and NG_ACC.search(it["itemName"])))


# ---------- 比較：商品説明（商品ページの表記）から、仕様と「いいところ」を拾う ----------
SPEC_PAT = [
    ("サイズ", r"(?:サイズ|寸法|外形寸法|本体サイズ)[：:\s]\s*(約?[0-9０-９][^※■【】\s]{2,28})"),
    ("重さ", r"(?:重量|質量|重さ|本体重量)[：:\s]\s*(約?[0-9０-９.,]+\s*(?:kg|g|ｇ|ｋｇ))"),
    ("容量", r"(?:内容量|容量|入数)[：:\s]\s*(約?[0-9０-９.,]+\s*(?:mL|ml|ｍｌ|L|ℓ|mAh|枚|個|ロール|g|kg))"),
    ("消費電力", r"消費電力[：:\s]\s*(約?[0-9０-９.]+\s*W)"),
    ("素材", r"(?:組成|素材|材質|生地)[：:\s]\s*([^※■【】\s]{2,26})"),
    ("保証", r"(?:保証期間|メーカー保証|保証)[：:\s]\s*((?:約)?[0-9０-９一二三]+\s*(?:年|ヶ月|か月|カ月))"),
    ("色・デザイン", r"(?:色柄|カラー|カラー展開|柄)[：:\s]\s*([^※■【】0-9０-９]{2,30})"),
    ("型番", r"(?:型式|型番|品番)[：:\s]\s*([A-Za-z0-9][A-Za-z0-9\-/]{3,18})"),
    ("原産国", r"(?:原産国|生産国|製造国|原産地)[：:\s]\s*([^※■【】\s]{2,8})"),
]
FEAT_PAT = [
    ("丸洗いOK", r"丸洗い|洗濯機で洗え|洗濯可|ネットに入れて洗"), ("日本製", r"日本製|国産"), ("タイマー付き", r"タイマー"),
    ("ダニ対策", r"ダニ"), ("防水", r"防水|IPX[0-9]"), ("自動オフ・切り忘れ防止", r"自動(?:オフ|OFF|電源オフ|停止)|切り忘れ"),
    ("省エネ・電気代が安い", r"省エネ|電気代"), ("急速充電", r"急速充電"), ("USB充電", r"USB[^\s]{0,6}充電|充電[^\s]{0,6}USB"),
    ("静音", r"静音|静か"), ("折りたたみ", r"折りたたみ|折り畳み"), ("無香料", r"無香料"), ("詰め替え・つめかえ", r"詰め?替え|つめかえ"),
    ("大容量", r"大容量"), ("軽量", r"軽量"), ("水洗いOK", r"水洗い"), ("コードレス", r"コードレス"), ("トリマー付き", r"トリマー"),
    ("お風呂で使える", r"お風呂|浴室"), ("掛け・敷き兼用", r"掛け?敷き?兼用|かけしき|掛敷"), ("防振・防音", r"防振|防音"), ("耐荷重の表記あり", r"耐荷重"),
]
NEG = re.compile(r"(?:不可|できません|できない|ません|非対応|NG|対象外|禁止)")


def clean_caption(c):
    c = re.sub(r"\{\{.*?\}\}", " ", c or "", flags=re.S)  # 検索用のキーワード羅列
    c = re.sub(r"(?:[^\s]{1,8}\s*ギフト\s*){3,}", " ", c)   # ギフト語の羅列
    return c


def specs_of(it):
    cap = clean_caption(it.get("itemCaption", ""))
    out = []
    for k, pat in SPEC_PAT:
        m = re.search(pat, cap)
        if m:
            v = re.split(r"[ぁ-んァ-ヶー一-龠（）()]{2,8}[：:]", m.group(1))[0]  # 次の「項目名：」で切る
            v = v.strip("・、。 ")
            if len(v) >= 2:
                out.append((k, v[:28]))
    return out


FEAT_ALLOW = {"room-shoes": set(), "mens-wallet": set(), "drip-coffee": set(), "air-purifier": set(), "kotatsu": set(), "wireless-earphones": set(), "mobile-battery": set(), "electric-toothbrush": set(), "body-scale": set(), "electric-kettle": set(), "coffee-maker": set(), "circulator": set(), "hot-carpet": set(), "futon-dryer": set(), "protein": {"日本製"}, "toothpaste": set(), "hair-oil": set(), "hair-dryer": {"静音", "軽量"}, "hair-iron": set(), "hand-blender": set()}  # 題材に合う「特徴」だけを出す（家電用の特徴がヘアオイル等に出ていた・2026-11-22）
CUR_SLUG = [""]


def feats_of(it):
    # 説明文に「一緒に買われている別の商品」が混ざるお店は、実際の表記を確かめて手で決める（2026-11-28：中国製に「日本製」と出ていた）
    _ov = HERE / "data" / "item_feats_override.json"
    if _ov.exists():
        _o = json.loads(_ov.read_text(encoding="utf-8")).get(item_key(it))
        if _o is not None:
            return list(_o)
    txt = clean_caption(it.get("itemCaption", "")) + " " + it.get("itemName", "") + " " + (it.get("catchcopy") or "")
    out = []
    for k, pat in FEAT_PAT:
        for m in re.finditer(pat, txt):
            if not NEG.search(txt[m.end(): m.end() + 14]):
                if CUR_SLUG[0] in FEAT_ALLOW and k not in FEAT_ALLOW[CUR_SLUG[0]]:
                    break
                out.append(k)
                break
    return out


def short(it, n=24):
    nm = clean_name(it["itemName"])
    if it.get("_brand") and it["_brand"] not in nm[:20]:
        nm = f"{it['_brand']} {nm}"
    return nm[:n] + ("…" if len(nm) > n else "")


NO_GOOD_LIST = {"humidifier"}  # 「よかった声」の箇条書きを出さない記事（縦に長くなるため・持ち主2026-11-22）。黄色の声カードだけ載せる
CMP_IMG = {"humidifier", "protein", "toothpaste", "hair-oil", "hair-dryer"}  # 比較表の商品名の上に商品画像を入れる記事（持ち主2026-11-22「加湿器は比較表に商品画像」）
CMP_IMG_CSS = "<style id=cmpimg>.cmp .cth{display:block;width:72px;height:72px;object-fit:contain;background:#fff;border:1px solid #e5e7eb;border-radius:8px;margin:0 0 6px}@media(max-width:480px){.cmp .cth{width:56px;height:56px}}</style>"


def add_table_images(table, items):
    """比較表の各行の商品名の前に、商品画像（楽天の商品画像）を入れる。"""
    rows = table.split("<tr><td><b>")
    out = [rows[0]]
    for i, r in enumerate(rows[1:]):
        img = big_image(items[i]).replace("_ex=300x300", "_ex=200x200") if i < len(items) else ""
        pic = f"<img class=cth src='{esc(img)}' alt='{esc(short(items[i], 30))}の商品画像' loading=lazy>" if img else ""
        out.append("<tr><td>" + pic + "<b>" + r)
    return "".join(out)


NO_CHEAP = {"room-shoes", "mens-wallet", "drip-coffee", "air-purifier", "kotatsu", "wireless-earphones", "mobile-battery", "electric-toothbrush", "body-scale", "electric-kettle", "coffee-maker", "circulator", "hot-carpet", "futon-dryer", "shinmai", "osechi", "hand-blender"}   # 容量・人数が商品ごとに違い、総額の安さを比べても意味がない記事（「いちばん安い」と書かない）
_SLUG = ""


def compare_html(items):
    for it in items:
        p, r = int(it["itemPrice"]), int(it.get("pointRate") or 1)
        it["_eff"] = p - p * r // 100
        it["_feats"] = feats_of(it)
        it["_specs"] = specs_of(it)
    cheap = min(items, key=lambda x: x["_eff"])
    most = max(items, key=lambda x: int(x["reviewCount"]))
    best = max(items, key=lambda x: float(x["reviewAverage"]))
    pt = max(items, key=lambda x: int(x.get("pointRate") or 1))
    for it in items:
        it["_good"] = []
    if _SLUG not in NO_CHEAP:
        cheap["_good"].append(f"この中でいちばん安い（実質¥{cheap['_eff']:,}〜）")
    most["_good"].append(f"この中でレビュー数がいちばん多い（{int(most['reviewCount']):,}件）＝買っている人が多い")
    best["_good"].append(f"この中で評価がいちばん高い（★{best['reviewAverage']}）")
    if int(pt.get("pointRate") or 1) >= 2:
        pt["_good"].append(f"この中でポイント倍率がいちばん高い（{pt['pointRate']}倍）")
    cnt = {}
    for it in items:
        for f in set(it["_feats"]):
            cnt[f] = cnt.get(f, 0) + 1
    for it in items:
        it["_only"] = [f for f in it["_feats"] if cnt.get(f) == 1 and len(items) >= 2]
        it["_best"] = []
    common = [f for f, n in cnt.items() if n == len(items)]

    def num(v):
        m = re.search(r"([0-9.]+)", v.translate(str.maketrans("０１２３４５６７８９．", "0123456789.")))
        return float(m.group(1)) if m else None
    # 説明文からの自動比較は、条件がそろわない題材では出さない（ヘアアイロン：重さが本体のみ／コード込みで混在・2026-11-26）
    for key, better, label in (() if _SLUG in ("hair-iron", "hand-blender", "futon-dryer", "hot-carpet", "circulator", "coffee-maker", "electric-kettle", "body-scale", "electric-toothbrush", "mobile-battery", "wireless-earphones", "kotatsu", "air-purifier") else (("保証", max, "保証期間がいちばん長い"), ("消費電力", min, "消費電力がいちばん小さい"), ("重さ", min, "いちばん軽い"))):
        vals = [(num(dict(it["_specs"]).get(key, "")), it) for it in items if dict(it["_specs"]).get(key)]
        vals = [(v, it) for v, it in vals if v is not None]
        if len(vals) >= 2 and len({v for v, _ in vals}) > 1:
            v, it = better(vals, key=lambda x: x[0])
            it["_best"].append(f"この中で{label}（{dict(it['_specs'])[key]}）")
    rows = ""
    for i, it in enumerate(items, 1):
        badges = "".join(f"<span class=fb>{esc(f)}</span>" for f in it["_feats"][:5]) or "<span class=note>—</span>"
        win = []
        if it is cheap and _SLUG not in NO_CHEAP: win.append("最安")
        if it is most: win.append("レビュー最多")
        if it is best: win.append("評価No.1")
        crown = "".join(f"<span class=win>{w}</span>" for w in win)
        rows += (f"<tr><td><b>{i}. {esc(short(it))}</b>{crown}</td><td class=num><b class=effv>¥{it['_eff']:,}〜</b><br><span class=note>¥{int(it['itemPrice']):,}・{it.get('pointRate') or 1}倍</span></td>"
                 f"<td class=num>{int(it['reviewCount']):,}件<br>★{it['reviewAverage']}</td><td>{badges}</td>"
                 f"<td>{store_btns(it)}</td></tr>")
    common_html = (f"<p class=note>どの商品にも共通：{esc('・'.join(common))}（商品ページの表記）</p>" if common else "")
    table = (common_html + "<div class=scroll><table class=cmp><tr><th>商品</th><th>実質価格</th><th>レビュー・評価</th><th>特徴（商品ページの表記）</th><th></th></tr>"
             + rows + "</table></div>")
    # 特徴が1つも拾えない（全部「—」）なら、特徴の列ごと表から外す（2026-11-22 持ち主）
    _dash = "<td><span class=note>—</span></td>"
    if rows.count(_dash) == len(items):
        table = table.replace("<th>特徴（商品ページの表記）</th>", "", 1).replace(_dash, "")
    # 目的別のおすすめ
    picks = ([] if _SLUG in NO_CHEAP else [("安さ重視なら", cheap)]) + [("みんなが選んでいるものなら", most), ("満足度（評価）重視なら", best)]
    allf = {}
    for it in items:
        for f in it["_feats"]:
            allf.setdefault(f, []).append(it)
    for f, its in allf.items():
        if 1 <= len(its) < len(items) and len(picks) < 6:
            _best = max(its, key=lambda x: int(x["reviewCount"]))
            if any(_best is q for _, q in picks):
                continue  # 同じ商品を何度も出さない
            picks.append((f"「{f}」がほしいなら", _best))
    pk = "".join(f"<div class=pick><img class=pki src='{esc(big_image(it).replace('_ex=300x300', '_ex=200x200'))}' alt='{esc(short(it, 30))}の商品画像' loading=lazy><span>{esc(k)}</span><b>{esc(short(it, 30))}</b>{store_btns(it)}</div>" for k, it in picks)
    return table, pk


REVIEWS_PATH = HERE / "data" / "item_reviews.json"


def _cur_ok(R, it):
    r = R.get(item_key(it)) or {}
    return bool(r.get("unique") and (r.get("dist") or it.get("_src") == "yahoo"))


def item_key(it):
    import urllib.parse as _u
    if it.get("_src") == "yahoo":
        _m = re.search(r"store\.shopping\.yahoo\.co\.jp/([^/]+/[^/?&.]+)", _u.unquote(it.get("affiliateUrl", "")))
        return "yahoo:" + _m.group(1) if _m else ""
    m = re.search(r"item\.rakuten\.co\.jp/([^/]+/[^/?&]+)", _u.unquote(it.get("itemUrl", "") + " " + it.get("affiliateUrl", "")))
    return m.group(1) if m else ""


def voices_html(it):
    R = json.loads(REVIEWS_PATH.read_text(encoding="utf-8")) if REVIEWS_PATH.exists() else {}
    r = R.get(item_key(it))
    if not r or not (r.get("dist") or (it.get("_src") == "yahoo" and r.get("good"))):
        return ""
    _d = r.get("dist") or []
    _src_label = "Yahoo!ショッピング" if it.get("_src") == "yahoo" else "楽天"
    tot = sum(_d) or 1
    bars = "".join(f"<div class=bar><span>★{5 - i}</span><i style='width:{n * 100 // tot}%'></i><em>{n:,}件</em></div>" for i, n in enumerate(_d))
    good = "".join(f"<li>{esc(x)}</li>" for x in r.get("good", []))
    bad = "".join(f"<li>{esc(x)}</li>" for x in r.get("bad", []))
    top = "".join(f"<div class=rvc><p>{esc(b)}</p>" + (f"<span class=note>参考になった {n}人</span>" if n else "") + "</div>" for h, b, n in r.get("top", []))
    sys.path.insert(0, str(HERE / "tools"))
    import review_block   # 動画ページと同じ形の大きな星（2026-11-29）
    _st = (f"<!--vst-->{review_block.head(it['reviewAverage'], it['reviewCount'], _src_label.replace('楽天', '楽天市場') + 'のレビュー', str(r.get('checked', '')).replace('-', '/'))}<!--/vst-->"
           if it.get("reviewCount") and it.get("reviewAverage") else "")
    return (f"{review_block.CSS}<div class=voice><b>🗣 ユーザーの声（{_src_label}のレビューより・要約）</b>{_st}{bars}"
            f"<div class=gb><div><span class=gtag2>よかった声</span><ul>{good}</ul></div></div>"
            f"<div class=rvs>{top}</div><p class=note>レビューを当サイトで短く要約しました（{esc(r.get('checked',''))}確認）。感じ方には個人差があります。</p></div>")


ITEM_SPECS = json.loads((HERE / "data" / "item_specs.json").read_text(encoding="utf-8")) if (HERE / "data" / "item_specs.json").exists() else {}


def item_detail(it):
    R = json.loads(REVIEWS_PATH.read_text(encoding="utf-8")) if REVIEWS_PATH.exists() else {}
    rec = R.get(item_key(it)) or {}
    auto = list(it["_good"]) + [f"この中でこれだけ：{f}" for f in it.get("_only", [])] + it.get("_best", [])
    chips = "".join(f"<span class=achip>🏅 {esc(a)}</span>" for a in auto)
    cards, plain = "", []
    for u in rec.get("unique", []):
        if isinstance(u, list):
            cards += f"<div class=sc><b>{esc(u[0])}</b><p>{esc(u[1])}</p></div>"
        else:
            plain.append(u)
    pl = "".join(f"<li>{esc(x)}</li>" for x in plain)
    body = (f"<div class=chips>{chips}</div>" if chips else "") + (f"<div class=scs>{cards}</div>" if cards else "") + (f"<ul>{pl}</ul>" if pl else "")
    if not body:
        body = "<ul><li>レビュー数・評価の条件（300件以上・★4.3以上）を満たす人気商品</li></ul>"
    who = f"<p class=who>🙋 <b>こんな人におすすめ：</b>{esc(rec['for'])}</p>" if rec.get("for") else ""
    _isp = ITEM_SPECS.get(item_key(it))  # 確認できた仕様・値段（data/item_specs.json）。あれば自動で拾った仕様より優先
    sp = "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in (_isp or it["_specs"]))
    sp = f"<table class=spec>{sp}</table>" if sp else ""
    mk = rec.get("maker")
    mkh = f"<div class=maker><b>🏢 メーカー・会社の強み</b><p>{esc(mk)}</p></div>" if mk else ""
    return f"<div class=good><b>👍 この商品ならではの強み・特長</b>{body}{who}</div>{mkh}{sp}{voices_html(it)}"


CMP_CSS = """<style>
.cmp{font-size:13px;min-width:640px}.cmp th{background:rgba(191,0,0,.07);white-space:nowrap}.cmp td{vertical-align:middle}
.effv{color:#bf0000;font-size:15px}.win{display:inline-block;margin:2px 0 0 6px;font-size:11px;font-weight:800;color:#fff;background:#bf0000;border-radius:99px;padding:0 7px}
.fb{display:inline-block;margin:1px 3px 1px 0;font-size:11px;font-weight:700;border:1px solid #0f766e;color:#0f766e;border-radius:99px;padding:0 7px}
.mini{display:inline-block;font-size:12px;font-weight:800;color:#fff!important;background:#bf0000;border-radius:99px;padding:3px 12px;text-decoration:none;white-space:nowrap}
.picks{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}.pick{background:var(--card);border:1px solid var(--line);border-left:5px solid #bf0000;border-radius:12px;padding:10px 14px;display:grid;grid-template-columns:76px 1fr;column-gap:12px;row-gap:4px;align-items:start}.pick>*{grid-column:2}.pick>.pki{grid-column:1;grid-row:1/span 4;width:76px;height:76px;object-fit:contain;background:#fff;border:1px solid #e5e7eb;border-radius:8px}
.sbtns{display:flex;flex-wrap:wrap;gap:5px}.sbtns .mini{padding:6px 12px!important;font-size:12px!important;border-radius:8px!important;box-shadow:0 2px 0 rgba(0,0,0,.18)}.mini.r{background:#bf0000!important;color:#fff!important}.mini.y{background:#d4002a!important;color:#fff!important}.mini.a{background:#ff9900!important;color:#111!important}.pick span{font-size:19px;font-weight:900;color:#bf0000;line-height:1.35}.pick b{font-size:14px;line-height:1.4}.pick a{align-self:flex-start}
.good{background:rgba(22,163,74,.07);border:1px solid rgba(22,163,74,.35);border-radius:12px;padding:8px 16px;margin:10px 0}.good ul{margin:4px 0;padding-left:1.2em}
.spec{font-size:13px;margin:8px 0}.spec th{width:8.5em;color:var(--mut);white-space:nowrap}
.scroll{overflow-x:auto}
.achip{display:inline-block;margin:3px 6px 3px 0;font-size:12px;font-weight:800;background:#fff7ed;color:#9a3412;border:1px solid #fdba74;border-radius:99px;padding:2px 10px}
.scs{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin:8px 0}.sc{background:var(--card);border:1px solid rgba(22,163,74,.35);border-radius:12px;padding:10px 14px}.sc b{display:block;color:#15803d;font-size:15px}.sc p{margin:4px 0 0;font-size:14px;line-height:1.75}
.who{margin:8px 0 2px;font-size:14px;background:rgba(245,158,11,.1);border-radius:10px;padding:6px 12px}
.maker{background:rgba(29,78,216,.06);border:1px solid rgba(29,78,216,.3);border-radius:12px;padding:8px 16px;margin:10px 0}.maker p{margin:4px 0;font-size:14px}
.voice{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 16px;margin:10px 0}
.bar{display:flex;align-items:center;gap:8px;font-size:12px}.bar span{width:2.4em;color:var(--mut)}.bar i{display:block;height:9px;border-radius:99px;background:linear-gradient(90deg,#f59e0b,#bf0000);min-width:2px}.bar em{font-style:normal;color:var(--mut)}
.gb{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px;margin-top:8px}.gb ul{margin:4px 0;padding-left:1.2em;font-size:14px}
.gtag2{display:inline-block;font-size:12px;font-weight:800;color:#fff;background:#15803d;border-radius:99px;padding:0 9px}.gtag2.bad{background:#665d55}
.rvs{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px;margin-top:8px}.rvc{border-left:4px solid #f59e0b;background:rgba(245,158,11,.07);border-radius:10px;padding:8px 12px}.rvc p{margin:4px 0;font-size:14px}
</style>"""


# ---------- 3モール（楽天・Yahoo!・Amazon）すべてにある商品だけ（2026-11-14 持ち主指定） ----------
from yahoo import Yahoo  # noqa: E402
TWO_MALL = True   # 2026-11-14：楽天＋Yahoo!（同じJAN）にある商品だけ。Amazonは確認できたら追加
CURATE_PATH = HERE / "data" / "curate_queue.json"   # 作り直し前に強み・声を書く商品
ASIN_PATH = HERE / "data" / "amazon_asin.json"      # {JAN: ASIN or "none"}（AmazonはChromeで同じJANを確認して記録）
PENDING_PATH = HERE / "data" / "amazon_pending.json"  # Amazon未確認のJAN（毎日のタスクがChromeで確認）
_YH = None


def jan_of(it):
    txt = (it.get("itemName", "") + " " + (it.get("itemCaption") or ""))
    m = re.search(r"(?:JAN|ＪＡＮ|ＪＡＮコード|JANコード)[^0-9]{0,10}(4[59]\d{11})", txt)
    if m:
        return m.group(1)
    m = re.findall(r"(?<!\d)(4[59]\d{11})(?!\d)", txt)
    return m[0] if len(set(m)) == 1 else ""


def three_mall(it):
    """同じJANがYahoo!とAmazonにもあれば、各モールの商品URLを付けて True。Amazon未確認は保留に記録して False。"""
    global _YH
    if _YH is None:
        _YH = Yahoo(json.loads((HERE / "config.json").read_text(encoding="utf-8")))
    jan = jan_of(it)
    if not jan:   # 楽天の説明にJANが無い → Yahoo!で同じ商品（型番・名前が一致）を探し、そのJANを使う
        nm = clean_name(it["itemName"])
        mt = {t.replace("-", "") for t in model_tokens(it) if len(t) >= 5}
        q = " ".join(nm.split()[:5])[:40]
        try:
            hits = _YH.search(q, results=20)
        except Exception:
            hits = []
        kt = kata_tokens(it) - DYN_GENERIC
        best = None
        for h in hits:
            if not h.get("jan") or not h["jan"].startswith(("45", "49")):
                continue
            hn = {"itemName": h["name"], "itemCaption": "", "itemCode": ":"}
            hm = {t.replace("-", "") for t in model_tokens(hn) if len(t) >= 5}
            if mt and (mt & hm):
                best = h; break
            if not mt and len(kt & (kata_tokens(hn) - DYN_GENERIC)) >= 4:
                best = h; break
        if not best:
            return False
        jan = best["jan"]
    try:
        ys = _YH.search_jan(jan)
    except Exception:
        ys = []
    if not ys:
        return False
    ys.sort(key=lambda x: (-min(x["review_count"], 50), x["price"]))
    asins = json.loads(ASIN_PATH.read_text(encoding="utf-8")) if ASIN_PATH.exists() else {}
    a = asins.get(jan)
    if not a:
        pend = json.loads(PENDING_PATH.read_text(encoding="utf-8")) if PENDING_PATH.exists() else {}
        pend[jan] = clean_name(it["itemName"])
        PENDING_PATH.write_text(json.dumps(pend, ensure_ascii=False, indent=1), encoding="utf-8")
        return False
    if a == "none":
        return False
    tag = json.loads((HERE / "config.json").read_text(encoding="utf-8")).get("amazon_tag", "")
    it["_jan"] = jan
    it["_yahoo"] = ys[0]["url"]
    it["_yahoo_price"] = ys[0]["price"]; it["_yahoo_pt"] = ys[0].get("pt_base", 0); it["_yahoo_ly"] = ys[0].get("pt_ly", 0)
    it["_amazon"] = f"https://www.amazon.co.jp/dp/{a}?tag={tag}"
    return True


FREE_MALL = True  # 2026-11-22：予算別の記事は、2モール条件なし（楽天のみの商品も可）
PRICE_CAP = {"humidifier": 1000000, "hair-dryer": 1000000, "shinmai": 12000, "musenmai": 9000, "kani": 25000, "osechi": 40000, "mineral-water": 6000, "drip-coffee": 7000}
# 予算別（価格順に並べて「◯千円台の最適」として見せる）記事：検索語を複数かけて合わせる（持ち主2026-11-22「比較というか、価格別・最適」）
TIER_KWS = {"humidifier": ["加湿器 卓上", "加湿器 スチーム", "加湿器", "加湿器 ドウシシャ", "加湿器 山善", "加湿器 アイリスオーヤマ"]}
TIER_TITLE = {"humidifier": "加湿器を予算別に選ぶ！{lo}〜{hi}のおすすめ{n}選【{y}年】どれを買う？価格帯ごとの最適な1台"}


def tier_label(price):
    price = int(price)
    return f"{price // 1000 * 1000:,}円台" if price < 10000 else f"{price // 10000}万{(price % 10000) // 1000 * 1000 // 1000 or ''}{'千' if (price % 10000) // 1000 else ''}円台"
  # 例外の上限（持ち主2026-11-22「加湿器は1.5万」。メーカー別で本体を比べるため）


def pick_two_mall(api, slug, kw, n=5):
    """Yahoo!のレビューが多い商品（JANつき）から、同じJANが楽天にもある商品を選ぶ。返り値は楽天の商品（_yahoo/_amazon付き）。"""
    global _YH
    if _YH is None:
        _YH = Yahoo(json.loads((HERE / "config.json").read_text(encoding="utf-8")))
    try:
        if slug in BRANDS:  # メーカー別：メーカーごとに検索して、1メーカー1商品（持ち主2026-11-22「加湿器はメーカー違いで」）
            hits = []
            for b in BRANDS[slug]:
                first = b.split()[0]
                for h in _YH.search(f"{b} {kw}", results=30, sort="-review_count"):
                    if first in h["name"][:60]:
                        h["_brand"] = first
                        hits.append(h)
        else:
            hits = _YH.search(kw, results=50, sort="-review_count")
    except Exception as e:
        print("Yahoo検索失敗", e); return []
    used_brand = set()
    cap = PRICE_CAP.get(slug, 9800)
    head = kw.split()[0]
    asins = json.loads(ASIN_PATH.read_text(encoding="utf-8")) if ASIN_PATH.exists() else {}
    tag = json.loads((HERE / "config.json").read_text(encoding="utf-8")).get("amazon_tag", "")
    items, seen = [], set()
    for h in hits:
        jan = h.get("jan") or ""
        if not jan.startswith(("45", "49")) or jan in seen or not (1000 <= h["price"] <= cap):
            continue
        if head not in h["name"] and head not in kw:
            continue
        fake = {"itemName": h["name"], "itemCaption": ""}
        if not fits(slug, fake) or NG_ACC.search(h["name"]) and slug in BRANDS:
            continue
        if h.get("_brand") and h["_brand"] in used_brand:
            continue
        seen.add(jan)
        try:
            r = api._get(SEARCH_URL, {"keyword": jan, "hits": 10, "sort": "-reviewCount", "availability": 1}).get("Items", [])
        except Exception:
            continue
        r = [x for x in r if int(x.get("reviewCount") or 0) >= 50 and float(x.get("reviewAverage") or 0) >= 4.0 and int(x["itemPrice"]) <= cap]
        if not r:
            continue
        it = r[0]
        if head not in it["itemName"] or same_product(it, items):
            continue
        it["_jan"] = jan; it["_yahoo"] = h["url"]; it["_yahoo_price"] = h["price"]; it["_yahoo_pt"] = h.get("pt_base", 0); it["_yahoo_ly"] = h.get("pt_ly", 0)
        a = asins.get(jan)
        if a and a != "none":
            it["_amazon"] = f"https://www.amazon.co.jp/dp/{a}?tag={tag}"
        elif not a:
            pend = json.loads(PENDING_PATH.read_text(encoding="utf-8")) if PENDING_PATH.exists() else {}
            pend[jan] = clean_name(it["itemName"]); PENDING_PATH.write_text(json.dumps(pend, ensure_ascii=False, indent=1), encoding="utf-8")
        if h.get("_brand"):
            used_brand.add(h["_brand"]); it["_brand"] = h["_brand"]
        items.append(it)
        if len(items) >= n:
            break
    return items


RANK_GENRE = {"shinmai": 201184, "kani": 110411, "osechi": 410890, "mineral-water": 201351, "drip-coffee": 506539, "humidifier": 204549, "protein": 567617, "toothpaste": 204759, "hair-oil": 568579, "hair-dryer": 502792, "drum-softener": 559647, "drum-detergent": 210182, "ceramic-heater": 212277}
RANK_KW = {"shinmai": "新米", "kani": "ズワイガニ", "osechi": "おせち", "mineral-water": "ミネラルウォーター", "drip-coffee": "ドリップコーヒー", "ceramic-heater": "セラミックヒーター", "drum-detergent": "洗濯洗剤 液体 詰め替え", "drum-softener": "柔軟剤 詰め替え", "protein": "ホエイプロテイン", "toothpaste": "歯磨き粉", "hair-oil": "ヘアオイル", "hair-dryer": "ヘアドライヤー"}  # 楽天ランキングのジャンルID（加湿器）。売れ筋比較の記事（持ち主2026-11-22「売れ筋商品比較したい」）
RANK_TITLE = {"shinmai": "新米（10kg）の売れ筋ランキング比較【{y}年】楽天・Yahoo!の人気商品{n}件を1kgあたりの値段・産地・レビューで比べて選ぶ", "kani": "ズワイガニの売れ筋ランキング比較【{y}年】楽天・Yahoo!の人気商品{n}件を100gあたりの値段・内容量・レビューで比べて選ぶ", "osechi": "おせち2027の売れ筋ランキング比較【{y}年】楽天・Yahoo!の人気商品{n}件を人数・品数・1人あたりの値段・レビューで比べて選ぶ", "mineral-water": "ミネラルウォーターの売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を1Lあたりの値段・硬度・レビューで比べて選ぶ", "drip-coffee": "ドリップコーヒーの売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を1杯あたりの値段・焙煎・レビューで比べて選ぶ", "drum-detergent": "洗濯洗剤（液体）の売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を100mlあたりの値段・香り・レビューで比べて選ぶ", "drum-softener": "柔軟剤（詰め替え）の売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を100mlあたりの値段・香り・レビューで比べて選ぶ", "toothpaste": "歯磨き粉の売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を1本あたりの値段・味・レビューで比べて選ぶ", "hair-oil": "ヘアオイルの売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を容量あたりの値段・香り・レビューで比べて選ぶ", "hair-dryer": "ドライヤーの売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を風量・重さ・レビューで比べて選ぶ", "protein": "プロテインの売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を味・溶けやすさ・レビューで比べて選ぶ", "humidifier": "加湿器の売れ筋ランキング比較【{y}年】楽天の人気上位{n}商品を価格・方式・レビューで比べて選ぶ"}


RANK_NG = {"kani": r"タラバ|福袋|抽選|訳あり|ミックス", "drum-detergent": r"ジェルボール|ボール|シート|粉末|粉|業務用|サンプル|お試し|柔軟剤|漂白|ボトルのみ|洗濯槽|クリーナー", "drum-softener": r"ビーズ|香り付け|業務用|ボトル|柔軟剤ボトル|サンプル|お試し", "toothpaste": r"セット|本入|梱|ケース|まとめ|(?<![0-9０-９])[2-9２-９]本|[1-9１-９][0-9０-９]本|(?<![0-9０-９])[2-9２-９]個|歯ブラシ|マウスウォッシュ|洗口液|フロス|入れ歯|ペット|犬|猫|子供|キッズ|こども", "hair-oil": r"セット|梱|まとめ|(?<![0-9０-９])[2-9２-９]本|詰め替え|詰替|トリートメント$|シャンプー|ブラシ|ヘアマスク|サンプル|お試し|ミニ", "hair-dryer": r"ブラシ|ノズル|フィルター|ケース|ホルダー|スタンド|ヘッド|アタッチメント|替え|カバー|収納|ミニ|携帯|折りたたみ|ペット|犬|猫|業務用|布団", "protein": r"シェイカー|ボトルのみ|ケース|サンプル|お試し|試供|小分け|スティック|ゼリー|クッキー|スープ|クレアチン|ゲイナー|福袋"}


PROD_STOP = {"ヘアオイル", "ヘアドライヤー", "ドライヤー", "プロテイン", "ホエイプロテイン", "ホワイトニング", "オイル", "the", "oil", "公式", "正規販売店", "ポイント", "ブラックフライデー", "クーポン", "送料無料", "期間限定", "ベスコス受賞", "洗い流さない", "アウトバス", "トリートメント", "ダメージ", "ケア", "マイナスイオン", "ヘアードライヤー", "ヘアドライヤー", "サロン", "ターボ", "ヘアケア", "ダイソン", "アパタイト", "ペースト", "ジェル", "ミント", "ペパーミント", "セルフホワイトニング", "ホワイトニングジェル", "ホワイトニング", "オーラルケア", "ナノテクノロジー", "フッ素", "歯磨き粉", "ハミガキ", "デンタル", "クリーム", "パウダー", "ミルク", "ライト", "スタイル", "ホワイト", "white", "whith"}


def prod_tokens(name):
    n = re.sub(r"【[^】]*】|\[[^\]]*\]|［[^］]*］", " ", name)
    n = re.sub(r"[Ａ-Ｚａ-ｚ０-９]", lambda m: chr(ord(m.group(0)) - 0xFEE0), n)
    toks = {t.lower() for t in re.findall(r"[A-Za-z]{3,}|[ァ-ヶー]{4,}", n)}
    return {t for t in toks if t not in PROD_STOP}


def prod_key(name):
    """同じ商品を別の店が売っている場合の重複判定用（名前の主なカタカナ・英字の語）。"""
    return "|".join(sorted(prod_tokens(name)))


PROD_DEDUP = {"toothpaste", "hair-oil"}  # 商品名が短く、ブランド名で同じ商品を見分けられる題材（ドライヤー等は名前が検索語だらけなので店ごとに別商品として扱う）


SOFT_BRANDS = ["アタック", "アリエール", "ボールド", "トップ", "ナノックス", "NANOX", "ウルトラ", "ハミング", "フレア", "レノア", "ソフラン", "さらさ", "ランドリン", "ラボン", "ファーファ", "エコストア", "リウェア", "ReWEAR"]
SAME_SHOP_OK = {"drum-softener", "drum-detergent"}  # 同じ店（楽天24など）が複数ブランドを売る題材は、店ではなくブランドで重複を除く


def soft_brand(name):
    for b in SOFT_BRANDS:
        if b in name:
            return {"ハミング": "フレア"}.get(b, b)
    return name[:6]


def same_prod(a, b):
    return bool(prod_tokens(a) & prod_tokens(b))


FALLBACK_MIN = {"drum-detergent": (300, 4.5), "toothpaste": (300, 4.2), "drum-softener": (300, 4.5)}


def yahoo_item(y):
    """Yahoo!ショッピングの商品を、記事の商品（楽天の形）に変換する。Yahoo!から選んだ商品用（2026-11-25 持ち主「楽天にバイアス傾きすぎ・ヤフーも使いなさい」）。"""
    price = int(y["price"]); pt = int(y.get("point") or 0)
    rate = max(1, round(pt * 100 / price)) if price else 1
    av = f"{float(y.get('review_avg') or 0):.2f}".rstrip("0").rstrip(".")
    return {"itemName": y["name"], "itemPrice": price, "pointRate": rate, "reviewCount": int(y["review_count"]), "reviewAverage": av,
            "shopName": y["shop"], "shopCode": "y:" + y["shop"], "itemCode": "yahoo:" + str(y["item_code"]).split(":", 1)[-1],
            "itemUrl": y["url"], "affiliateUrl": y["url"], "mediumImageUrls": [{"imageUrl": y["image"]}],
            "itemCaption": y.get("caption", ""), "_src": "yahoo", "_rank": None}


YAHOO_KW = {"osechi": "おせち 2027", "kani": "ズワイガニ ポーション", "shinmai": "新米 10kg"}   # 本体にYahoo!の商品も入れる記事（楽天3＋Yahoo!3）
YAHOO_MIN = {"osechi": (300, 4.0), "kani": (300, 4.0), "shinmai": (300, 4.2)}


def _dice(a, b):
    def bg(x):
        x = re.sub(r"[\s【】\[\]（）()!！★☆◆■●※/｜|…、。,，.・:：]", "", unicodedata.normalize("NFKC", x or "")).lower()
        return {x[i:i + 2] for i in range(len(x) - 1)}
    A, B = bg(a), bg(b)
    return 2 * len(A & B) / (len(A) + len(B)) if A and B else 0


# 同じブランドは1つだけ（2026-11-29 持ち主「同じメーカーから2つ紹介いらない」）
ONE_BRAND = {"osechi": ("板前魂", "博多久松", "かに処", "彩りの里", "千賀屋", "匠本舗")}


def brand_of(slug, it):
    x = it.get("itemName", "") + it.get("shopName", "")
    return next((b for b in ONE_BRAND.get(slug, ()) if b in x), None)


def pick_yahoo(slug, kw, cap, n=3, skip_shops=(), rak_items=()):
    global _YH
    if _YH is None:
        _YH = Yahoo(json.loads((HERE / "config.json").read_text(encoding="utf-8")))
    try:
        hits = _YH.search(kw, 1980, cap, results=50, sort="-review_count")
    except Exception as e:
        print("Yahoo検索失敗", e); return []
    mr, ma = YAHOO_MIN.get(slug, (100, 4.0))
    out, shops = [], set(skip_shops)
    for h in hits:
        if h["review_count"] < mr or h["review_avg"] < ma or h["price"] > cap or h["price"] < 1980:
            continue
        if slug in RANK_NG and re.search(RANK_NG[slug], h["name"]):
            continue
        if slug in REQUIRE and not re.search(REQUIRE[slug], h["name"]):
            continue
        sk = re.sub(r"\s|Yahoo!店|ヤフー店", "", h["shop"])[:6]
        if sk in shops:
            continue
        # 楽天の商品と同じ商品（名前が近く価格も近い）なら、別の商品として足さず、その商品のYahoo!ボタンにする
        _same = next((r for r in rak_items if _dice(h["name"], r["itemName"]) >= 0.5 and abs(h["price"] - int(r["itemPrice"])) <= 0.15 * int(r["itemPrice"])), None)
        if _same is not None:
            if not _same.get("_yahoo"):
                _same["_yahoo"] = h["url"]; _same["_yahoo_price"] = h["price"]; _same["_yahoo_pt"] = h.get("pt_base", 0); _same["_yahoo_ly"] = h.get("pt_ly", 0)
            continue
        it = yahoo_item(h)
        if not item_key(it) or any(item_key(it) == item_key(x) for x in out):
            continue
        b = brand_of(slug, it)
        if b and any(brand_of(slug, x) == b for x in list(rak_items) + out):
            continue
        shops.add(sk); out.append(it)
        if len(out) >= n:
            break
    return out


def pick_ranking(api, slug, genre, cap, n=6):
    """楽天の売れ筋ランキング（今日）の上位から、価格が上限以内・レビュー300件以上・評価4.0以上の商品を、順位の高い順に最大n個。"""
    data = api._get(RANKING_URL_, {"genreId": genre})
    ranked = []
    for x in data.get("Items", []):
        i = x.get("Item", x)
        ranked.append((int(i.get("rank") or 99), i))
    ranked.sort(key=lambda t: t[0])
    items = []
    for rank, i in ranked:
        if int(i.get("itemPrice") or 0) > cap or int(i.get("reviewCount") or 0) < 300 or float(i.get("reviewAverage") or 0) < 4.0:
            continue
        if re.search(r"加湿器用|加湿機用|交換フィルター|交換用|洗浄剤|温湿度計|精製水|詰め替え", i["itemName"]) and slug == "humidifier":
            continue  # 付属品・消耗品は本体ではない
        if slug in RANK_NG and re.search(RANK_NG[slug], i["itemName"]):
            continue
        try:
            r = api._get(SEARCH_URL, {"itemCode": i["itemCode"], "hits": 1, "availability": 1}).get("Items", []) \
                or api._get(SEARCH_URL, {"itemCode": i["itemCode"], "hits": 1}).get("Items", []) \
                or api._get(SEARCH_URL, {"keyword": re.sub(r"[【】\[\]（）()]", " ", i["itemName"])[:60], "shopCode": i["itemCode"].split(":")[0], "hits": 5}).get("Items", [])
            r = [x for x in r if x.get("itemCode") == i["itemCode"]]  # 同じ商品だけ（別の商品に差し替えない）
        except Exception:
            continue
        if not r or any(item_key(x) == item_key(r[0]) or (slug not in SAME_SHOP_OK and x.get("shopCode") == r[0].get("shopCode")) or (slug in SAME_SHOP_OK and soft_brand(x["itemName"]) == soft_brand(r[0]["itemName"])) or (slug in PROD_DEDUP and same_prod(x["itemName"], r[0]["itemName"])) for x in items):
            continue  # 売れ筋は店ごとに別の商品として扱う（名前が似ていても重複にしない）
        r[0]["_rank"] = rank
        items.append(r[0])
        if len(items) >= n:
            break
    if len(items) < n:  # ランキングの商品が足りないときは、同じジャンルの人気順（楽天標準）から、レビューの多い商品で補う
        try:
            pool = api._get(SEARCH_URL, {"keyword": RANK_KW.get(slug, ""), "genreId": genre, "sort": "standard", "maxPrice": cap, "hits": 30, "availability": 1}).get("Items", [])
        except Exception:
            pool = []
        pool.sort(key=lambda x: -int(x.get("reviewCount") or 0))
        for x in pool:
            if len(items) >= n:
                break
            _mr, _ma = FALLBACK_MIN.get(slug, (1000, 4.3))
            if int(x.get("reviewCount") or 0) < _mr or float(x.get("reviewAverage") or 0) < _ma or int(x["itemPrice"]) > cap:
                continue
            if slug in RANK_NG and re.search(RANK_NG[slug], x["itemName"]):
                continue
            if any(item_key(y) == item_key(x) or (slug not in SAME_SHOP_OK and y.get("shopCode") == x.get("shopCode")) or (slug in SAME_SHOP_OK and soft_brand(y["itemName"]) == soft_brand(x["itemName"])) or (slug in PROD_DEDUP and same_prod(y["itemName"], x["itemName"])) for y in items):
                continue
            x["_rank"] = None
            items.append(x)
    for it in items:
        _mo = MALL_OVERRIDE.get(item_key(it))  # 人の目で品番を確かめたYahoo!（data/mall_override.json）
        if _mo and _mo.get("yahoo_url"):
            it["_jan"] = _mo.get("jan") or ""; it["_yahoo"] = _mo["yahoo_url"]; it["_yahoo_price"] = _mo["yahoo_price"]
            it["_yahoo_pt"] = _mo.get("yahoo_pt", 0); it["_yahoo_ly"] = _mo.get("yahoo_ly", 0)
        else:
            attach_yahoo(api, it)
        if _mo and _mo.get("amazon_url"):
            it["_amazon"] = _mo["amazon_url"]
    return items


def pick_free(api, slug, kws, cap, n=6):
    """モール条件なし（持ち主2026-11-22「モール条件は解除、Amazonも」）：楽天の人気商品から、価格帯がばらけるように選ぶ。
    Yahoo!・Amazonは、同じ商品が見つかったときだけボタンを付ける（attach_yahoo）。"""
    pool = []
    for k in kws:
        for pg in (1, 2):
            try:
                pool += api._get(SEARCH_URL, {"keyword": k, "hits": 30, "page": pg, "sort": "-reviewCount", "maxPrice": cap, "availability": 1}).get("Items", [])
            except Exception:
                break
    head = kws[0].split()[0]
    cands = []
    for it in pool:
        if int(it.get("reviewCount") or 0) < 100 or float(it.get("reviewAverage") or 0) < 4.0 or not (1000 <= int(it["itemPrice"]) <= cap):
            continue
        if head not in it["itemName"] or not fits(slug, it) or same_product(it, cands):
            continue
        cands.append(it)
    cands.sort(key=lambda x: -int(x["reviewCount"]))
    items = []
    for it in cands:
        pr = int(it["itemPrice"])
        if any(abs(pr - int(x["itemPrice"])) < 0.3 * max(pr, int(x["itemPrice"])) for x in items):
            continue  # 価格帯がかぶる商品は入れない
        items.append(it)
        if len(items) >= n:
            break
    for it in items:
        attach_yahoo(api, it)
    items.sort(key=lambda x: int(x["itemPrice"]))
    return items


def buy_box(it):
    """商品ごとの「買えるストア」ボタン。同じ商品が確認できたストアだけ。ポイント（倍率・pt）と、実質価格が安いほうに「おトク」の印。"""
    rp, rr = int(it["itemPrice"]), int(it.get("pointRate") or 1)
    rpt = rp * rr // 100
    yp, ypt = int(it.get("_yahoo_price") or 0), int(it.get("_yahoo_pt") or 0)
    reff, yeff = rp - rpt, (yp - ypt if yp else 0)
    low = "y" if yp and yeff < reff else "r"
    def b(cls, url, name, price, pt):
        tag = "<em>おトク</em>" if cls == low and yp and reff != yeff else ""
        return (f"<a class={cls} href='{esc(url)}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(short(it, 30))}を{name}で見る'>"
                f"<span class=sn>{name}{tag}</span><small>{price}</small><small class=pt>{pt}</small></a>")
    if it.get("_src") == "yahoo":
        _az = b("a", it["_amazon"], "Amazon", "価格はAmazonで確認", "ポイントはAmazonで確認") if it.get("_amazon") else ""
        return (f"<div class=buybox><p class=bbh>この商品を買えるストア（{2 if _az else 1}）<span>ポイントはLINEヤフーのアカウント連携でもらえる分を含む通常分。キャンペーンで増えることがあります。価格・在庫・ポイントはストアの表示が最新です</span></p>\n"
                f"<p class=btns><a class=y href='{esc(it['affiliateUrl'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(short(it, 30))}をYahoo!で見る'>"
                f"<span class=sn>Yahoo!ショッピング</span><small>¥{rp:,}〜</small><small class=pt>ポイント{rr}%（+{rpt:,}pt）</small></a>{_az}</p></div>\n")
    bs = b("r", it["affiliateUrl"], "楽天市場", f"¥{rp:,}〜", f"ポイント{rr}倍（+{rpt:,}pt）")
    if it.get("_yahoo"):
        yr = round(ypt * 100 / yp) if yp else 0
        yly = int(it.get("_yahoo_ly") or 0)
        if ypt:
            ytxt = f"ポイント{yr}%（+{ypt:,}pt）" + (f"＋連携で+{yly:,}pt" if yly else "")
        elif yly:
            ytxt = f"+{yly:,}pt（{round(yly * 100 / yp)}%・連携時）"
        else:
            ytxt = "ポイントはストアで確認"
        bs += b("y", it["_yahoo"], "Yahoo!ショッピング", f"¥{yp:,}〜", ytxt)
    if it.get("_amazon"):
        bs += b("a", it["_amazon"], "Amazon", "価格はAmazonで確認", "ポイントはAmazonで確認")
    n = 1 + bool(it.get("_yahoo")) + bool(it.get("_amazon"))
    return (f"<div class=buybox><p class=bbh>この商品を買えるストア（{n}）<span>ポイントは各ストアの通常分（Yahoo!はLINEヤフーのアカウント連携でもらえる分）。キャンペーンで増えることがあります。価格・在庫・ポイントはストアの表示が最新です</span></p>"
            f"<p class=btns>{bs}</p></div>\n")


def store_btns(it, cls="mini"):
    """楽天・Yahoo!・Amazon（同じ商品が確認できたストアだけ）の小さいボタン。"""
    nm = esc(short(it, 30))
    if it.get("_src") == "yahoo":
        return f"<span class=sbtns><a class='{cls} y' href='{esc(it['affiliateUrl'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{nm}をYahoo!で見る'>Yahoo!</a>" + (f"<a class='{cls} a' href='{esc(it['_amazon'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{nm}をAmazonで見る'>Amazon</a>" if it.get("_amazon") else "") + "</span>"
    b = f"<a class='{cls} r' href='{esc(it['affiliateUrl'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{nm}を楽天で見る'>楽天</a>"
    if it.get("_yahoo"):
        b += f"<a class='{cls} y' href='{esc(it['_yahoo'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{nm}をYahoo!で見る'>Yahoo!</a>"
    if it.get("_amazon"):
        b += f"<a class='{cls} a' href='{esc(it['_amazon'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{nm}をAmazonで見る'>Amazon</a>"
    return f"<span class=sbtns>{b}</span>"


def attach_yahoo(api, it):
    """今の楽天の商品と「同じ商品」をYahoo!で探す。Yahoo!のJANで楽天を検索し、同じ楽天の商品（itemCode一致）が出てきたときだけ同じ商品とみなす。"""
    global _YH
    if it.get("_yahoo"):
        return True
    if _YH is None:
        _YH = Yahoo(json.loads((HERE / "config.json").read_text(encoding="utf-8")))
    q = re.sub(r"[【】\[\]（）()!！★☆◆■●※/｜|]", " ", clean_name(it["itemName"]))
    q = " ".join(q.split()[:6])[:60]
    try:
        hits = _YH.search(q, results=20, sort="-review_count")
    except Exception:
        return False
    tried = set()
    for h in hits:
        jan = h.get("jan") or ""
        if not jan.startswith(("45", "49")) or jan in tried:
            continue
        tried.add(jan)
        if len(tried) > 4:
            break
        try:
            rs = api._get(SEARCH_URL, {"keyword": jan, "hits": 30, "availability": 1}).get("Items", [])
        except Exception:
            continue
        if not any(r.get("itemCode") == it.get("itemCode") for r in rs):
            continue
        try:
            ys = [y for y in _YH.search_jan(jan) if y["review_count"] > 0] or _YH.search_jan(jan)
        except Exception:
            ys = [h]
        ys.sort(key=lambda x: (-min(x["review_count"], 50), x["price"]))
        it["_jan"] = jan; it["_yahoo"] = ys[0]["url"]; it["_yahoo_price"] = ys[0]["price"]; it["_yahoo_pt"] = ys[0].get("pt_base", 0); it["_yahoo_ly"] = ys[0].get("pt_ly", 0)
        asins = json.loads(ASIN_PATH.read_text(encoding="utf-8")) if ASIN_PATH.exists() else {}
        a = asins.get(jan)
        if a and a != "none":
            tag = json.loads((HERE / "config.json").read_text(encoding="utf-8")).get("amazon_tag", "")
            it["_amazon"] = f"https://www.amazon.co.jp/dp/{a}?tag={tag}"
        elif not a:
            pend = json.loads(PENDING_PATH.read_text(encoding="utf-8")) if PENDING_PATH.exists() else {}
            pend[jan] = clean_name(it["itemName"]); PENDING_PATH.write_text(json.dumps(pend, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    return False


MALL_OVERRIDE = json.loads((HERE / "data" / "mall_override.json").read_text(encoding="utf-8")) if (HERE / "data" / "mall_override.json").exists() else {}
CURATED_SLUGS = {"room-shoes", "mens-wallet", "toilet-paper-bulk", "air-purifier", "kotatsu", "wireless-earphones", "mobile-battery", "pet-sheet", "electric-toothbrush", "body-scale", "electric-kettle", "coffee-maker", "circulator", "hot-carpet", "futon-dryer", "dishwasher-detergent", "electric-shaver", "electric-blanket", "cleansing-oil", "toothpaste", "water-filter-cartridge", "wearable-blanket", "hair-dryer", "hair-iron", "hand-blender"}  # 商品を人の目で選んだ記事（自動選びをしない）


def current_items(api, slug):
    """いま公開中の記事の商品（強み・声が記入済み）を、楽天から取り直し、Yahoo!/Amazonの同じ商品をつける。"""
    f = HERE / "data" / "article_items" / f"{slug}.json"
    if not f.exists():
        return []
    out = []
    for d in json.loads(f.read_text(encoding="utf-8")):
        if d.get("src") == "yahoo":   # Yahoo!から選んだ商品（検索して、同じキーの商品を取り直す）
            global _YH
            if _YH is None:
                _YH = Yahoo(json.loads((HERE / "config.json").read_text(encoding="utf-8")))
            _yi = None
            for _q in (d.get("q") or d["name"][:40], d["name"][:40]):
                for _try in range(3):   # Yahoo!APIが一時的に失敗することがあるので再試行
                    try:
                        for _h in _YH.search(_q, results=40, sort="-review_count"):
                            _x = yahoo_item(_h)
                            if item_key(_x) == d["key"]:
                                _yi = _x; break
                        break
                    except Exception:
                        time.sleep(2)
                if _yi:
                    break
            if _yi:
                if d.get("asin"):   # 人の目で同じ型番と確かめた Amazon の商品番号
                    _yi["_asin"] = d["asin"]
                    _yi["_amazon"] = f"https://www.amazon.co.jp/dp/{d['asin']}?tag={json.loads((HERE / 'config.json').read_text(encoding='utf-8')).get('amazon_tag', '')}"
                out.append(_yi)
            else:
                print("     Yahoo!で見つからない", d["key"])
            continue
        shop = d["key"].split("/")[0]
        q = " ".join([w for w in re.sub(r"[【】\[\]（）()!！★☆◆■●※/｜|…]", " ", d["name"]).split() if len(w) > 1][:4])  # 1文字の語は楽天の検索がエラーになる
        it = None
        _dnf = HERE / "data" / "item_display_names.json"   # 商品名で見つからないときは、表示名の最初の2語でも探す（2026-11-27）
        _dq = " ".join(re.sub(r"[+（）()]", " ", (json.loads(_dnf.read_text(encoding="utf-8")) if _dnf.exists() else {}).get(d["key"], "")).split()[:2])
        for kw in [k for k in (q, " ".join(q.split()[:2]), _dq) if k]:
            try:
                r = api._get(SEARCH_URL, {"keyword": kw, "shopCode": shop, "hits": 30}).get("Items", [])
            except Exception:
                r = []
            it = next((x for x in r if item_key(x) == d["key"]), None)
            if it:
                break
        if not it:
            print("     見つからない", d["key"])
            continue
        _mo = MALL_OVERRIDE.get(d["key"])  # 人の目で同じ商品・同じ量と確かめた Yahoo!/Amazon（data/mall_override.json）
        if _mo:
            it["_jan"] = _mo["jan"]; it["_yahoo"] = _mo["yahoo_url"]; it["_yahoo_price"] = _mo["yahoo_price"]
            it["_yahoo_pt"] = _mo.get("yahoo_pt", 0); it["_yahoo_ly"] = _mo.get("yahoo_ly", 0)
            _a = (json.loads(ASIN_PATH.read_text(encoding="utf-8")) if ASIN_PATH.exists() else {}).get(_mo["jan"])
            if _a and _a != "none":
                it["_amazon"] = f"https://www.amazon.co.jp/dp/{_a}?tag={json.loads((HERE / 'config.json').read_text(encoding='utf-8')).get('amazon_tag', '')}"
        attach_yahoo(api, it)
        print(f"     {clean_name(it['itemName'])[:24]}  Yahoo:{'○' if it.get('_yahoo') else '×'} Amazon:{'○' if it.get('_amazon') else '×'}")
        out.append(it)
    return out


N_ITEMS = 5   # 比較記事の商品数（2026-11-25 持ち主「比較記事は5商品にしようか。あんまり多いのもあれだし」）


def trim_n(items, n=N_ITEMS):
    """商品を n 件に絞る。レビューの多い順に残すが、楽天・Yahoo!の両方がある記事では、それぞれ最低2件は残す。元の並びは変えない。"""
    if len(items) <= n:
        return items
    ys = [x for x in items if x.get("_src") == "yahoo"]
    rs = [x for x in items if x.get("_src") != "yahoo"]
    keep = []
    if ys and rs:
        for grp in (ys, rs):
            keep += sorted(grp, key=lambda x: -int(x.get("reviewCount") or 0))[:2]
    rest = sorted([x for x in items if not any(x is k for k in keep)], key=lambda x: -int(x.get("reviewCount") or 0))
    keep += rest[: n - len(keep)]
    return [x for x in items if any(x is k for k in keep)]


def add_pins(api, slug, items):
    """人が指定した商品を、決めた順番に必ず入れる（data/article_pins.json。2026-11-28 加湿器にパナソニック）。同じ順番の自動選びの商品と入れ替える。"""
    f = HERE / "data" / "article_pins.json"
    if not f.exists():
        return items
    for pin in json.loads(f.read_text(encoding="utf-8")).get(slug, []):
        if any(item_key(x) == pin["key"] for x in items):
            continue
        shop = pin["key"].split("/")[0]
        got = api._get(SEARCH_URL, {"keyword": pin["keyword"], "shopCode": shop, "hits": 10}).get("Items", [])
        hit = next((x for x in got if item_key(x) == pin["key"]), None)
        if not hit:
            raise SystemExit(f"{slug}：指定の商品が見つからない {pin['key']}（data/article_pins.json）")
        attach_yahoo(api, hit)
        i = pin.get("pos", len(items)) - 1
        items = items[:i] + [hit] + items[i + 1:]
    return items


def make(api, topic, head):
    global _SLUG
    slug, kw, label, tips, genre = topic
    _SLUG = slug
    items, shops = [], set()
    if TWO_MALL and slug in CURATED_SLUGS:
        items = current_items(api, slug)
        if len(items) < 3:
            return None
        _dn = HERE / "data" / "item_display_names.json"   # 見出し・表に出す短い商品名（人の目で決めたもの）
        _dn = json.loads(_dn.read_text(encoding="utf-8")) if _dn.exists() else {}
        for it in items:
            if item_key(it) in _dn:
                it["_orig_name"] = it["itemName"]; it["itemName"] = _dn[item_key(it)]
    elif slug in RANK_GENRE:
        items = pick_ranking(api, slug, RANK_GENRE[slug], PRICE_CAP.get(slug, 9800))
        items = add_pins(api, slug, items)
        if slug in YAHOO_KW:   # 楽天3＋Yahoo!3（楽天に偏らない）
            _r3 = items[:3]
            _y3 = pick_yahoo(slug, YAHOO_KW[slug], PRICE_CAP.get(slug, 9800), n=3, skip_shops=[re.sub(r"\s", "", x.get("shopName", ""))[:6] for x in _r3], rak_items=_r3)
            items = sorted(_r3 + _y3, key=lambda x: -int(x["reviewCount"]))
        R = json.loads(REVIEWS_PATH.read_text(encoding="utf-8")) if REVIEWS_PATH.exists() else {}
        need = [it for it in items if not _cur_ok(R, it)]
        if need:
            q = json.loads(CURATE_PATH.read_text(encoding="utf-8")) if CURATE_PATH.exists() else {}
            q[slug] = [{"key": item_key(it), "jan": it.get("_jan"), "name": clean_name(it["itemName"]),
                        "url": (it["itemUrl"] if it.get("_src") == "yahoo" else "https://item.rakuten.co.jp/" + item_key(it) + "/"), "src": it.get("_src", "rakuten"), "price": it["itemPrice"], "shop": it.get("shopName", ""), "rank": it.get("_rank")} for it in need]
            CURATE_PATH.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"   {slug}: 強み・声が未記入の商品 {len(need)} 件 → data/curate_queue.json（記入後に作り直す）")
            items = [it for it in items if it not in need]
        if len(items) < 3:
            return None
    elif slug in TIER_KWS and FREE_MALL:
        items = pick_free(api, slug, ["加湿器"] + TIER_KWS[slug][:2], PRICE_CAP.get(slug, 9800), n=8)
        for k in TIER_KWS[slug]:  # 2モールで確認できる商品も候補に入れる
            for it in pick_two_mall(api, slug, k, n=8):
                if not same_product(it, items):
                    items.append(it)
        items.sort(key=lambda x: -int(x["reviewCount"]))
        _sel = []
        for it in items:  # 価格帯がかぶらないように、レビューの多い順に最大6つ
            pr = int(it["itemPrice"])
            if not any(abs(pr - int(x["itemPrice"])) < 0.15 * max(pr, int(x["itemPrice"])) for x in _sel):
                _sel.append(it)
        items = sorted(_sel[:6], key=lambda x: int(x["itemPrice"]))
        R = json.loads(REVIEWS_PATH.read_text(encoding="utf-8")) if REVIEWS_PATH.exists() else {}
        need = [it for it in items if not _cur_ok(R, it)]
        if need:
            q = json.loads(CURATE_PATH.read_text(encoding="utf-8")) if CURATE_PATH.exists() else {}
            q[slug] = [{"key": item_key(it), "jan": it.get("_jan"), "name": clean_name(it["itemName"]),
                        "url": re.sub(r"\?.*", "", it.get("itemUrl", ""))} for it in need]
            CURATE_PATH.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"   {slug}: 強み・声が未記入の商品 {len(need)} 件 → data/curate_queue.json（記入後に作り直す）")
            items = [it for it in items if it not in need]
        if len(items) < 3:
            return None
    elif TWO_MALL and slug in TIER_KWS:
        seen_jan = set()
        for k in TIER_KWS[slug]:
            for it in pick_two_mall(api, slug, k, n=8):
                if it.get("_jan") not in seen_jan and not same_product(it, items):
                    seen_jan.add(it.get("_jan")); items.append(it)
        items.sort(key=lambda x: int(x["itemPrice"]))
        R = json.loads(REVIEWS_PATH.read_text(encoding="utf-8")) if REVIEWS_PATH.exists() else {}
        items = [it for it in items if _cur_ok(R, it)] if len(items) else items
        if len(items) < 3:
            return None
    elif TWO_MALL:
        items = pick_two_mall(api, slug, kw)
        if len(items) < 3:
            items = current_items(api, slug)
            if len(items) < 3:
                return None
        # 品質ゲート：全商品に「強み（unique）・こんな人に（for）・ユーザーの声（dist）」が書けてから作り直す（浅いページは出さない）
        R = json.loads(REVIEWS_PATH.read_text(encoding="utf-8")) if REVIEWS_PATH.exists() else {}
        need = [it for it in items if not _cur_ok(R, it)]
        if need:
            q = json.loads(CURATE_PATH.read_text(encoding="utf-8")) if CURATE_PATH.exists() else {}
            q[slug] = [{"key": item_key(it), "jan": it.get("_jan"), "name": clean_name(it["itemName"]),
                        "url": re.sub(r"\?.*", "", it.get("itemUrl", ""))} for it in need]
            CURATE_PATH.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"   {slug}: 強み・声が未記入の商品 {len(need)} 件 → data/curate_queue.json（記入後に作り直す）。いまは記入済みの今の商品で作る")
            items = current_items(api, slug)
            if len(items) < 3:
                return None
    if TWO_MALL:
        pass
    elif slug in BRANDS:
        for b in BRANDS[slug]:
            r = api._get(SEARCH_URL, {"keyword": f"{b} {kw}", "hits": 20, "sort": "-reviewCount", "maxPrice": 9800, "availability": 1})
            first = b.split()[-1] if b.split()[-1] not in ("ドルツ",) else b.split()[0]
            for it in r.get("Items", []):
                name = it["itemName"]
                if not any(w in name for w in b.split()) or not ok(it, 50, 4.0, acc=True) or int(it["itemPrice"]) < 2500 or it["shopCode"] in shops:
                    continue
                it["_brand"] = b.split()[0]; shops.add(it["shopCode"]); items.append(it); break
            if len(items) >= 5:
                break
    else:
        pool = []
        for pg in (1, 2, 3):
            try:
                pool += api._get(SEARCH_URL, {"keyword": kw, "hits": 30, "page": pg, "sort": "-reviewCount", "maxPrice": 9800, "availability": 1}).get("Items", [])
            except Exception:
                break
        df = {}
        for it in pool:
            for t in kata_tokens(it):
                if not t.startswith("ID:"):
                    df[t] = df.get(t, 0) + 1
        DYN_GENERIC.clear()
        DYN_GENERIC.update(t for t, n in df.items() if n >= max(4, len(pool) * 0.12))
        for it in pool:
            if not ok(it) or it["shopCode"] in shops or not fits(slug, it) or same_product(it, items):
                continue
            shops.add(it["shopCode"])
            items.append(it)
            if len(items) >= 5:
                break
    items = trim_n(items)
    if len(items) < 3:
        return None
    today = datetime.date.today().strftime("%Y/%m/%d")
    title = f"{label}のおすすめ{len(items)}選【{datetime.date.today().year}年】{TITLE_HINT.get(slug, '選び方と人気商品を比較')}"
    if slug in RANK_TITLE:
        title = RANK_TITLE[slug].format(n=len(items), y=datetime.date.today().year)
    elif slug in TIER_TITLE:
        title = TIER_TITLE[slug].format(lo=tier_label(items[0]["itemPrice"]), hi=tier_label(items[-1]["itemPrice"]), n=len(items), y=datetime.date.today().year)
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", head, count=1, flags=re.S)
    head = head.replace("</head>", CMP_CSS + "</head>", 1) if "</head>" in head else head + CMP_CSS
    CUR_SLUG[0] = slug
    table, pk = compare_html(items)
    if slug in CMP_IMG:
        table = add_table_images(table, items)
        head = head.replace("</head>", CMP_IMG_CSS + "</head>", 1)
    # 説明文（検索結果で押されやすいよう、具体的な数字を入れる）
    _d = datetime.date.today()
    _st = "楽天・Yahoo!・Amazon" if any(it.get("_amazon") for it in items) else ("楽天・Yahoo!" if any(it.get("_yahoo") for it in items) else "楽天")
    _cheap = min(it["_eff"] for it in items)
    _most = max(int(it["reviewCount"]) for it in items)
    _desc = (f"【{_d.month}/{_d.day}更新】{label}のおすすめ{len(items)}商品を{_st}の実質価格（価格−ポイント）で比較。"
             f"実質¥{_cheap:,}〜、レビュー最多は{_most:,}件。商品ごとの強み・読者の声・選び方のポイントつき。")
    head = re.sub(r'<meta name=description content="[^"]*">', f'<meta name=description content="{esc(_desc)}">', head, count=1)
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{label}のおすすめ", "numberOfItems": len(items),
          "itemListElement": [{"@type": "ListItem", "position": n, "name": clean_name(it["itemName"]), "url": f"https://totalyamanote.jp/articles/{slug}.html#item{n}"} for n, it in enumerate(items, 1)]}
    head = head.replace("</head>", "<script type=application/ld+json>" + json.dumps(ld, ensure_ascii=False) + "</script></head>", 1)
    dump = [{"key": item_key(it), "name": clean_name(it.get("_orig_name") or it["itemName"]), "shop": it["shopName"], "price": it["itemPrice"], "reviews": it["reviewCount"],
             "avg": it["reviewAverage"], "feats": it["_feats"], "specs": it["_specs"], "caption": re.sub(r"\s+", " ", clean_caption(it.get("itemCaption", "")))[:900],
             **({"src": "yahoo", "q": " ".join(clean_name(it["itemName"]).split()[:6])} if it.get("_src") == "yahoo" else {}), **({"asin": it["_asin"]} if it.get("_asin") else {})} for it in items]
    (HERE / "data" / "article_items").mkdir(exist_ok=True)
    _ai = HERE / "data" / "article_items" / f"{slug}.json"
    try:
        _old_n = len(json.loads(_ai.read_text(encoding="utf-8"))) if _ai.exists() else 0
    except Exception:
        _old_n = 0
    # 人の目で選んだ記事は、商品が減る（一時的な取得失敗）ときは元の一覧を上書きしない
    if not (slug in CURATED_SLUGS and len(dump) < _old_n):
        _ai.write_text(json.dumps(dump, ensure_ascii=False, indent=1), encoding="utf-8")
    parts = []
    for i, it in enumerate(items, 1):
        nm = clean_name(it['itemName'])
        if it.get("_brand") and it["_brand"] not in nm[:24]:
            nm = f"{it['_brand']}｜{nm}"
        if slug in RANK_GENRE:
            nm = (f"【楽天{it['_rank']}位・{datetime.date.today():%-m/%-d}調べ】" if it.get("_rank") else ("【Yahoo!で人気】" if it.get("_src") == "yahoo" else "【楽天で人気】")) + nm
        elif slug in TIER_KWS:
            nm = f"【{tier_label(it['itemPrice'])}】{nm}"
        parts.append(f"<h2 id=item{i}>{i}. {esc(nm)}</h2>\n{block(it)}\n{item_detail(it)}\n"
                     f"<p class=note>ショップ：{esc(it['shopName'])}。サイズ・種類・数量で価格が変わる場合があります。購入前に、商品ページで、種類ごとの価格と内容を確認してください。</p>\n"
                     + buy_box(it))
    tips_html = "".join(f"<p>・{esc(t)}</p>" for t in tips)
    # よくある質問（記事のデータだけで答える・FAQPage構造化データつき）
    _ch = min(items, key=lambda x: x["_eff"]); _mo = max(items, key=lambda x: int(x["reviewCount"]))
    _both = [x for x in items if x.get("_yahoo") and x.get("_yahoo_price")]
    _yc = [x for x in _both if int(x["_yahoo_price"]) - int(x.get("_yahoo_pt") or 0) < x["_eff"]]
    qa = ([] if slug in NO_CHEAP else [(f"{label}で、いちばん安いのはどれ？",
           f"{today}時点の実質価格（価格−ポイント）では、{short(_ch, 40)}の¥{_ch['_eff']:,}〜がいちばん安いです。価格とポイントは毎朝変わるので、購入前に商品ページで確認してください。")]) + [
          (f"{label}で、いちばん選ばれているのは？",
           f"この記事の中では、{short(_mo, 40)}がレビュー{int(_mo['reviewCount']):,}件（★{_mo['reviewAverage']}）でいちばん多いです。"),
          ("楽天とYahoo!ショッピング、どっちで買うのがおトク？",
           (f"同じ商品が両方にある{len(_both)}商品のうち、{today}時点で実質価格がYahoo!のほうが安いのは{len(_yc)}商品、楽天のほうが安い（または同じ）のは{len(_both) - len(_yc)}商品でした。"
            "Yahoo!のポイントはLINEヤフーのアカウント連携でもらえる分を含みます。各商品の「この商品を買えるストア」で、安いほうに「おトク」の印を付けています。")
           if _both else "この記事の商品は、楽天の価格・ポイントで比べています。各商品の「この商品を買えるストア」から確認できます。"),
          (f"{label}の選び方のポイントは？", "".join(f"{t}。" if not t.endswith("。") else t for t in tips))]
    _faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    faq_html = ("<h2>よくある質問</h2>" + "".join(f"<div class=box><p><b>Q. {esc(q)}</b></p><p>A. {esc(a)}</p></div>" for q, a in qa)
                + "<script type=application/ld+json>" + json.dumps(_faq_ld, ensure_ascii=False) + "</script>")
    _mixed = any(x.get("_src") == "yahoo" or (slug in ("hair-iron", "hand-blender", "futon-dryer", "hot-carpet", "circulator", "coffee-maker", "electric-kettle", "body-scale", "electric-toothbrush", "mobile-battery", "wireless-earphones", "kotatsu", "air-purifier") and x.get("_yahoo")) for x in items)
    _aff = "楽天アフィリエイトとバリューコマース（Yahoo!ショッピング）" if _mixed else "楽天アフィリエイト"
    _mallname = "楽天・Yahoo!ショッピング" if _mixed else "楽天"
    if slug in ("hand-blender", "futon-dryer", "hot-carpet", "circulator", "coffee-maker", "electric-kettle", "body-scale", "electric-toothbrush", "mobile-battery", "wireless-earphones", "kotatsu", "air-purifier") and any(x.get("_amazon") for x in items):
        _aff += "・Amazonアソシエイト（Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています）"
    if any(x.get("_amazon") for x in items) and "適格販売" not in _aff:   # Amazonのボタンがある記事は、必ず収入の表示を入れる
        if any(x.get("_yahoo") for x in items) and "バリューコマース" not in _aff:
            _aff += "とバリューコマース（Yahoo!ショッピング）"
        _aff += "・Amazonアソシエイト（Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています）"
    body = f"""<body><main>
<p class=pr>【PR】この記事は{_aff}を利用しています。価格・ポイント・レビュー数は{today}時点のものです。</p>
<h1>{esc(title)}</h1>
<p>{esc(label)}の比較です。この記事では、{_mallname}の公開データ（レビュー数・評価・価格）で、レビューが多い商品を並べました。</p>
<p>※選び方・比べ方は「<a href='../compare-method.html'>比較のしかた</a>」にまとめています。商品ページの表記と、{_mallname}のレビュー数・評価をもとにまとめています。価格・種類は変わるので、購入前に商品ページで確認してください。</p>
<h2>比較表（{today}時点）</h2>
<!--cmp-->{table}<!--/cmp-->
<p class=note>「特徴」は各商品ページの説明文の表記から拾っています。最安・レビュー最多・評価No.1は、この記事の{len(items)}商品の中での比較です。</p>
<h2>目的別のおすすめ</h2>
<div class=picks>{pk}</div>
<h2>1つずつ詳しく（いいところ・仕様）</h2>
{''.join(parts)}{faq_html}
<p class=note>価格・ポイント・レビューは、{today}時点です。</p>
</main></body></html>"""
    out_dir = (HERE / "drafts" / "preview" / "articles") if DRAFT else (SITE / "articles")
    out_dir.mkdir(parents=True, exist_ok=True)
    if True:  # 全記事：「よかった声」の箇条書きは出さない（持ち主2026-11-22）
        body = re.sub(r"<div class=gb>.*?</ul></div></div>", "", body, flags=re.S)
    html_out = keep_titles(out_dir / f"{slug}.html", head + body)
    (out_dir / f"{slug}.html").write_text(html_out, encoding="utf-8")
    return title, len(items)


def keep_titles(path, new):
    """作り直すときは、公開中の短い題名・見出し・共有用の題名を残す（2026-11-25 持ち主「比較記事のタイトルはシンプルに」。作り直しで長い題名に戻さない）。レビュー欄の見た目の指定は1回だけにする。"""
    css = re.findall(r"<style id=prvcss>.*?</style>", new, re.S)
    if len(css) > 1:
        first = new.index(css[0]) + len(css[0])
        new = new[:first] + new[first:].replace(css[0], "")
    if not path.exists():
        return new
    old = path.read_text(encoding="utf-8")
    for pat in (r"<title>.*?</title>", r"<h1>.*?</h1>", r'<meta property=og:title content="[^"]*">'):
        a, b = re.search(pat, old, re.S), re.search(pat, new, re.S)
        if a and b:
            new = new[:b.start()] + a[0] + new[b.end():]
    return new


def link_related():
    """全記事の内部リンク（文脈リンク＋「関連する記事」カード＋ほかの比較記事）。中身は data/related.json、処理は gen_hub.apply_related（2026-11-16 から共通化）。"""
    import gen_hub
    gen_hub.apply_related()


DRAFT = False  # --draft：site/ に出さず drafts/preview/articles/ に作る（持ち主が見てから公開。2026-11-22）


def main():
    global DRAFT
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", action="store_true", help="下書き：drafts/preview/ に作る。台帳・内部リンクは触らない")
    ap.add_argument("--only", default="", help="この slug だけ作る")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--rebuild", action="store_true", help="作成済みの記事を、比較表つきで作り直す（週1回）")
    a = ap.parse_args()
    DRAFT = a.draft
    api = Rakuten(load_config(HERE))
    head_src = (SITE / "articles" / "toilet-cleaning.html").read_text(encoding="utf-8")
    head = head_src[: head_src.index("<body>")]
    done = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else {}
    made = 0
    for t in TOPICS:
        if made >= a.n:
            break
        if a.rebuild:
            if a.only and t[0] != a.only:
                continue
            if t[0] in done and not done[t[0]].get("skipped"):
                res = make(api, t, head)
                print("作り直し", t[0], res[0] if res else "（商品が足りないので据え置き）")
            continue
        if a.only and t[0] != a.only:
            continue
        if (t[0] in done and not (DRAFT and a.only and done[t[0]].get("skipped"))) or (SITE / "articles" / f"{t[0]}.html").exists():  # 見送り済みの題材も、名指しの下書きなら作る
            continue
        res = make(api, t, head)
        if res and DRAFT:
            made += 1
            print("下書き", t[0], res[0])
            continue
        if res:
            done[t[0]] = {"title": res[0], "items": res[1], "date": datetime.date.today().isoformat()}
            made += 1
            print("作成", t[0], res[0])
        else:
            print("商品が足りないので見送り", t[0])
    if DRAFT:
        print(f"{made} 本の下書き → drafts/preview/articles/")
        return
    REG.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
    link_related()
    print(f"{made} 本作成")


if __name__ == "__main__":
    main()
