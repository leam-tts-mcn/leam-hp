#!/usr/bin/env python3
# ローカル実行用：index.html からルート別HTML（title/description/OGP/canonical焼き込み）と
# sitemap.xml / robots.txt を生成する。実行後に生成物ごと git push する（Netlifyビルドは使わない）。
# メタ文言は index.html 内の JS `META` と同期させること。
# 手順: index.html を差し替え → python3 gen_routes.py → git add -A && git commit && git push
import re
import json
from pathlib import Path
import sys
import datetime, glob, os, subprocess

BASE = 'https://leam.co.jp'
RESERVED = ('', 'mcn', 'line', 'column', 'ecplus', 'ecplus-2', 'ecplus-3', 'fashion',
            'present', 'mission', 'lineredirect', 'thanks-2', 'en', 'zh', 'ko', 'assets', 'figs')  # 実コンテンツ用ディレクトリ。ここへは絶対に出力しない

# /column/ の記事（build_column.py が生成。追加したらここにも足す）
# 🔴 ベタ書きにすると記事を足すたびに古くなる（2026-09-07、20本を公開したとき
#    sitemap が 41URL のまま＝新規20本が全部載らない状態で発覚した）。
#    **実物のディレクトリから導く。ここが唯一の正。**
COLUMN_SLUGS = tuple(sorted(
    os.path.basename(os.path.dirname(f))
    for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    'column', '*', 'index.html'))
))

# ROUTES外だがsitemapに載せる実コンテンツ（SPAではなく独立ページ）
# /ecplus は robots=all の実ページで表示も取れているが、RESERVED のため ROUTES に無く
# sitemap から漏れていた（2026-09-01 のGSC実測で発覚）。他のRESERVEDは全てnoindexなので載せない。
EXTRA_SITEMAP = ('/mcn', '/column', '/ecplus') + tuple('/column/%s' % s for s in COLUMN_SLUGS)


# ルート別：そのページの主見出しだけ h2→h1 に昇格（見た目はCSS側で同一に調整済み）
H1_SWAP = {
    "/creator-casting": '<h2 class="aio-title">ブランド向け<wbr>クリエイター起用</h2>',
    "/live": '<h2 class="aio-title">TikTok Shopの<wbr>ライブ配信・<wbr>ライバー起用</h2>',
    '/service': '<h2 class="ph-en">SERVICE</h2>',
    '/member':  '<h2 class="ph-en">MEMBER</h2>',
    '/company': '<h2 class="ph-en">COMPANY</h2>',
    '/privacy': '<h2 class="ph-en">PRIVACY</h2>',
    '/contact': '<h2 class="rv">EC・TikTok Shopのことなら、<br>お気軽にご相談ください。</h2>',
}

# HOMEのヒーロー見出し（SPAなので全ルートのDOMに含まれる）。下層ではh2へ降格させる
HERO_H1_RE = r'<h1 class="hi hi-2">(.*?)</h1>'

ROUTES = {
    '/creator-casting': {'t': 'クリエイター起用｜TikTok Shopの動画・ライバー手配｜株式会社LEAM', 'd': 'ブランド向けにTikTok Shopクリエイターの起用を支援。自社MCN 250+名・提携含め1,000+名。候補リスト・報酬・進め方・投稿後の振り返りまで。'},
    '/live': {'t': 'ライブ配信・ライバー起用｜TikTokライブコマース｜株式会社LEAM', 'd': '自社とクリエイターのアカウント、両方のTikTok Shopライブ配信を支援。ライバー選定・条件交渉・台本確認・振り返りまで。予算目安400,000円〜。'},

    '/service': {
        't': 'SERVICE｜TikTok Shopコンサル・運用代行・MCN｜株式会社LEAM',
        'd': 'TikTok Shopのコンサルティング・運用代行（動画・広告・ライブ配信）とTikTok Shop特化MCNで、出店から売上づくりまで支援します。',
    },
    '/member': {
        't': 'MEMBER｜メンバー紹介｜株式会社LEAM',
        'd': '代表メッセージと、株式会社LEAMのメンバー・社外取締役をご紹介します。',
    },
    '/company': {
        't': 'COMPANY｜会社概要｜株式会社LEAM',
        'd': '株式会社LEAMの会社概要。社名・所在地・役員・事業内容をご覧いただけます。',
    },
    '/contact': {
        't': 'CONTACT｜お問い合わせ｜株式会社LEAM',
        'd': 'TikTok Shopの出店・運用のご相談、MCN・クリエイター連携のご相談はこちらから。',
    },
    '/privacy': {
        't': '個人情報保護方針｜株式会社LEAM',
        'd': '株式会社LEAMの個人情報保護方針です。',
    },
}


