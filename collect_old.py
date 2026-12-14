#!/usr/bin/env python3
"""Collect pre-2017 Sunday Puzzle story URLs from Wayback Machine snapshots of
NPR's old series RSS feed (each snapshot lists ~15 weeks of episodes).

Usage: python collect_old.py OUTFILE   (run where web.archive.org is reachable)
"""
import re
import sys
import time
import urllib.request
from datetime import date, timedelta

FEED = "http://www.npr.org/rss/rss.php?id=4473090"
SERIES_ID = "4473090"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            print(f"  retry {attempt + 1}: {e}", file=sys.stderr)
            time.sleep(5 + attempt * 15)
    return ""


def normalize(link):
    link = link.replace("&amp;", "&").replace("http://", "https://")
    m = re.search(r"storyId=(\d+)", link)
    if m:
        return None if m.group(1) == SERIES_ID else f"https://www.npr.org/templates/story/story.php?storyId={m.group(1)}"
    return link.split("?")[0]


def main(out):
    urls = set()
    d = date(2005, 9, 1)
    while d < date(2017, 6, 1):
        xml = fetch(f"https://web.archive.org/web/{d:%Y%m%d}id_/{FEED}")
        found = 0
        for item in re.findall(r"<item>(.*?)</item>", xml, re.S):
            link = re.search(r"<link>([^<]+)</link>", item)
            u = link and normalize(link.group(1).strip())
            if u and u not in urls:
                urls.add(u)
                found += 1
        print(f"{d}: +{found} (total {len(urls)})")
        d += timedelta(weeks=8)
        time.sleep(2)
    with open(out, "w") as f:
        f.write("# Pre-2017 story URLs from Wayback snapshots of the old series RSS\n")
        f.write("\n".join(sorted(urls, reverse=True)) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
