# -*- coding: utf-8 -*-
"""
SEO用 静的ページ生成スクリプト（粗大ごみナビ）

cities/*/​*_v2.json から以下を生成する:
  - city/{cityId}.html   … 市区別ランディングページ（全品目の料金表つき）
  - area/{prefCode}.html … 都道府県別の対応市区インデックス
  - area/index.html      … 全国の対応エリア一覧
  - sitemap.xml          … 上記を含めて全面再生成

データ更新後は毎回このスクリプトを再実行すること:
  python gen_seo_pages.py
"""
import json, os, sys, glob, html, re

sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = 'https://sodaigomi-navi.com'
SITE_NAME = '粗大ごみナビ'
GA_ID = 'G-4KRRV4LLLH'
ROOT = os.path.dirname(os.path.abspath(__file__))

PREF_NAMES = {
    '01':'北海道','02':'青森県','03':'岩手県','04':'宮城県','05':'秋田県','06':'山形県','07':'福島県',
    '08':'茨城県','09':'栃木県','10':'群馬県','11':'埼玉県','12':'千葉県','13':'東京都','14':'神奈川県',
    '15':'新潟県','16':'富山県','17':'石川県','18':'福井県','19':'山梨県','20':'長野県',
    '21':'岐阜県','22':'静岡県','23':'愛知県','24':'三重県',
    '25':'滋賀県','26':'京都府','27':'大阪府','28':'兵庫県','29':'奈良県','30':'和歌山県',
    '31':'鳥取県','32':'島根県','33':'岡山県','34':'広島県','35':'山口県',
    '36':'徳島県','37':'香川県','38':'愛媛県','39':'高知県',
    '40':'福岡県','41':'佐賀県','42':'長崎県','43':'熊本県','44':'大分県','45':'宮崎県','46':'鹿児島県','47':'沖縄県',
}
REGIONS = [
    ('北海道・東北', ['01','02','03','04','05','06','07']),
    ('関東', ['08','09','10','11','12','13','14']),
    ('中部', ['15','16','17','18','19','20','21','22','23']),
    ('近畿', ['24','25','26','27','28','29','30']),
    ('中国', ['31','32','33','34','35']),
    ('四国', ['36','37','38','39']),
    ('九州・沖縄', ['40','41','42','43','44','45','46','47']),
]
# 区市ガイドのブログ記事があるcityId → blog/{slug}-sodaigomi-guide.html
BLOG_GUIDE_MAP = {
    '13121':'adachi','13118':'arakawa','13105':'bunkyo','12100':'chiba','13101':'chiyoda',
    '13102':'chuo','13123':'edogawa','40130':'fukuoka','13201':'hachioji','22130':'hamamatsu',
    '34100':'hiroshima','13119':'itabashi','13122':'katsushika','14130':'kawasaki','13117':'kita',
    '40100':'kitakyushu','28100':'kobe','13108':'koto','43100':'kumamoto','26100':'kyoto',
    '13110':'meguro','13103':'minato','23100':'nagoya','13114':'nakano','13120':'nerima',
    '15100':'niigata','33100':'okayama','27100':'osaka','13111':'ota','14150':'sagamihara',
    '11100':'saitama','27140':'sakai','01100':'sapporo','04100':'sendai','13112':'setagaya',
    '13113':'shibuya','13109':'shinagawa','13104':'shinjuku','22100':'shizuoka','13115':'suginami',
    '13107':'sumida','13106':'taito','13116':'toshima','14100':'yokohama',
}

GOJUON = ['あ','か','さ','た','な','は','ま','や','ら','わ','特']
POPULAR_KEYWORDS = [
    'ソファ','ベッド','マットレス','タンス','布団','自転車','テーブル','椅子',
    '本棚','食器棚','カーペット','電子レンジ','ストーブ','扇風機','掃除機','ベビーカー',
]

def esc(s):
    return html.escape(str(s), quote=True) if s is not None else ''

def fee_str(fee):
    if isinstance(fee, (int, float)) and fee > 0:
        return f'{int(fee):,}円'
    if isinstance(fee, str) and fee.strip():
        return esc(fee)
    return '—'

def kana_order(item):
    k = item.get('k') or ['']
    key = k[0] if k else ''
    try:
        gi = GOJUON.index(key)
    except ValueError:
        gi = len(GOJUON)
    return (gi, item.get('n', ''))

# GitHub PagesはHTTPレスポンスヘッダーを設定できないため、CSPはmetaタグで配信する
# （frame-ancestors等ヘッダー専用ディレクティブは_headersに残置＝Cloudflare移行時に有効化）
CSP_META = ("default-src 'self'; "
            "script-src 'self' https://www.clarity.ms https://scripts.clarity.ms 'unsafe-inline' https://www.googletagmanager.com https://www.google-analytics.com; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self' https://*.google-analytics.com https://*.analytics.google.com "
            "https://www.googletagmanager.com https://stats.g.doubleclick.net "
            "https://mreversegeocoder.gsi.go.jp https://zipcloud.ibsnet.co.jp "
            "https://api.web3forms.com https://script.google.com https://script.googleusercontent.com "
            "https://*.clarity.ms https://c.bing.com https://www.google.com https://*.g.doubleclick.net; "
            "base-uri 'self'; form-action 'self' https://api.web3forms.com; object-src 'none'")

def head_common(title, desc, canonical_path, og_type='website'):
    url = BASE_URL + canonical_path
    return f'''<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<meta http-equiv="Content-Security-Policy" content="{CSP_META}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:image" content="{BASE_URL}/ogp.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{BASE_URL}/ogp.png">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA_ID}');</script>'''

