# Sunday Puzzle podcast feed (unofficial)

Personal podcast feed for NPR's weekly Sunday Puzzle segment.

- `build_feed.py` reads NPR's series RSS (latest ~10 stories, no audio), fetches each
  story page for its MP3 link, saves every episode in `docs/episodes.json`, and writes
  `docs/feed.xml`. Episodes accumulate, so the feed grows each week.
- `.github/workflows/update.yml` runs it on Sundays/Mondays/Tuesdays and commits changes.
- GitHub Pages serves `docs/`, so the podcast URL is `https://<user>.github.io/<repo>/feed.xml`.

Audio is streamed straight from NPR's servers; nothing is re-hosted.

Run locally: `python3 build_feed.py` (on macOS python.org builds you may need
`SSL_CERT_FILE=/etc/ssl/cert.pem`).

TODO: backfill older episodes (NPR blocks its archive listing pages; story pages work).
