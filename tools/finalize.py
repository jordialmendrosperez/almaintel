"""Last build step: analytics, search engines and AI search.

Adds Google Analytics and the HubSpot tracking code to every page, structured data (organization, person, client cases, FAQ), and writes
robots.txt, sitemap.xml (lastmod from tools/lastmod.json, which changes only when a page does),
the working-notes RSS feed, the IndexNow key and llms.txt. Safe to run again: it replaces what it added before.

  python3 tools/finalize.py
"""
import datetime, hashlib, html as htmllib, json, os, re

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site')
DOMAIN = 'https://almaintel.ai'
GA_ID = 'G-YEQSJ7XVV3'
TODAY = datetime.date.today().isoformat()
# Pages that are not useful in search results
NO_INDEX = re.compile(r'^/(index\.html|404\.html|en/404\.html|es/404\.html|en/ask/|en/for-you/|es/para-ti/)$')

HS_PORTAL = '245179923'
HS = f'<!-- hs --><script type="text/javascript" id="hs-script-loader" async defer src="https://js-na2.hs-scripts.com/{HS_PORTAL}.js"></script><!-- /hs -->'
GA = (f'<!-- ga --><script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>'
      f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA_ID}');</script><!-- /ga -->")

ORG = {
    '@context': 'https://schema.org', '@type': 'Organization', '@id': f'{DOMAIN}/#organization',
    'name': 'Alma Intel', 'url': f'{DOMAIN}/', 'email': 'hello@almaintel.ai',
    'logo': f'{DOMAIN}/logos/Alma%20Intel%20-%20Iso%20-%201.png',
    'description': 'Alma Intel is an applied AI firm for mid-market companies (20 to 500 people). We work inside the business, learn how it runs and build AI systems that read, check and prepare the work teams do by hand, in the tools they already use, with people approving what goes out.',
    'founder': [{'@type': 'Person', 'name': 'Sergio Miró', 'jobTitle': 'Co-founder and CEO'},
                {'@type': 'Person', '@id': f'{DOMAIN}/#jordi-almendros', 'name': 'Jordi Almendros',
                 'jobTitle': 'Co-founder, Operations and Engineering', 'sameAs': ['https://www.linkedin.com/in/jordi-almendros/']}],
    'sameAs': ['https://www.linkedin.com/company/113227467/'],
    'areaServed': [{'@type': 'Country', 'name': 'United States'}, {'@type': 'Country', 'name': 'Spain'}],
    'knowsAbout': ['AI implementation', 'Process automation', 'AI assistants', 'CRM integration', 'QuickBooks integration',
                   'Amazon to QuickBooks accounting', 'Data integration and reporting', 'Monday.com CRM', 'HubSpot'],
}


PERSON_JORDI = {
    '@context': 'https://schema.org', '@type': 'Person', '@id': f'{DOMAIN}/#jordi-almendros', 'name': 'Jordi Almendros',
    'jobTitle': 'Co-founder, Operations and Engineering', 'url': f'{DOMAIN}/en/team/',
    'worksFor': {'@id': f'{DOMAIN}/#organization'}, 'sameAs': ['https://www.linkedin.com/in/jordi-almendros/'],
}
CASE_PATH = re.compile(r'^/(en/clients|es/clientes)/[^/]+/$')
NOTE_PATH = re.compile(r'^/en/working-notes/[^/]+/$')
LASTMOD_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lastmod.json')
FEED_PATH = '/en/working-notes/feed.xml'
FEED_LINK = f'<link rel="alternate" type="application/rss+xml" title="Alma Intel · Working notes" href="{FEED_PATH}">'
RSS_LINK = re.compile(r'<link rel="alternate" type="application/rss\+xml"[^>]*>')
INDEXNOW_KEY = '3b8f2c6e9a1d4f7b8c2e5a9d1f4b7c3e'


def meta(html, name):
    m = re.search(r'<meta (?:name|property)="' + re.escape(name) + r'" content="([^"]*)"', html)
    return htmllib.unescape(m.group(1)) if m else ''


def stable(html):
    """Page content without the parts this script adds, to tell whether a page really changed."""
    html = re.sub(r'<!-- (ga|hs) -->.*?<!-- /\1 -->', '', html, flags=re.S)
    html = re.sub(r'<script type="application/ld\+json" id="ld-[a-z]+">.*?</script>', '', html, flags=re.S)
    return RSS_LINK.sub('', html)


