"""Polite fetcher for public QUEST website pages (Phase 1).

What it does
  - checks robots.txt before every page and skips anything disallowed
  - waits between requests (default 3 seconds) and identifies itself
  - only reads the public pages listed in PAGES (never login or dashboard pages)
  - saves each page's HTML and plain text under data/raw/pages/
  - writes data/raw/index.csv (url, status, date, text size) and data/raw/links.csv

It does NOT write to the graph. Records are proposed later as CSV for review.

Run from the graphchat folder:
    python scraper\\fetch_pages.py
"""
import argparse, csv, os, re, sys, time
from datetime import date
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

CONTACT = "muhammadjami@quest.edu.pk"
USER_AGENT = f"GraphChatBot/0.1 (student project, QUEST Nawabshah; contact {CONTACT})"

# Public pages taken from the website's own menu (see QUEST data specification, section 3).
PAGES = [
    "/", "/mission/", "/history/", "/vice-chancellor/", "/teachers/", "/faculties",
    "/programmes/undergraduate/", "/programmes/postgraduate/", "/scholarships/",
    "/international/students/", "/admission/advertisement/", "/research-areas/",
    "/projects/", "/publications/", "/hec-supervisors/", "/campus-life/",
    "/downloads/", "/contact-us/", "/telephone-directory/", "/all-news/",
    "/policies/academic-documents-verification/", "/policies/anti-plagiarism/",
    "/policies/sexual-harassment/",
]
# Never fetch or record links to private areas.
BLOCKED = ("secure-dashboard", "login", "dashboard")

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw")


def slug(path):
    s = re.sub(r"[^a-zA-Z0-9]+", "_", path.strip("/")) or "home"
    return s.lower()


def is_blocked(url):
    return any(b in url.lower() for b in BLOCKED)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://quest.edu.pk")
    ap.add_argument("--delay", type=float, default=3.0, help="seconds between requests")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    host = urlparse(base).netloc

    pages_dir = os.path.join(ROOT, "pages")
    os.makedirs(pages_dir, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT

    # robots.txt (if it cannot be read, we stay polite and use the normal delay)
    rp = robotparser.RobotFileParser()
    try:
        r = session.get(base + "/robots.txt", timeout=20)
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        print(f"robots.txt: HTTP {r.status_code}")
    except requests.RequestException as e:
        rp.parse([])
        print("robots.txt could not be read:", e)
    crawl_delay = rp.crawl_delay(USER_AGENT)
    delay = max(args.delay, float(crawl_delay)) if crawl_delay else args.delay

    today = date.today().isoformat()
    index_rows, link_rows = [], []
    for i, path in enumerate(PAGES):
        url = base + path
        if is_blocked(url):
            continue
        if not rp.can_fetch(USER_AGENT, url):
            print(f"SKIP (robots.txt disallows): {url}")
            index_rows.append([url, "robots-disallowed", today, 0, ""])
            continue
        if i:
            time.sleep(delay)
        try:
            resp = session.get(url, timeout=20)
        except requests.RequestException as e:
            print(f"FAIL {url}: {e}")
            index_rows.append([url, "error", today, 0, ""])
            continue

        name = slug(path)
        saved = ""
        text_chars = 0
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            text = "\n".join(l.strip() for l in soup.get_text("\n").splitlines() if l.strip())
            text_chars = len(text)
            with open(os.path.join(pages_dir, name + ".html"), "w", encoding="utf-8") as f:
                f.write(resp.text)
            with open(os.path.join(pages_dir, name + ".txt"), "w", encoding="utf-8") as f:
                f.write(f"SOURCE: {url}\nFETCHED: {today}\n\n{text}\n")
            saved = name + ".txt"
            for a in soup.find_all("a", href=True):
                href = urljoin(url, a["href"]).split("#")[0]
                if urlparse(href).netloc == host and not is_blocked(href):
                    link_rows.append([url, a.get_text(" ", strip=True), href])
        print(f"{resp.status_code}  {text_chars:6d} chars  {url}")
        index_rows.append([url, resp.status_code, today, text_chars, saved])

    with open(os.path.join(ROOT, "index.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["url", "status", "fetched", "text_chars", "text_file"])
        w.writerows(index_rows)
    seen = set()
    with open(os.path.join(ROOT, "links.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["found_on", "link_text", "href"])
        for row in link_rows:
            if (row[0], row[2]) not in seen:
                seen.add((row[0], row[2]))
                w.writerow(row)

    thin = [r[0] for r in index_rows if r[1] == 200 and r[3] < 400]
    print("\nDone. Saved to data\\raw\\pages and data\\raw\\index.csv")
    if thin:
        print("These pages have very little text (they may load content with JavaScript):")
        for u in thin:
            print("  ", u)


if __name__ == "__main__":
    sys.exit(main())