# Settings are copied by apply_publish.sh from the ONE editable publish_settings.json.
_SETTINGS = json.loads((Path(__file__).parent/'publish_settings.json').read_text())
assert _SETTINGS['origin'] == BASE
assert _SETTINGS['x_default_path'] in ('/', '/en/')
XDEFAULT = BASE + _SETTINGS['x_default_path']
INTL_ALT = {
 '/': [('ja','/'),('en','/en/'),('zh-Hans','/zh/'),('ko','/ko/'),('x-default',None)],
 '/company': [('ja','/company/'),('en','/en/company/'),('zh-Hans','/zh/company/'),('ko','/ko/company/')],
 '/contact': [('ja','/contact/'),('en','/en/contact/'),('zh-Hans','/zh/contact/'),('ko','/ko/contact/')],
 '/live': [('ja','/live/'),('ko','/ko/live/')],
 '/creator-casting': [('ja','/creator-casting/'),('ko','/ko/creator-videos/')],
}
HREFLANG_RE = r'<!-- home-language-alternates:start -->.*?<!-- home-language-alternates:end -->'
def intl_ready():
    return all((Path(__file__).parent/(lang+suffix)/'index.html').is_file()
               for lang in ('en','zh') for suffix in ('','/company','/contact'))
def hreflang_block(path):
    pairs = INTL_ALT.get(path,[]) if intl_ready() else []
    pairs = [(lang, url) for lang, url in pairs if lang != 'ko' or Path(__file__).parent.joinpath(url.strip('/'), 'index.html').is_file()]
    return '<!-- home-language-alternates:start -->'+''.join('<link rel="alternate" hreflang="%s" href="%s" data-home-alternate>'%(k,XDEFAULT if v is None else BASE+v) for k,v in pairs)+'<!-- home-language-alternates:end -->'


def sub_once(html, pattern, repl, label):
    out, n = re.subn(pattern, lambda _: repl, html, count=1, flags=re.S)
    if n != 1:
        sys.exit('gen_routes: %s の置換に失敗（マーカー不一致）' % label)
    return out


def without_home_alternates(src):
    # Only HOME has matching translations; subpages and the 404 must not inherit them.
    return sub_once(src,
                    r'<!-- home-language-alternates:start -->.*?<!-- home-language-alternates:end -->\n',
                    '', 'HOME hreflang removal')


def stamp(src, path, meta):
    url = BASE + path + '/'
    h = without_home_alternates(src)
    h = sub_once(h, r'<title>.*?</title>', '<title>%s</title>' % meta['t'], path + ' title')
    h = sub_once(h, r'<meta name="description" content="[^"]*">',
                 '<meta name="description" content="%s">' % meta['d'], path + ' description')
    h = sub_once(h, r'<meta property="og:title" content="[^"]*">',
                 '<meta property="og:title" content="%s">' % meta['t'], path + ' og:title')
    h = sub_once(h, r'<meta property="og:description" content="[^"]*">',
                 '<meta property="og:description" content="%s">' % meta['d'], path + ' og:description')
    h = sub_once(h, r'<meta property="og:url" content="[^"]*">',
                 '<meta property="og:url" content="%s">' % url, path + ' og:url')
    h = sub_once(h, r'<link rel="canonical" href="[^"]*">',
                 '<link rel="canonical" href="%s">' % url + hreflang_block(path), path + ' canonical')
    tgt = H1_SWAP.get(path)
    if tgt:
        if tgt not in h:
            sys.exit('gen_routes: h1スワップ対象が見つからない ' + path)
        rep = tgt.replace('<h2 ', '<h1 ', 1).replace('</h2>', '</h1>')
        h = h.replace(tgt, rep, 1)
        # 下層ページではHOMEのヒーロー見出しをh2へ降格する（SPAなので全ルートのDOMに
        # 残り、放置するとh1が2個になる）。見た目はCSSの .hero h1, .hero h2 併記で同一。
        h, n = re.subn(HERO_H1_RE, r'<h2 class="hi hi-2">\1</h2>', h, count=1)
        if n != 1:
            sys.exit('gen_routes: ヒーロー見出しの降格に失敗 ' + path)
    # Static readers receive only the current brand page's Service and FAQ schema.
    payload = re.search(r'<script type="application/json" id="brand-schema-data">(.*?)</script>', src, re.S)
    if payload is None:
        sys.exit('gen_routes: brand-schema-data が見つからない')
    schemas = json.loads(payload.group(1))
    if path in schemas:
        block = '<script type="application/ld+json" data-brand-schema>' + json.dumps(schemas[path], ensure_ascii=False) + '</script>\n'
        h = sub_once(h, r'<!-- shared SVG defs -->', block + '<!-- shared SVG defs -->', path + ' brand schema')
    return h