CSS = '''<style>
:root{--p:#34C759;--pd:#28A745;--pl:#F0FBF4;--bg:#F4F6FB;--card:#fff;--t1:#1C1C1E;--t2:#636366;--t3:#8E8E93;--b:#E5E5EA;--sh:0 2px 12px rgba(0,0,0,.06);--r:14px}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Noto Sans JP",sans-serif;background:var(--bg);color:var(--t1);line-height:1.7;font-size:15px}
.wrap{max-width:720px;margin:0 auto;padding:0 16px 40px}
header.site{background:var(--p);padding:12px 16px}
header.site a{color:#fff;font-weight:800;font-size:16px;text-decoration:none}
.crumb{font-size:12px;color:var(--t3);padding:12px 0;overflow-x:auto;white-space:nowrap}
.crumb a{color:var(--t2);text-decoration:none}
.crumb a:hover{color:var(--p)}
h1{font-size:21px;line-height:1.4;margin:6px 0 10px}
h2{font-size:17px;margin:28px 0 10px;padding-left:10px;border-left:4px solid var(--p)}
.lead{color:var(--t2);font-size:14px;margin-bottom:14px}
.note{font-size:12px;color:var(--t3);margin-top:8px}
.cta{display:block;background:var(--p);color:#fff;text-align:center;font-weight:700;padding:14px;border-radius:12px;text-decoration:none;margin:16px 0;box-shadow:var(--sh)}
.cta:hover{background:var(--pd)}
.card{background:var(--card);border-radius:var(--r);box-shadow:var(--sh);padding:16px;margin-bottom:14px}
table{width:100%;border-collapse:collapse;background:var(--card);border-radius:var(--r);overflow:hidden;box-shadow:var(--sh);font-size:14px}
th,td{padding:9px 12px;border-bottom:1px solid var(--b);text-align:left;vertical-align:top;word-break:break-word;overflow-wrap:anywhere}
th{background:var(--pl);font-size:13px;white-space:nowrap}
td.fee{white-space:nowrap;font-weight:700;color:var(--pd)}
tr:last-child td{border-bottom:none}
.item-note{display:block;font-size:11px;color:var(--t3);font-weight:400}
details{background:var(--card);border-radius:var(--r);box-shadow:var(--sh);padding:12px 16px;margin-bottom:10px}
summary{font-weight:700;cursor:pointer;font-size:14px}
details p{margin-top:8px;font-size:14px;color:var(--t2)}
.links{display:flex;flex-wrap:wrap;gap:8px}
.links a{background:var(--card);border:1px solid var(--b);border-radius:20px;padding:6px 14px;font-size:13px;color:var(--t1);text-decoration:none}
.links a:hover{border-color:var(--p);color:var(--pd)}
.pref-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.pref-grid a{background:var(--card);border-radius:10px;padding:10px 12px;font-size:14px;text-decoration:none;color:var(--t1);box-shadow:var(--sh)}
.pref-grid a:hover{color:var(--pd)}
.pref-grid .cnt{font-size:11px;color:var(--t3);display:block}
.pref-grid .soon{background:#EEE;color:var(--t3);border-radius:10px;padding:10px 12px;font-size:14px}
footer.site{margin-top:36px;padding-top:18px;border-top:1px solid var(--b);font-size:12px;color:var(--t3)}
footer.site nav{display:flex;flex-wrap:wrap;gap:6px 14px;margin-bottom:10px}
footer.site a{color:var(--t2);text-decoration:none}
footer.site a:hover{color:var(--p)}
.disclaimer{background:var(--card);border-radius:var(--r);padding:12px 14px;font-size:11px;color:var(--t3);line-height:1.8;margin-bottom:14px}
.blog-link{display:block;background:var(--pl);color:var(--pd);text-align:center;font-weight:700;padding:12px;border-radius:12px;text-decoration:none;margin:16px 0;font-size:14px}
.blog-link:hover{background:var(--p);color:#fff}
.pr-list{padding:4px 0}
.pr-item{padding:12px 16px;border-bottom:1px solid var(--b)}
.pr-item:last-child{border-bottom:none}
.pr-item a{color:var(--t1);font-weight:700;font-size:14px;text-decoration:none}
.pr-item a:hover{color:var(--pd)}
.pr-item span{color:var(--t1);font-weight:700;font-size:14px}
.pr-meta{font-size:12px;color:var(--t3);margin-top:2px}
.tblwrap{overflow-x:auto;-webkit-overflow-scrolling:touch;border-radius:var(--r)}
.tblwrap table{min-width:520px}
.steps{padding-left:22px;font-size:14px}
.steps li{margin:6px 0}
.facts{padding-left:20px;font-size:14px}
.facts li{margin:4px 0}
</style>
<script src="/analytics-events.js" defer></script>'''

FOOTER_DISCLAIMER = '掲載している料金・申込方法は各自治体の公式情報をもとに作成していますが、改定等により実際と異なる場合があります。お申し込み前に必ず各自治体の公式情報をご確認ください。'

def site_footer():
    return f'''<footer class="site">
<div class="disclaimer">{FOOTER_DISCLAIMER}</div>
<nav>
<a href="/">料金検索アプリ</a>
<a href="/area/">対応エリア一覧</a>
<a href="/blog/">お役立ち記事</a>
<a href="/sponsor.html">掲載パートナー募集</a>
<a href="/about.html">運営者情報</a>
<a href="/privacy.html">プライバシーポリシー</a>
<a href="/disclaimer.html">免責事項</a>
</nav>
<div>© 2026 株式会社テラデザイン</div>
</footer>'''

