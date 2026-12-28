"""Generate Korean sitemap and RSS from the pages assembled for the site."""

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
from pathlib import Path
import re
from urllib.parse import urljoin
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

ORIGIN = "https://leam.co.jp"
HOME = ORIGIN + "/ko/"
INSIGHTS = HOME + "insights/"
FEED = HOME + "rss.xml"
FEED_LINK = f'<link rel="alternate" type="application/rss+xml" title="LEAM 인사이트" href="{FEED}">'
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
RSS_LIMIT = 9_500_000
SITE_ZONE = timezone(timedelta(hours=9))
# 韓国語の記事と、同じ題の日本語コラム。hreflang は両方の URL を ko/sitemap.xml に書いて伝える
# （日本語コラムの HTML は毎日組み立て直すので、head には書かない）
PAIRS = {
    "ko-jp-beauty-market-reading": "korea-beauty-japan-market-scope",
    "ko-jp-inner-beauty-evidence": "korea-inner-beauty-japan-market-test",
    "ko-jp-skincare-short-brief": "korea-skincare-serum-japan-short-brief",
    "ko-jp-health-food-creator-casting": "korea-health-food-japan-creator-casting",
    "ko-jp-lash-serum-shotlist": "korea-lash-serum-japan-casting",
    "ko-jp-protein-snack-live": "korea-protein-snack-japan-live-guide",
    "ko-jp-beauty-device-demo": "korea-beauty-device-japan-demo",
    "ko-jp-food-listing-language": "korea-health-food-japan-product-page",
    "ko-jp-beauty-channel": "korea-beauty-japan-channel",
    "ko-jp-inner-beauty-video-review": "korea-health-food-japan-media-brief",
}
XHTML = "http://www.w3.org/1999/xhtml"
CORE = ("", "how-we-work", "creator-videos", "live", "company", "contact", "privacy")


def parsed_date(value):
    if not value:
        return None
    stamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=SITE_ZONE)


def article_dates(doc):
    def nodes(value):
        if isinstance(value, list):
            for entry in value:
                yield from nodes(entry)
        elif isinstance(value, dict):
            yield value
            yield from nodes(value.get("@graph"))

    candidates = {}
    for script in doc.select('head script[type="application/ld+json"]'):
        for node in nodes(json.loads(script.get_text())):
            for key in ("datePublished", "dateModified"):
                if node.get(key):
                    candidates[key] = node[key]

    result = []
    for key, property_name in (("datePublished", "published_time"), ("dateModified", "modified_time")):
        tag = doc.find("meta", property=f"article:{property_name}")
        result.append(parsed_date((tag or {}).get("content") or candidates.get(key)))
    return result


def article_content(doc, url):
    main = doc.find("main")
    article = main.find("article")
    lead = main.select_one(".lead")
    lead_html = str(lead) if lead and lead.find_parent("article") is None else ""
    for node in article.select("nav, script, style, svg, figure.article-cover, .article-byline, .ctabox, .author"):
        node.decompose()
    for node in article.select("a[href], img[src]"):
        key = "href" if node.name == "a" else "src"
        node[key] = urljoin(url, node[key])
    return lead_html + str(article)


def write_changed(path, value):
    if not path.exists() or path.read_bytes() != value:
        path.write_bytes(value)