def build_korean_discovery(preview=False):
    if Path('ko/index.html').is_file():
        from build_ko_discovery import build
        build(Path.cwd(), preview=preview)


def main():
    import os
    src = open('index.html', encoding='utf-8').read()
    new_src = sub_once(src,HREFLANG_RE,hreflang_block('/'),'HOME hreflang')
    if new_src != src:Path('index.html').write_text(new_src,encoding='utf-8')
    new_src = re.sub(r"(\['x-default', ')[^']*('\])",lambda m:m[1]+_SETTINGS['x_default_path']+m[2],new_src)
    if new_src != src:Path('index.html').write_text(new_src,encoding='utf-8')
    src = new_src
    for path, meta in ROUTES.items():
        d = path.strip('/')
        if d in RESERVED:
            sys.exit('gen_routes: 予約ディレクトリへの出力は禁止 ' + repr(d))
        os.makedirs(d, exist_ok=True)
        with open(d + '/index.html', 'w', encoding='utf-8') as f:
            f.write(stamp(src, path, meta))
        print('generated %s/index.html' % d)

    today = datetime.date.today().isoformat()
    OLD_LASTMOD = {}
    if os.path.exists('sitemap.xml'):
        OLD_LASTMOD = dict(re.findall(r'<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>',
                                      open('sitemap.xml', encoding='utf-8').read()))

    def lastmod(url):
        """🔴 lastmod はそのページが実際に最後に変わった日にする。

        2026-09-07 の実測で、全61URLが一律「今日」になっていた。
        実際には mcn/ は 2026-09-01、ecplus/ は 2026-08-03 が最後の更新で、
        毎回ビルドするだけで「今日更新した」と主張していた。
        lastmod が常に嘘だとクローラは lastmod を無視するようになるので、
        git のコミット日（そのファイルが最後に変わった日）から取る。
        """
        rel = url[len(BASE):].strip('/')
        # 🔴 2026-10-25：コラム（/column/<slug>/）の更新日はコラムのビルドが決めて sitemap に書いている
        #    （関連記事カード・ヒーロー・相談枠の差し替えでは進めない決まり）。ここで git の日付に
        #    書き換えると、記事に表示している更新日と食い違う。既に書かれている値をそのまま残す。
        if (rel == 'column' or rel.startswith('column/')) and url in OLD_LASTMOD:
            return OLD_LASTMOD[url]
        path = (rel + '/index.html') if rel else 'index.html'
        if not os.path.exists(path):
            return today
        try:
            # 🔴 2026-10-25：コミット前に回すと、いま直したページが前回のコミット日になる。
            #    まだコミットしていない変更があるページは今日にする。
            dirty = subprocess.run(['git', 'status', '--porcelain', '--', path],
                                   capture_output=True, text=True, timeout=20).stdout.strip()
            if dirty:
                return today
            d = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', path],
                               capture_output=True, text=True, timeout=20).stdout.strip()
            return d or today
        except Exception:
            return today

    urls = [BASE + '/'] + [BASE + p + '/' for p in ROUTES] + [BASE + p + '/' for p in EXTRA_SITEMAP]
    items = '\n'.join(
        '  <url><loc>%s</loc><lastmod>%s</lastmod></url>' % (u, lastmod(u)) for u in urls
    )
    with open('sitemap.xml', 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                '%s\n</urlset>\n' % items)
    build_korean_discovery()
    with open('robots.txt', 'w', encoding='utf-8') as f:
        agents = ['*','Googlebot','Bingbot','Applebot','OAI-SearchBot','ChatGPT-User','PerplexityBot','Perplexity-User','Claude-SearchBot','Claude-User','Kimi-SearchBot','Kimi-User','GPTBot','ClaudeBot','Google-Extended','Applebot-Extended','KimiBot','CCBot','Baiduspider','Bytespider','360Spider']
        f.write(''.join('User-agent: %s\n'%a for a in agents)+'Allow: /\n\n')
        sitemaps = ['sitemap.xml']+['%s/sitemap.xml'%l for l in ('en','zh','ko') if Path(l,'sitemap.xml').is_file()]
        f.write(''.join('Sitemap: %s/%s\n'%(BASE,p) for p in sitemaps))
    print('generated sitemap.xml (%d urls) / robots.txt' % len(urls))
    with open('404.html', 'w', encoding='utf-8') as f:
        f.write(without_home_alternates(src))  # GH Pages: 未知パスはSPAホームを返す
    print('generated 404.html (index.html without HOME hreflang)')


if __name__ == '__main__':
    if '--ko-only' in sys.argv:
        build_korean_discovery(preview='--ko-preview' in sys.argv)
    else:
        main()