def load_pop_data():
    """data/cities_*.json（cities_kana_addition.json除く）から id -> {pop, rank} を集約"""
    pop_data = {}
    for path in sorted(glob.glob(os.path.join(ROOT, 'data', 'cities_*.json'))):
        if 'kana_addition' in path:
            continue
        try:
            with open(path, encoding='utf-8') as f:
                d = json.load(f)
        except Exception:
            continue
        for c in d.get('cities', []):
            cid = c.get('id')
            if cid and c.get('pop'):
                pop_data[cid] = {'pop': c['pop'], 'rank': c.get('rank', '')}
    return pop_data

POP_DATA = load_pop_data()

RANK_LABEL = {'A': '地域の中心都市', 'B': '中規模の都市', 'C': '地域に根ざした市区町村'}

def area_intro_html(c, others):
    info = POP_DATA.get(c['id'])
    parts = []
    if info and info.get('pop'):
        pop_man = info['pop'] / 10000
        pop_txt = f'{pop_man:.1f}万人'.replace('.0万人', '万人')
        rank_label = RANK_LABEL.get(info.get('rank'), '')
        parts.append(f"{esc(c['name'])}は{esc(c['pref'])}に属し、人口はおよそ{pop_txt}です。" + (f"{rank_label}として知られています。" if rank_label else ''))
    if others:
        neighbor_names = '・'.join(esc(x['name']) for x in others[:3])
        parts.append(f"同じ{esc(c['pref'])}内では{neighbor_names}などの粗大ごみ料金も掲載しています。")
    if not parts:
        return ''
    return f'<p class="lead">{"".join(parts)}</p>'

def load_cities():
    cities = []
    for path in sorted(glob.glob(os.path.join(ROOT, 'cities', '*', '*_v2.json'))):
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            print(f'  [skip] parse error: {path}: {e}')
            continue
        city = data.get('city') or {}
        # items はトップレベル or city 内蔵の2形式がある（app.js normalizeCityData と同等）
        items = data.get('items') or city.get('items') or []
        if not city.get('id') or not city.get('name') or not items:
            print(f'  [skip] missing city/items: {path}')
            continue
        cities.append({
            'id': city['id'],
            'name': city['name'],
            'pref_code': city['id'][:2],
            'pref': city.get('prefecture') or PREF_NAMES.get(city['id'][:2], ''),
            'dataVersion': city.get('dataVersion', ''),
            'rules': city.get('rules') or {},
            'items': items,
            'uncollectible': data.get('uncollectible') or city.get('uncollectible') or [],
        })
    # 同一IDの重複は最初のものを採用
    seen, uniq = set(), []
    for c in cities:
        if c['id'] in seen:
            continue
        seen.add(c['id'])
        uniq.append(c)
    return uniq

def popular_items(items):
    picked, used = [], set()
    for kw in POPULAR_KEYWORDS:
        for it in items:
            name = it.get('n', '')
            if kw in name and name not in used and isinstance(it.get('fee'), (int, float)) and it['fee'] > 0:
                picked.append(it)
                used.add(name)
                break
        if len(picked) >= 12:
            break
    return picked

def load_pr_listings(cid):
    path = os.path.join(ROOT, 'pr', f'{cid}.json')
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return []
    if data.get('sponsored'):
        return [data['sponsored']]
    return data.get('listings') or []

def pr_section_html(cid, name):
    listings = [b for b in load_pr_listings(cid) if b.get('name')]
    if not listings:
        return ''
    items = ''.join(
        f'''<div class="pr-item"><a href="{esc(b['url'])}" target="_blank" rel="noopener">{esc(b['name'])}</a>
<div class="pr-meta">{esc(b.get('category',''))}{f" ・ {esc(b['note'])}" if b.get('note') else ''}{f" ・ {esc(b['address'])}" if b.get('address') else ''}</div></div>'''
        if b.get('url') else
        f'''<div class="pr-item"><span>{esc(b['name'])}</span>
<div class="pr-meta">{esc(b.get('category',''))}{f" ・ {esc(b['note'])}" if b.get('note') else ''}{f" ・ {esc(b['address'])}" if b.get('address') else ''}</div></div>'''
        for b in listings
    )
    return f'''<h2>{esc(name)}の地元リサイクルショップ・不用品買取店</h2>
<div class="card pr-list">{items}</div>'''

def blog_link_html(cid, name):
    slug = BLOG_GUIDE_MAP.get(cid)
    if not slug:
        return ''
    return f'''<a class="blog-link" href="/blog/{slug}-sodaigomi-guide.html">📖 {esc(name)}の粗大ごみ完全ガイド記事を読む →</a>'''

def fee_range(items):
    fees = [it['fee'] for it in items if isinstance(it.get('fee'), (int, float)) and it['fee'] > 0]
    if not fees:
        return None, None
    return int(min(fees)), int(max(fees))

def build_faq(c, fmin, fmax):
    r = c['rules']
    qa = []
    if fmin is not None:
        example = ''
        pops = popular_items(c['items'])[:2]
        if pops:
            example = '例えば' + '、'.join(f"{p['n']}は{fee_str(p['fee'])}" for p in pops) + 'です。'
        qa.append((f"{c['name']}の粗大ごみ処分はいくらかかりますか？",
                   f"品目により{fmin:,}円〜{fmax:,}円です。{example}最新の料金は{c['name']}の公式サイトでご確認ください。"))
    if r.get('applicationMethod'):
        qa.append((f"{c['name']}の粗大ごみはどうやって申し込みますか？", r['applicationMethod']))
    if r.get('selfCarryIn'):
        qa.append((f"{c['name']}では粗大ごみの持ち込み処分はできますか？", r['selfCarryIn']))
    if r.get('paymentMethod'):
        qa.append((f"{c['name']}の粗大ごみ処理券はどこで買えますか？", r['paymentMethod']))
    return qa[:4]

