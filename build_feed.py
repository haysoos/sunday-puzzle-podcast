#!/usr/bin/env python3
"""Build a podcast RSS feed for NPR's Sunday Puzzle.

NPR's series RSS (feeds.npr.org/4473090/rss.xml) lists the latest ~10 stories
but has no audio. For each story we fetch the story page and read the
data-audio JSON, which holds the direct MP3 URL, duration and size.

Episodes are kept in docs/episodes.json, so the feed keeps growing week after
week. The feed is written to docs/feed.xml (served by GitHub Pages).
"""
import html
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime

SOURCE_RSS = "https://feeds.npr.org/4473090/rss.xml"
HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "docs")
DB = os.path.join(DOCS, "episodes.json")
FEED = os.path.join(DOCS, "feed.xml")
FEED_URL = os.environ.get("FEED_URL", "")  # e.g. https://user.github.io/repo/feed.xml
COVER = "https://media.npr.org/assets/img/2020/10/10/sundaypuzzle-widecrop_custom-fc423904705b59dbf8067e7f24062444f00e986b.jpg"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def latest_stories():
    root = ET.fromstring(fetch(SOURCE_RSS))
    for item in root.iter("item"):
        yield {
            "title": item.findtext("title", "").strip(),
            "description": item.findtext("description", "").strip(),
            "pubDate": item.findtext("pubDate", "").strip(),
            "link": item.findtext("link", "").strip(),
        }


def audio_for(story_url, page=None):
    page = page or fetch(story_url)
    for m in re.finditer(r"data-audio='([^']+)'", page):
        data = json.loads(html.unescape(m.group(1)))
        if data.get("available") and data.get("audioUrl"):
            url = data["audioUrl"]
            size = re.search(r"[?&]size=(\d+)", url)
            # Strip site-player tracking params, keep the plain mp3 link.
            return {
                "audio": url.split("?")[0],
                "duration": int(data.get("duration") or 0),
                "size": int(size.group(1)) if size else 0,
            }
    return None


def meta(page, name):
    m = re.search(r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(name), page)
    return html.unescape(m.group(1)).strip() if m else ""


def backfill(db, url_file):
    """Add older episodes from a list of story URLs (e.g. from NPR's sitemaps)."""
    added = failed = 0
    urls = [u.strip() for u in open(url_file) if u.strip() and not u.startswith("#")]
    for url in urls:
        if url in db:
            continue
        try:
            page = fetch(url)
        except Exception as e:
            print(f"skip (fetch failed: {e}): {url}", file=sys.stderr)
            failed += 1
            continue
        a = audio_for(url, page)
        pub = re.search(r'"datePublished":"([^"]+)"', page)
        if not a or not pub:
            print(f"skip (no audio): {url}", file=sys.stderr)
            continue
        db[url] = {
            "title": meta(page, "og:title"),
            "description": meta(page, "og:description") or meta(page, "description"),
            "pubDate": format_datetime(datetime.fromisoformat(pub.group(1))),
            "link": url,
            **a,
        }
        added += 1
        print(f"added: {db[url]['pubDate'][:16]}  {db[url]['title']}")
        time.sleep(1)
    return added, failed


def load_db():
    if os.path.exists(DB):
        with open(DB) as f:
            return json.load(f)
    return {}


def save_db(db):
    with open(DB, "w") as f:
        json.dump(db, f, indent=2, sort_keys=True)
        f.write("\n")


def update(db):
    added = failed = 0
    for s in latest_stories():
        if s["link"] in db:
            continue
        try:
            a = audio_for(s["link"])
        except Exception as e:  # keep going; retry next run
            print(f"skip (fetch failed: {e}): {s['link']}", file=sys.stderr)
            failed += 1
            continue
        if not a:
            print(f"skip (no audio yet): {s['link']}", file=sys.stderr)
            continue
        db[s["link"]] = {**s, **a}
        added += 1
        print(f"added: {s['title']}")
        time.sleep(1)
    return added, failed


def build_feed(db):
    eps = sorted(db.values(), key=lambda e: parsedate_to_datetime(e["pubDate"]), reverse=True)
    seen = set()  # NPR sometimes has two story pages for the same audio
    eps = [e for e in eps if not (e["audio"] in seen or seen.add(e["audio"]))]
    esc = html.escape
    items = []
    for e in eps:
        d = e["duration"]
        items.append(f"""    <item>
      <title>{esc(e['title'])}</title>
      <description>{esc(e['description'])}</description>
      <itunes:summary>{esc(e['description'])}</itunes:summary>
      <pubDate>{esc(e['pubDate'])}</pubDate>
      <link>{esc(e['link'])}</link>
      <guid isPermaLink="false">{esc(e['link'])}</guid>
      <enclosure url="{esc(e['audio'])}" length="{e['size']}" type="audio/mpeg"/>
      <itunes:duration>{d // 60}:{d % 60:02d}</itunes:duration>
      <itunes:explicit>false</itunes:explicit>
    </item>""")
    self_link = f'\n    <atom:link href="{esc(FEED_URL)}" rel="self" type="application/rss+xml"/>' if FEED_URL else ""
    now = format_datetime(datetime.now(timezone.utc))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Sunday Puzzle (unofficial feed)</title>
    <link>https://www.npr.org/series/4473090/sunday-puzzle</link>
    <description>Unofficial personal podcast feed of NPR's weekly Sunday Puzzle segment from Weekend Edition Sunday. Audio is streamed from NPR. Not affiliated with NPR.</description>
    <language>en-us</language>
    <lastBuildDate>{now}</lastBuildDate>{self_link}
    <itunes:author>NPR</itunes:author>
    <itunes:image href="{COVER}"/>
    <image><url>{COVER}</url><title>Sunday Puzzle (unofficial feed)</title><link>https://www.npr.org/series/4473090/sunday-puzzle</link></image>
    <itunes:category text="Leisure"><itunes:category text="Games"/></itunes:category>
    <itunes:explicit>false</itunes:explicit>
{chr(10).join(items)}
  </channel>
</rss>
"""


def main():
    os.makedirs(DOCS, exist_ok=True)
    db = load_db()
    if len(sys.argv) == 3 and sys.argv[1] == "--backfill":
        added, failed = backfill(db, sys.argv[2])
    else:
        added, failed = update(db)
    save_db(db)
    with open(FEED, "w") as f:
        f.write(build_feed(db))
    print(f"{added} new, {len(db)} total episodes -> {FEED}")
    if failed:
        sys.exit(f"{failed} story page(s) could not be fetched (blocked by NPR?)")


if __name__ == "__main__":
    main()