def pages():
    for root, _dirs, files in os.walk(SITE):
        for f in files:
            if f.endswith('.html'):
                fp = os.path.join(root, f)
                rel = '/' + os.path.relpath(fp, SITE).replace(os.sep, '/')
                yield fp, (rel[:-len('index.html')] if rel.endswith('/index.html') else rel)


def ld(id_, data):
    return f'<script type="application/ld+json" id="{id_}">{json.dumps(data, ensure_ascii=False)}</script>'


def faq(html, lang):
    items = re.findall(r'<details><summary>(.*?)</summary><p>(.*?)</p></details>', html, flags=re.S)
    clean = lambda s: htmllib.unescape(re.sub(r'<[^>]+>', '', s)).strip()
    return {'@context': 'https://schema.org', '@type': 'FAQPage', 'inLanguage': lang,
            'mainEntity': [{'@type': 'Question', 'name': clean(q), 'acceptedAnswer': {'@type': 'Answer', 'text': clean(a)}} for q, a in items]}


urls, notes = [], []
lastmods = json.load(open(LASTMOD_FILE)) if os.path.exists(LASTMOD_FILE) else {}
for fp, path in pages():
    html = open(fp).read()
    if 'http-equiv="refresh"' in html:
        continue
    # Favicon on every page (privacy and terms were missing it)
    if 'rel="icon"' not in html:
        html = html.replace('</head>', '<link rel="icon" type="image/svg+xml" href="/assets/favicon.svg"></head>', 1)
    # Google Analytics
    html = re.sub(r'<!-- ga -->.*?<!-- /ga -->', '', html, flags=re.S)
    html = html.replace('</head>', GA + '</head>', 1)
    # HubSpot tracking: visits and sources of contacts and meetings in the CRM
    html = re.sub(r'<!-- hs -->.*?<!-- /hs -->', '', html, flags=re.S)
    html = html.replace('</head>', HS + '</head>', 1)
    # Structured data
    html = re.sub(r'<script type="application/ld\+json" id="ld-(org|faq|person|case)">.*?</script>', '', html, flags=re.S)
    html = RSS_LINK.sub('', html).replace('</head>', FEED_LINK + '</head>', 1)
    lang = 'es' if path.startswith('/es/') else 'en'
    if path in ('/en/', '/es/'):
        html = html.replace('</head>', ld('ld-org', dict(ORG, inLanguage=lang)) + '</head>', 1)
    if path in ('/en/team/', '/es/equipo/'):
        html = html.replace('</head>', ld('ld-person', dict(PERSON_JORDI, inLanguage=lang)) + '</head>', 1)
    if CASE_PATH.match(path):
        title = re.sub(r'\s*\|\s*Alma Intel$', '', htmllib.unescape(re.search(r'<title>(.*?)</title>', html).group(1)))
        html = html.replace('</head>', ld('ld-case', {
            '@context': 'https://schema.org', '@type': 'Article', 'articleSection': 'Client work', 'headline': title,
            'description': meta(html, 'description'), 'url': DOMAIN + path, 'inLanguage': lang,
            'author': {'@id': f'{DOMAIN}/#organization', '@type': 'Organization', 'name': 'Alma Intel'},
            'publisher': {'@id': f'{DOMAIN}/#organization', '@type': 'Organization', 'name': 'Alma Intel'}}) + '</head>', 1)
    if path in ('/en/how-we-work/', '/es/como-trabajamos/') and '<details>' in html:
        html = html.replace('</head>', ld('ld-faq', faq(html, lang)) + '</head>', 1)
    open(fp, 'w').write(html)
    if not NO_INDEX.match(path):
        alts = dict(re.findall(r'<link rel="alternate" hreflang="(en|es)" href="([^"]+)"', html))
        digest = hashlib.sha256(stable(html).encode()).hexdigest()[:16]
        old = lastmods.get(path)
        lastmods[path] = {'hash': digest, 'date': old['date'] if old and old['hash'] == digest else TODAY}
        urls.append((DOMAIN + path, alts, lastmods[path]['date']))
        if NOTE_PATH.match(path):
            pub = re.search(r'"datePublished":"(\d{4}-\d{2}-\d{2})"', html)
            notes.append((pub.group(1) if pub else lastmods[path]['date'], DOMAIN + path,
                          re.sub(r'\s*\|\s*Alma Intel$', '', meta(html, 'og:title')) or path, meta(html, 'description')))

# sitemap.xml with language alternates
entries = []
for loc, alts, mod in sorted(urls):
    links = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{h}"/>' for l, h in sorted(alts.items()))
    entries.append(f'<url><loc>{loc}</loc><lastmod>{mod}</lastmod>{links}</url>')