def city_page(c, pref_cities):
    cid, name, pref = c['id'], c['name'], c['pref']
    r = c['rules']
    items = sorted(c['items'], key=kana_order)
    n_items = len(items)
    fmin, fmax = fee_range(items)
    ver = c['dataVersion']

    title = f'{name}の粗大ごみ処分料金一覧・出し方・申込み方法｜{SITE_NAME}'
    range_txt = f'{fmin:,}円〜{fmax:,}円' if fmin is not None else ''
    desc = f'{pref}{name}の粗大ごみ処分料金を品目別に掲載（全{n_items}品目{"・" + range_txt if range_txt else ""}）。申込み先・処理券の購入方法・持ち込み可否・出し方のルールをまとめています。'
    # 同じ市の重複ページは、品目数の多い正規ページへ canonical を向ける
    path = f"/city/{c.get('canonical_id') or cid}.html"

    faq = build_faq(c, fmin, fmax)

    # JSON-LD
    breadcrumb = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": pref, "item": f"{BASE_URL}/area/{c['pref_code']}.html"},
            {"@type": "ListItem", "position": 3, "name": name, "item": BASE_URL + path},
        ],
    }
    webpage = {
        "@context": "https://schema.org", "@type": "WebPage",
        "name": title, "description": desc, "url": BASE_URL + path,
        "inLanguage": "ja", "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": BASE_URL + "/"},
        "publisher": {"@type": "Organization", "name": "株式会社テラデザイン"},
    }
    faq_ld = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faq
        ],
    } if faq else None

    ld_blocks = ''.join(
        f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
        for ld in [breadcrumb, webpage] + ([faq_ld] if faq_ld else [])
    )

    # 基本情報テーブル
    info_rows = []
    info_fields = [
        ('粗大ごみの定義', r.get('definition')),
        ('申込み方法', r.get('applicationMethod')),
        ('電話番号', r.get('contact')),
        ('受付時間', r.get('hours')),
        ('年末年始の申込み', r.get('yearEndNote')),
        ('ネット受付', r.get('internetHours')),
        ('支払い方法', r.get('paymentMethod')),
        ('出し方（収集）', r.get('collectionMethod')),
        ('持ち込み処分', r.get('selfCarryIn')),
        ('料金の仕組み', r.get('pointSystemNote')),
    ]
    for label, val in info_fields:
        if val:
            info_rows.append(f'<tr><th>{esc(label)}</th><td>{esc(val)}</td></tr>')
    if r.get('websiteUrl'):
        info_rows.append(f'<tr><th>公式サイト</th><td><a href="{esc(r["websiteUrl"])}" target="_blank" rel="noopener">{esc(name)}の粗大ごみページ ↗</a></td></tr>')
    info_table = f'<table>{"".join(info_rows)}</table>' if info_rows else ''

    # 人気品目
    pops = popular_items(items)
    pop_html = ''
    if pops:
        rows = ''.join(
            f'<tr><td>{esc(p["n"])}</td><td class="fee">{fee_str(p.get("fee"))}</td></tr>'
            for p in pops
        )
        pop_html = f'''<h2>{esc(name)}でよく検索される品目の手数料</h2>
<table><tr><th>品目</th><th>手数料</th></tr>{rows}</table>'''

    # 全品目テーブル
    all_rows = []
    for it in items:
        note = f'<span class="item-note">{esc(it["note"])}</span>' if it.get('note') else ''
        m = esc(it.get('m', ''))
        all_rows.append(f'<tr><td>{esc(it.get("n",""))}{note}</td><td class="fee">{fee_str(it.get("fee"))}</td><td>{m}</td></tr>')
    all_table = f'''<table><tr><th>品目</th><th>手数料</th><th>出し方</th></tr>{"".join(all_rows)}</table>'''

    # 収集できないもの
    unc_html = ''
    unc_parts = []
    if c['uncollectible']:
        # dict形式（{n, reason}）と文字列形式の両方に対応
        unc_rows = []
        for u in c['uncollectible']:
            if isinstance(u, dict):
                unc_rows.append(f'<tr><td>{esc(u.get("n",""))}</td><td>{esc(u.get("reason",""))}</td></tr>')
            else:
                unc_rows.append(f'<tr><td colspan="2">{esc(u)}</td></tr>')
        unc_parts.append(f'<table><tr><th>品目</th><th>理由・処分方法</th></tr>{"".join(unc_rows)}</table>')
    if r.get('nonCollectibleNote'):
        unc_parts.append(f'<p class="note">{esc(r["nonCollectibleNote"])}</p>')
    if unc_parts:
        unc_html = f'<h2>{esc(name)}で収集できないもの</h2>' + ''.join(unc_parts)

    # FAQ
    faq_html = ''
    if faq:
        blocks = ''.join(
            f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>'
            for q, a in faq
        )
        faq_html = f'<h2>よくある質問（{esc(name)}の粗大ごみ）</h2>{blocks}'

    # 同一都道府県の内部リンク
    others = [x for x in pref_cities if x['id'] != cid and x['name'] != name][:12]
    rel_html = ''
    if others:
        links = ''.join(f'<a href="/city/{x["id"]}.html">{esc(x["name"])}</a>' for x in others)
        rel_html = f'''<h2>{esc(pref)}のほかの市区を調べる</h2>
<div class="links">{links}<a href="/area/{c['pref_code']}.html"><strong>{esc(pref)}の対応市区一覧 →</strong></a></div>'''

    ver_note = f'※ 掲載内容は{esc(ver)}時点の情報です。' if ver else ''
    lead_app = r.get('applicationMethod', '')
    lead_app_short = (lead_app[:40] + '…') if len(lead_app) > 40 else lead_app
    blog_link = blog_link_html(cid, name)
    pr_html = pr_section_html(cid, name)
    others_for_intro = sorted((x for x in pref_cities if x['id'] != cid and x['name'] != name),
                              key=lambda x: (abs(int(x['id']) - int(cid)), x['id']))[:3]
    intro_html = area_intro_html(c, others_for_intro)

    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
{head_common(title, desc, path, 'article')}
{ld_blocks}{CSS}
</head>
<body>
<header class="site"><a href="/">🗑️ {SITE_NAME}</a></header>
<div class="wrap">
<nav class="crumb"><a href="/">トップ</a> › <a href="/area/{c['pref_code']}.html">{esc(pref)}</a> › {esc(name)}</nav>
<h1>{esc(pref)}{esc(name)}の粗大ごみ処分料金・出し方</h1>
<p class="lead">{esc(name)}の粗大ごみ処分手数料を全{n_items}品目掲載しています。{f'手数料は品目により{range_txt}です。' if range_txt else ''}{f'申込みは{esc(lead_app_short)}。' if lead_app_short else ''}{ver_note}</p>
<a class="cta" href="/?city={cid}">🔍 品目を検索して料金を合計する（無料アプリ）</a>
{blog_link}
{intro_html}
<h2>{esc(name)}の粗大ごみ 申込み・出し方の基本情報</h2>
{info_table}
{pop_html}
<h2>{esc(name)}の粗大ごみ処分手数料 全品目一覧（{n_items}品目）</h2>
{all_table}
<p class="note">{FOOTER_DISCLAIMER}</p>
{unc_html}
{faq_html}
{pr_html}
<a class="cta" href="/?city={cid}">📱 {esc(name)}の料金をアプリで検索する</a>
{rel_html}
{site_footer()}
</div>
</body>
</html>'''

AREA_COMPARE = [('ソファ', 'ソファ類'), ('ベッド', 'ベッド類'), ('自転車', '自転車'), ('布団', '布団類')]
NET_WORDS = ('インターネット', 'ネット', 'Web', 'WEB', 'ウェブ', 'LINE', 'オンライン', '電子申請')

def kw_range(items, kw):
    fees = [int(it['fee']) for it in items
            if kw in it.get('n', '') and '乾燥機' not in it.get('n', '')
            and isinstance(it.get('fee'), (int, float)) and it['fee'] > 0]
    return (min(fees), max(fees)) if fees else None

def yen_range(lo, hi):
    return f'{lo:,}円' if lo == hi else f'{lo:,}〜{hi:,}円'

def has_net(r):
    if r.get('webApplicationUrl'):
        return True
    txt = f"{r.get('applicationMethod', '')} {r.get('internetHours', '')}"
    return any(w in txt for w in NET_WORDS)

def carry_text(r):
    t = (r.get('selfCarryIn') or '').strip()
    if not t or t == '要確認':
        return ''
    t = re.split(r'[。\n]', t)[0]
    return t if len(t) <= 34 else t[:33] + '…'

def ver_label(ver):
    m = re.fullmatch(r'(\d{4})-(\d{2})', ver or '')
    return f'{m.group(1)}年{int(m.group(2))}月' if m else ''

def area_page(pref_code, pref_name, pref_cities):
    n = len(pref_cities)
    title = f'{pref_name}の粗大ごみ処分料金一覧（{n}市区対応）｜{SITE_NAME}'
    path = f'/area/{pref_code}.html'

    # ---- 集計（すべて掲載データから算出） ----
    rows = []
    for c in pref_cities:
        fmin, fmax = fee_range(c['items'])
        rows.append({
            'c': c, 'fmin': fmin, 'fmax': fmax,
            'net': has_net(c['rules']), 'carry': carry_text(c['rules']),
            'kw': {kw: kw_range(c['items'], kw) for kw, _ in AREA_COMPARE},
        })
    total_items = sum(len(c['items']) for c in pref_cities)
    mins = [r['fmin'] for r in rows if r['fmin'] is not None]
    maxs = [r['fmax'] for r in rows if r['fmax'] is not None]
    pmin, pmax = (min(mins), max(maxs)) if mins else (None, None)
    n_net = sum(1 for r in rows if r['net'])
    n_carry = sum(1 for r in rows if r['carry'])
    vers = sorted({c['dataVersion'] for c in pref_cities if ver_label(c['dataVersion'])})
    if not vers:
        ver_txt = ''
    elif len(vers) == 1:
        ver_txt = f'{ver_label(vers[0])}時点'
    else:
        ver_txt = f'{ver_label(vers[0])}〜{ver_label(vers[-1])}時点'

    range_txt = f'{pmin:,}円〜{pmax:,}円' if pmin is not None else ''
    desc = (f'{pref_name}の粗大ごみ処分料金を{n}市区・計{total_items:,}品目掲載。'
            + (f'手数料は品目により{range_txt}。' if range_txt else '')
            + 'ソファ・ベッド・自転車・布団の市区別料金、ネット受付や持ち込みの案内を一覧で比べられます。')

    # ---- 県内の傾向（品目別） ----
    kw_stats = []
    for kw, label in AREA_COMPARE:
        rs = [r['kw'][kw] for r in rows if r['kw'][kw]]
        if not rs:
            continue
        kw_stats.append((kw, label, min(v[0] for v in rs), max(v[1] for v in rs), len(rs)))
    facts_html = ''
    if kw_stats:
        facts = ''.join(
            f'<li><strong>{esc(label)}</strong>：{yen_range(lo, hi)}（{k}市区に掲載。サイズや種類により区分が分かれます）</li>'
            for _, label, lo, hi, k in kw_stats
        )
        facts_html = (f'<h2>{esc(pref_name)}のよく出る品目の料金の幅</h2>\n'
                      f'<ul class="facts">{facts}</ul>\n'
                      '<p class="note">同じ品目でも、市区やサイズの区分によって手数料は変わります。下の表で市区ごとの金額を確認できます。</p>')

    # ---- 表1: 市区別の基本比較 ----
    t1 = ''.join(
        f'<tr><td><a href="/city/{r["c"]["id"]}.html">{esc(r["c"]["name"])}</a></td>'
        f'<td>{len(r["c"]["items"])}品目</td>'
        f'<td class="fee">{yen_range(r["fmin"], r["fmax"]) if r["fmin"] is not None else "—"}</td>'
        f'<td>{"あり" if r["net"] else "—"}</td>'
        f'<td>{esc(r["carry"]) if r["carry"] else "—"}</td></tr>\n'
        for r in rows
    )
    table1 = (f'<h2>{esc(pref_name)}の市区別 粗大ごみ手数料・申込みの比較</h2>\n'
              '<div class="tblwrap"><table>\n'
              '<tr><th>市区</th><th>掲載品目</th><th>手数料の幅</th><th>ネット受付の記載</th><th>持ち込みの案内</th></tr>\n'
              f'{t1}</table></div>\n'
              '<p class="note">「—」は、当サイトの掲載データに記載がないことを示します（受付がないという意味ではありません）。最新の受付方法は各市区の公式情報でご確認ください。</p>')

    # ---- 表2: 品目別の市区比較 ----
    used = [(kw, label) for kw, label, *_ in kw_stats]
    table2 = ''
    if used:
        head = ''.join(f'<th>{esc(label)}</th>' for _, label in used)
        body = ''.join(
            f'<tr><td><a href="/city/{r["c"]["id"]}.html">{esc(r["c"]["name"])}</a></td>'
            + ''.join(f'<td class="fee">{yen_range(*r["kw"][kw]) if r["kw"][kw] else "—"}</td>' for kw, _ in used)
            + '</tr>\n'
            for r in rows if any(r['kw'][kw] for kw, _ in used)
        )
        labels = '・'.join(label for _, label in used)
        table2 = (f'<h2>{esc(pref_name)}の品目別 料金比較（{esc(labels)}）</h2>\n'
                  '<div class="tblwrap"><table>\n'
                  f'<tr><th>市区</th>{head}</tr>\n'
                  f'{body}</table></div>\n'
                  '<p class="note">各市区の掲載品目のうち、品目名に該当する語を含むものの最小〜最大の手数料です。全品目の料金は市区名から確認できます。</p>')

    # ---- ガイド記事 ----
    guides = [(c, BLOG_GUIDE_MAP[c['id']]) for c in pref_cities if c['id'] in BLOG_GUIDE_MAP]
    guides_html = ''
    if guides:
        gl = ''.join(f'<a href="/blog/{slug}-sodaigomi-guide.html">{esc(c["name"])}の粗大ごみガイド</a>' for c, slug in guides)
        guides_html = f'<h2>{esc(pref_name)}の市区別ガイド記事</h2>\n<div class="links">{gl}</div>'

    # ---- FAQ（掲載データから作成） ----
    qa = []
    if pmin is not None:
        qa.append((f'{pref_name}の粗大ごみの処分料金はいくらですか？',
                   f'当サイトに掲載している{pref_name}の{n}市区では、品目により{range_txt}です。手数料は市区ごとに決められているため、お住まいの市区のページでご確認ください。'))
    sofa = next((x for x in kw_stats if x[0] == 'ソファ'), None)
    if sofa:
        ex = [r for r in sorted(rows, key=lambda r: -len(r['c']['items'])) if r['kw']['ソファ']][:2]
        ex_txt = '、'.join(f"{r['c']['name']}は{yen_range(*r['kw']['ソファ'])}" for r in ex)
        qa.append((f'{pref_name}でソファを粗大ごみに出すといくらかかりますか？',
                   f'掲載している{sofa[4]}市区では{yen_range(sofa[2], sofa[3])}です。例えば{ex_txt}です。サイズ（1人用・2人用以上など）で区分が分かれる市区があります。'))
    if n_carry:
        qa.append((f'{pref_name}で粗大ごみを処理施設へ持ち込める市区はありますか？',
                   f'掲載データでは{n}市区のうち{n_carry}市区に持ち込みの案内があります。予約の要否や受付日時は市区ごとに異なるため、上の比較表と各市区の公式情報でご確認ください。'))
    if n_net:
        qa.append((f'{pref_name}で粗大ごみをインターネットで申し込める市区はありますか？',
                   f'掲載データでは{n}市区のうち{n_net}市区にネット受付の記載があります。記載のない市区も、受付を始めている場合があるため公式情報をご確認ください。'))
    faq_html = ''
    if qa:
        faq_html = f'<h2>{esc(pref_name)}の粗大ごみ よくある質問</h2>\n' + ''.join(
            f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in qa)

    breadcrumb = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "対応エリア一覧", "item": BASE_URL + "/area/"},
            {"@type": "ListItem", "position": 3, "name": pref_name, "item": BASE_URL + path},
        ],
    }
    itemlist = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": title, "description": desc, "url": BASE_URL + path, "inLanguage": "ja",
        "publisher": {"@type": "Organization", "name": "株式会社テラデザイン", "url": BASE_URL + "/about.html"},
    }
    lds = [breadcrumb, itemlist]
    if qa:
        lds.append({
            "@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa],
        })
    ld_blocks = ''.join(
        f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
        for ld in lds
    )
    links = ''.join(
        f'<a href="/city/{c["id"]}.html">{esc(c["name"])}<span class="cnt">{len(c["items"])}品目掲載</span></a>'
        for c in pref_cities
    )
    lead = (f'{esc(pref_name)}の粗大ごみ処分手数料を、{n}市区・計{total_items:,}品目掲載しています。'
            + (f'手数料は品目により{range_txt}です。' if range_txt else '')
            + (f'ネット受付の記載がある市区は{n_net}市区です。' if n_net else '')
            + (f'処理施設への持ち込みの案内がある市区は{n_carry}市区です。' if n_carry else '')
            + (f'（{ver_txt}の掲載データ）' if ver_txt else ''))
    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
{head_common(title, desc, path)}
{ld_blocks}{CSS}
</head>
<body>
<header class="site"><a href="/">🗑️ {SITE_NAME}</a></header>
<div class="wrap">
<nav class="crumb"><a href="/">トップ</a> › <a href="/area/">対応エリア一覧</a> › {esc(pref_name)}</nav>
<h1>{esc(pref_name)}の粗大ごみ処分料金・出し方（{n}市区対応）</h1>
<p class="lead">{lead}</p>
<a class="cta" href="/">🔍 アプリで品目を検索する（無料）</a>
<h2>{esc(pref_name)}の対応市区一覧</h2>
<div class="pref-grid">{links}</div>
<p class="note">未対応の市区町村は順次追加しています。</p>
{facts_html}
{table1}
{table2}
<h2>粗大ごみを出すまでの基本の流れ</h2>
<ol class="steps">
<li>お住まいの市区の受付窓口（電話・ネットなど）へ申し込み、品目ごとの手数料と収集日を確認します。</li>
<li>手数料分の処理券（シール）を、取扱店などで購入します。</li>
<li>処理券に受付番号や氏名など指定の内容を記入し、品目の見える位置に貼ります。</li>
<li>収集日の指定時刻までに、指定された場所へ出します。</li>
</ol>
<p class="note">申込み方法・支払い方法・出す時刻は市区ごとに異なります。各市区のページに個別の内容をまとめています。</p>
{guides_html}
{faq_html}
<p class="note">{FOOTER_DISCLAIMER}</p>
{site_footer()}
</div>
</body>
</html>'''

