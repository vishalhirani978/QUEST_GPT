"""Download the public Teachers list and every teacher profile page (Phase 1).

Same rules as fetch_pages.py: checks robots.txt, waits between requests,
identifies itself, reads only public pages. It only SAVES pages under
data/raw/teachers/. Turning them into CSV rows comes in a separate step.

Run from the graphchat folder:
    python scraper\\fetch_teachers.py
It can be stopped and re-run: profiles already saved are skipped.
"""
import argparse, csv, os, re, sys, time
from datetime import date
from urllib import robotparser

import requests
from bs4 import BeautifulSoup

CONTACT = "muhammadjami@quest.edu.pk"
USER_AGENT = f"GraphChatBot/0.1 (student project, QUEST Nawabshah; contact {CONTACT})"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw", "teachers")
MAX_LIST_PAGES = 30          # safety limit; the site has about 3 pages
ID_RE = re.compile(r"/teacher/(\d+)/?$")


def text_of(soup):
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return "\n".join(l.strip() for l in soup.get_text("\n").splitlines() if l.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://quest.edu.pk")
    ap.add_argument("--delay", type=float, default=3.0)
    args = ap.parse_args()
    base = args.base.rstrip("/")
    os.makedirs(ROOT, exist_ok=True)

    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    rp = robotparser.RobotFileParser()
    try:
        r = s.get(base + "/robots.txt", timeout=20)
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    except requests.RequestException:
        rp.parse([])
    delay = args.delay
    last = [0.0]

    def get(url):
        if not rp.can_fetch(USER_AGENT, url):
            print("SKIP (robots.txt):", url)
            return None
        wait = delay - (time.time() - last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            resp = s.get(url, timeout=20)
        except requests.RequestException as e:
            print("FAIL", url, e)
            last[0] = time.time()
            return None
        last[0] = time.time()
        return resp

    # 1. Collect profile ids from the paged list
    people = {}      # id -> (name, designation) as shown on the list
    for page in range(1, MAX_LIST_PAGES + 1):
        resp = get(f"{base}/teachers/?page={page}")
        if resp is None or resp.status_code != 200:
            break
        soup = BeautifulSoup(resp.text, "html.parser")
        new = 0
        for a in soup.find_all("a", href=True):
            m = ID_RE.search(a["href"].split("?")[0])
            if not m or m.group(1) in people:
                continue
            h3 = a.find_previous("h3")
            name = h3.get_text(strip=True) if h3 else ""
            sib = h3.find_next_sibling() if h3 else None
            desig = sib.get_text(strip=True) if sib else ""
            people[m.group(1)] = (name, desig)
            new += 1
        print(f"list page {page}: {new} new profiles")
        if new == 0:
            break

    # 2. Download each profile (skip those already saved)
    today = date.today().isoformat()
    rows = []
    for n, (pid, (name, desig)) in enumerate(people.items(), 1):
        url = f"{base}/teacher/{pid}/"
        txt_path = os.path.join(ROOT, f"teacher_{pid}.txt")
        if os.path.exists(txt_path):
            rows.append([pid, url, name, desig, "already saved", today])
            continue
        resp = get(url)
        if resp is None:
            rows.append([pid, url, name, desig, "error", today])
            continue
        if resp.status_code == 200:
            with open(os.path.join(ROOT, f"teacher_{pid}.html"), "w", encoding="utf-8") as f:
                f.write(resp.text)
            body = text_of(BeautifulSoup(resp.text, "html.parser"))
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(f"SOURCE: {url}\nFETCHED: {today}\n\n{body}\n")
        print(f"[{n}/{len(people)}] {resp.status_code}  {name or '(no name on list)'}")
        rows.append([pid, url, name, desig, resp.status_code, today])

    with open(os.path.join(ROOT, "teachers_index.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "url", "list_name", "list_designation", "status", "fetched"])
        w.writerows(rows)
    print(f"\nDone. {len(people)} profiles listed. Files are in data\\raw\\teachers")


if __name__ == "__main__":
    sys.exit(main())