json.dump(dict(sorted(lastmods.items())), open(LASTMOD_FILE, 'w'), indent=1)

# RSS feed of the working notes
esc = lambda t: htmllib.escape(t, quote=False)
rfc822 = lambda d: datetime.datetime.strptime(d, '%Y-%m-%d').strftime('%a, %d %b %Y 08:00:00 +0000')
items = ''.join(f'<item><title>{esc(t)}</title><link>{u}</link><guid>{u}</guid><pubDate>{rfc822(d)}</pubDate>'
                f'<description>{esc(desc)}</description><author>hello@almaintel.ai (Jordi Almendros)</author></item>'
                for d, u, t, desc in sorted(notes, reverse=True))
open(os.path.join(SITE, FEED_PATH.strip('/')), 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
    f'<title>Alma Intel · Working notes</title><link>{DOMAIN}/en/working-notes/</link>'
    f'<atom:link href="{DOMAIN}{FEED_PATH}" rel="self" type="application/rss+xml"/>'
    '<description>Notes on data, automation and AI from the work we do with clients.</description><language>en</language>'
    + items + '</channel></rss>\n')

# IndexNow key (Bing, Yandex and others); tools/indexnow.py pings it after a deploy
open(os.path.join(SITE, f'{INDEXNOW_KEY}.txt'), 'w').write(INDEXNOW_KEY)
open(os.path.join(SITE, 'sitemap.xml'), 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    + '\n'.join(entries) + '\n</urlset>\n')

# robots.txt: open to search engines and AI search (ChatGPT, Claude, Perplexity, Google)
open(os.path.join(SITE, 'robots.txt'), 'w').write(
    'User-agent: *\nAllow: /\nDisallow: /api/\n\n'
    '# AI search and assistants are welcome\n'
    + ''.join(f'User-agent: {b}\nAllow: /\nDisallow: /api/\n\n' for b in
              ['OAI-SearchBot', 'ChatGPT-User', 'GPTBot', 'ClaudeBot', 'Claude-User', 'Claude-SearchBot', 'PerplexityBot', 'Google-Extended'])
    + f'Sitemap: {DOMAIN}/sitemap.xml\n')

# llms.txt: a plain summary for AI assistants
open(os.path.join(SITE, 'llms.txt'), 'w').write(f"""# Alma Intel

> Alma Intel is an applied AI firm for mid-market companies (20 to 500 people), based in Miami and Barcelona. We work inside the business, learn how it really runs and build AI systems that read, check and prepare the work teams do by hand: in the tools they already use (QuickBooks, HubSpot, Salesforce, Monday.com, Shopify, Amazon, Microsoft 365, Google Workspace, WhatsApp), with people approving what goes out. Engagements start with one process and continue as a monthly partnership. Founders: Sergio Miró (CEO) and Jordi Almendros (Operations and Engineering). Contact: hello@almaintel.ai.

## What we build
- [Solutions]({DOMAIN}/en/solutions/): AI assistants that answer from company data, process automation with human approval, and integrations so CRM, accounting and operations share one version of the numbers.
- [How we work]({DOMAIN}/en/how-we-work/): understand and measure the process, design, build and test with the team, then put it to use and keep improving it monthly.

## Client work (names withheld)
- [Construction, Miami]({DOMAIN}/en/clients/construction/): project and bid system plus an AI assistant for a luxury general contractor; quotes read by AI, crew hours by voice, open-book client portal.
- [Consumer goods, Amazon and retail]({DOMAIN}/en/clients/consumer-goods/): Amazon to QuickBooks accounting pipeline with fee and refund reconciliation; EDI with a grocery chain.
- [Public sector, trade and investment]({DOMAIN}/en/clients/public-agency/): one shared CRM on Monday.com for offices across the US; 14,684 contacts and 12,020 companies.
- [Hospitality, multi-site]({DOMAIN}/en/clients/hospitality/): booking-system reporting, reconciliation with the CRM, hourly checks and staff onboarding.
- [Manufacturing, commercial equipment]({DOMAIN}/en/clients/manufacturing/): monthly operations support and a lead engine that reads public records.

## More
- [Team]({DOMAIN}/en/team/)
- [Working notes]({DOMAIN}/en/working-notes/): short notes on data, automation and AI.
- [Lab]({DOMAIN}/en/lab/): solutions in pilot or in development.
- [Book a 30-minute call]({DOMAIN}/en/contact/)
- Spanish version: [{DOMAIN}/es/]({DOMAIN}/es/)
""")
print(f'finalized: {len(urls)} pages in sitemap')