def area_index(by_pref):
    total = sum(len(v) for v in by_pref.values())
    title = f'全国の対応エリア一覧（{total}市区）｜{SITE_NAME}'
    desc = f'{SITE_NAME}が対応する全国{total}市区の一覧です。都道府県を選ぶと、市区町村別の粗大ごみ処分料金・申込み方法を確認できます。'
    path = '/area/'

    breadcrumb = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "対応エリア一覧", "item": BASE_URL + path},
        ],
    }
    ld_blocks = f'<script type="application/ld+json">{json.dumps(breadcrumb, ensure_ascii=False)}</script>\n'

    sections = []
    for region_name, codes in REGIONS:
        cells = []
        for code in codes:
            pname = PREF_NAMES[code]
            cities = by_pref.get(code)
            if cities:
                cells.append(f'<a href="/area/{code}.html">{esc(pname)}<span class="cnt">{len(cities)}市区</span></a>')
            else:
                cells.append(f'<span class="soon">{esc(pname)}<span class="cnt">準備中</span></span>')
        sections.append(f'<h2>{esc(region_name)}</h2><div class="pref-grid">{"".join(cells)}</div>')

    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
{head_common(title, desc, path)}
{ld_blocks}{CSS}
</head>
<body>
<header class="site"><a href="/">🗑️ {SITE_NAME}</a></header>
<div class="wrap">
<nav class="crumb"><a href="/">トップ</a> › 対応エリア一覧</nav>
<h1>全国の対応エリア一覧（{total}市区）</h1>
<p class="lead">都道府県を選ぶと、対応している市区町村の粗大ごみ処分料金・申込み方法・出し方を確認できます。815市区への拡大を進めています。</p>
<a class="cta" href="/">🔍 アプリで品目を検索する（無料）</a>
{''.join(sections)}
{site_footer()}
</div>
</body>
</html>'''

def lastmod_of(ver):
    m = re.fullmatch(r'(\d{4})-(\d{2})', ver or '')
    return f'{m.group(1)}-{m.group(2)}-01' if m else None

def gen_sitemap(cities, pref_codes):
    entries = [
        ('/', 'weekly', '1.0', None),
        ('/lp.html', 'monthly', '0.8', None),
        ('/sponsor.html', 'monthly', '0.6', None),
        ('/blog/', 'weekly', '0.9', None),
        ('/area/', 'weekly', '0.8', None),
    ]
    # ブログ記事は blog/*.html を自動検出（index.html除く）
    for path in sorted(glob.glob(os.path.join(ROOT, 'blog', '*.html'))):
        fname = os.path.basename(path)
        if fname == 'index.html':
            continue
        entries.append((f'/blog/{fname}', 'monthly', '0.8', None))
    for code in sorted(pref_codes):
        entries.append((f'/area/{code}.html', 'monthly', '0.7', None))
    for c in cities:
        entries.append((f'/city/{c["id"]}.html', 'monthly', '0.7', lastmod_of(c['dataVersion'])))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, freq, prio, lastmod in entries:
        lines.append('  <url>')
        lines.append(f'    <loc>{BASE_URL}{loc}</loc>')
        if lastmod:
            lines.append(f'    <lastmod>{lastmod}</lastmod>')
        lines.append(f'    <changefreq>{freq}</changefreq>')
        lines.append(f'    <priority>{prio}</priority>')
        lines.append('  </url>')
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'

# 2026-12-14 のID整理で使わなくなった市区ページURL → 正しいページ
# （データのIDを data/cities_*.json のマスターに合わせた。旧URLは転送ページとして残す）
RETIRED_REDIRECTS = {
    '11208': '11207',  # 所沢市（重複）
    '11225': '11221',  # 越谷市（重複）
    '12209': '12204',  # 船橋市（重複）
    '12213': '12207',  # 松戸市（重複）
    '12216': '12217',  # 市原市
    '12221': '12226',  # 浦安市（重複）
    '12223': '12228',  # 四街道市（重複）
    '14215': '14213',  # 海老名市
    '14216': '14214',  # 座間市
}

def redirect_stub(new_id, name):
    url = f'{BASE_URL}/city/{new_id}.html'
    return f'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{esc(name)}の粗大ごみ処分料金のページは移動しました｜{SITE_NAME}</title>
<meta name="robots" content="noindex,follow">
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0;url=/city/{new_id}.html">
</head>
<body>
<p>このページは移動しました。<a href="/city/{new_id}.html">{esc(name)}の粗大ごみ処分料金のページ</a>をご覧ください。</p>
</body>
</html>
'''