def xml_bytes(root):
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def build(site, *, preview=False):
    ko = site / "ko"
    if not (ko / "index.html").is_file():
        return

    index = ko / "insights" / "index.html"
    article_files = sorted((ko / "insights").glob("*/index.html"))
    sitemap_path = ko / "sitemap.xml"
    previous_dates = {}
    if sitemap_path.exists():
        for entry in ET.parse(sitemap_path).getroot():
            previous_dates[entry.findtext(f"{{{SITEMAP_NS}}}loc")] = entry.findtext(f"{{{SITEMAP_NS}}}lastmod")

    files = [ko / route / "index.html" for route in CORE]
    if index.is_file():
        files.append(index)
    files += article_files
    files = [path for path in files if path.is_file()]
    sitemap = ET.Element("urlset", {"xmlns": SITEMAP_NS, "xmlns:xhtml": XHTML})
    entries = []
    decorated = {}
    article_set = set(article_files)

    for path in files:
        source = path.read_text(encoding="utf-8")
        doc = BeautifulSoup(source, "html.parser")
        relative = path.parent.relative_to(site).as_posix()
        url = f"{ORIGIN}/{relative}/"
        canon = doc.select_one('head link[rel="canonical"]')
        if canon is None or canon.get("href") != url:
            raise ValueError(f"Unexpected Korean canonical: {path}")
        links = doc.select('head link[rel="alternate"][type="application/rss+xml"]')
        additions = []
        if not any(link.get("href") in (FEED, "/ko/rss.xml") for link in links):
            additions.append(FEED_LINK)
        if additions:
            updated, replaced = re.subn(r"</head\s*>", "\n" + "\n".join(additions) + "\n</head>", source, count=1, flags=re.I)
            if replaced != 1:
                raise ValueError(f"No head to insert feed discovery link: {path}")
            decorated[path] = updated.encode("utf-8")

        robot_tags = doc.find_all("meta", attrs={"name": re.compile(r"^(robots|yeti)$", re.I)})
        if not preview and any(re.search(r"\b(noindex|none)\b", tag.get("content", ""), re.I) for tag in robot_tags):
            continue

        published, modified = article_dates(doc) if path in article_set else (None, None)
        lastmod = modified or published
        date = lastmod.date().isoformat() if lastmod else previous_dates.get(url)
        if not date:
            date = datetime.fromtimestamp(path.stat().st_mtime, SITE_ZONE).date().isoformat()
        node = ET.SubElement(sitemap, "url")
        ET.SubElement(node, "loc").text = url
        ET.SubElement(node, "lastmod").text = date
        ja = PAIRS.get(path.parent.name) if path in article_set else None
        if ja and (site / "column" / ja / "index.html").is_file():
            both = (("ko", url), ("ja", f"{ORIGIN}/column/{ja}/"))
            other = ET.SubElement(sitemap, "url")
            ET.SubElement(other, "loc").text = both[1][1]
            ET.SubElement(other, "lastmod").text = date
            for entry in (node, other):
                for lang, href in both:
                    ET.SubElement(entry, "xhtml:link", rel="alternate", hreflang=lang, href=href)

        if path in article_set:
            item = ET.Element("item")
            ET.SubElement(item, "title").text = " ".join(doc.h1.get_text().replace("\u2060", "").split())
            ET.SubElement(item, "link").text = url
            ET.SubElement(item, "guid", isPermaLink="true").text = url
            if published:
                ET.SubElement(item, "pubDate").text = format_datetime(published)
            ET.SubElement(item, "description").text = article_content(doc, url)
            entries.append((published or parsed_date(date), url, item))

    feed = ET.Element("rss", version="2.0")
    channel = ET.SubElement(feed, "channel")
    ET.SubElement(channel, "title").text = "일본 TikTok Shop 인사이트 | LEAM"
    ET.SubElement(channel, "link").text = INSIGHTS
    ET.SubElement(channel, "description").text = "일본 TikTok Shop을 검토하는 한국 뷰티·건강식품 브랜드를 위한 LEAM의 인사이트입니다."
    ET.SubElement(channel, "language").text = "ko"
    size = len(xml_bytes(feed))
    included = 0
    for _, _, item in sorted(entries, reverse=True):
        size += len(ET.tostring(item, encoding="utf-8")) + 120
        if size > RSS_LIMIT:
            break
        channel.append(item)
        included += 1

    for path, data in decorated.items():
        write_changed(path, data)
    write_changed(sitemap_path, xml_bytes(sitemap))
    write_changed(ko / "rss.xml", xml_bytes(feed))
    print(f"Korean discovery: {len(sitemap)} sitemap URLs, {included} RSS items ({'preview' if preview else 'indexable only'})")