def mark_duplicates(cities):
    """同じ都道府県・同じ市名のページが複数ある場合、品目数の多い方を正規とし、
    それ以外に canonical_id を付ける（ページ自体は残す）。"""
    groups = {}
    for c in cities:
        groups.setdefault((c['pref'], c['name']), []).append(c)
    dups = {}
    for g in groups.values():
        if len(g) < 2:
            continue
        main_c = max(g, key=lambda x: (len(x['items']), x['id']))
        for c in g:
            if c is not main_c:
                c['canonical_id'] = main_c['id']
                dups[c['id']] = main_c['id']
    return dups

def patch_sitemap(dups, pref_codes, today):
    """既存の sitemap.xml を差分更新する（ブログの lastmod は触らない）。
    - 重複ページ（canonical を正規側へ向けたもの）を外す
    - area ページの lastmod を今日にする
    - about.html を追加する"""
    sm = os.path.join(ROOT, 'sitemap.xml')
    with open(sm, encoding='utf-8-sig') as f:
        xml = f.read()
    for cid in dups:
        xml = re.sub(r'  <url>\s*<loc>' + re.escape(f'{BASE_URL}/city/{cid}.html') + r'</loc>.*?</url>\n', '', xml, flags=re.S)

    def set_lastmod(xml, loc):
        pat = re.compile(r'(<loc>' + re.escape(loc) + r'</loc>\n)(\s*<lastmod>[^<]*</lastmod>\n)?')
        return pat.sub(lambda m: m.group(1) + f'    <lastmod>{today}</lastmod>\n', xml, count=1)

    for code in sorted(pref_codes):
        xml = set_lastmod(xml, f'{BASE_URL}/area/{code}.html')
    xml = set_lastmod(xml, f'{BASE_URL}/area/')
    if f'{BASE_URL}/about.html</loc>' not in xml and os.path.exists(os.path.join(ROOT, 'about.html')):
        entry = (f'  <url>\n    <loc>{BASE_URL}/about.html</loc>\n    <lastmod>{today}</lastmod>\n'
                 f'    <changefreq>monthly</changefreq>\n    <priority>0.5</priority>\n  </url>\n')
        xml = xml.replace('</urlset>', entry + '</urlset>')
    with open(sm, 'w', encoding='utf-8', newline='\n') as f:   # BOMなしで保存
        f.write(xml)
    return len(re.findall(r'<url>', xml))

def main():
    import sys
    from datetime import date
    full_sitemap = '--sitemap-full' in sys.argv
    print('Loading city data...')
    cities = load_cities()
    print(f'  {len(cities)} cities loaded')
    dups = mark_duplicates(cities)
    if dups:
        print(f'  duplicates -> canonical: {dups}')

    by_pref = {}
    for c in cities:
        if c.get('canonical_id'):
            continue   # 重複側は一覧・関連リンクに出さない
        by_pref.setdefault(c['pref_code'], []).append(c)
    for v in by_pref.values():
        v.sort(key=lambda x: x['id'])

    os.makedirs(os.path.join(ROOT, 'city'), exist_ok=True)
    os.makedirs(os.path.join(ROOT, 'area'), exist_ok=True)

    n_city = 0
    for c in cities:
        html_out = city_page(c, by_pref[c['pref_code']])
        with open(os.path.join(ROOT, 'city', f'{c["id"]}.html'), 'w', encoding='utf-8') as f:
            f.write(html_out)
        n_city += 1
    print(f'  city/  : {n_city} pages')

    # 使わなくなったURLは転送ページにする（データが残っているIDには書かない）
    by_id = {c['id']: c for c in cities}
    n_stub = 0
    for old_id, new_id in RETIRED_REDIRECTS.items():
        if old_id in by_id or new_id not in by_id:
            print(f'  [skip redirect] {old_id} -> {new_id}')
            continue
        with open(os.path.join(ROOT, 'city', f'{old_id}.html'), 'w', encoding='utf-8') as f:
            f.write(redirect_stub(new_id, by_id[new_id]['name']))
        dups[old_id] = new_id   # sitemap からも外す
        n_stub += 1
    print(f'  city/  : {n_stub} redirect stubs')

    for code, pcs in sorted(by_pref.items()):
        with open(os.path.join(ROOT, 'area', f'{code}.html'), 'w', encoding='utf-8') as f:
            f.write(area_page(code, PREF_NAMES[code], pcs))
    print(f'  area/  : {len(by_pref)} prefecture pages')

    with open(os.path.join(ROOT, 'area', 'index.html'), 'w', encoding='utf-8') as f:
        f.write(area_index(by_pref))
    print('  area/index.html generated')

    if full_sitemap:
        with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
            f.write(gen_sitemap([c for c in cities if not c.get('canonical_id')], by_pref.keys()))
        print('  sitemap.xml regenerated (full). ブログの lastmod は _internal/update_sitemap.py で入れ直してください')
    else:
        n_url = patch_sitemap(dups, by_pref.keys(), date.today().isoformat())
        print(f'  sitemap.xml patched ({n_url} URLs)')

if __name__ == '__main__':
    main()
