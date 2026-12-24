"""Turn the saved teacher profile pages into REVIEW files (Phase 1).

Reads:   data/raw/teachers/teacher_*.txt, teachers_index.csv, data/csv/nodes_Professor.csv
Writes:  data/staging/web_professors.csv    one row per website profile
         data/staging/web_departments.csv   departments seen on the website, with counts
         data/staging/match_candidates.csv  possible matches between your photo staff and
                                            website staff (YOU decide which are the same person)
Nothing here is loaded into the graph. Phone numbers are NOT collected.

Run from the graphchat folder:
    python scraper\\parse_teachers.py
"""
import csv, glob, os, re, sys
from collections import Counter

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
RAW = os.path.join(BASE, "raw", "teachers")
OUT = os.path.join(BASE, "staging")
os.makedirs(OUT, exist_ok=True)

DESIGNATIONS = {d.lower() for d in [
    "Assistant Professor", "Associate Professor", "Chairman", "Dean", "Lab Engineer",
    "Lab Instructor", "Lecturer", "Pro Chancellor", "Professor", "Staff", "Teaching Assistant"]}
HEADINGS = ("Biography", "Research Interests", "Memberships", "Courses Teaching", "Contact Info",
            "Publication Stats", "Qualifications", "Experiences", "Publications", "Projects")
TITLES = {"dr", "prof", "engr", "mr", "ms", "mrs", "miss"}
EMAIL_RE = re.compile(r"[\w.\-]+@quest\.edu\.pk", re.I)


def clean_name(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(Mr|Ms|Mrs|Dr|Engr|Prof)\.\s+(?=(Mr|Ms|Mrs|Dr|Engr|Prof)\.)", "", s)  # 'Mr. Mr.' -> 'Mr.'
    return s


def name_tokens(s):
    toks = re.findall(r"[a-z]+", s.lower())
    return [t for t in toks if t not in TITLES]


def is_heading(line):
    return any(line.startswith(h) for h in HEADINGS)


def parse_profile(path):
    lines = [l.strip() for l in open(path, encoding="utf-8").read().splitlines()]
    lines = [l for l in lines if l]
    # header starts after the last 'Apply NOW' in the menu area (first 150 lines)
    start = max((i for i, l in enumerate(lines[:150]) if l == "Apply NOW"), default=-1)
    end = next((i for i in range(start + 1, len(lines)) if is_heading(lines[i]) or lines[i] == "About QUEST"),
               len(lines))
    head = lines[start + 1:end]
    notes = []
    di = min((i for i, l in enumerate(head) if l.lower() in DESIGNATIONS), default=None)
    if di is not None:
        name, desig, dept = " ".join(head[:di]), head[di], (head[di + 1] if len(head) > di + 1 else "")
        if len(head) > di + 2:
            notes.append("extra roles: " + " / ".join(head[di + 2:]))
    elif len(head) >= 3:
        name, desig, dept = " ".join(head[:-2]), head[-2], head[-1]
        notes.append("layout guessed; check name/designation/department")
    else:
        name, desig, dept = " ".join(head), "", ""
        notes.append("header not recognised; check this profile")

    # split the rest into sections
    sections, cur = {}, None
    for l in lines[end:]:
        h = next((h for h in HEADINGS if l.startswith(h)), None)
        if h:
            cur = h
            sections[cur] = []
        elif l == "About QUEST":
            cur = None
        elif cur:
            sections[cur].append(l)

    interests = [x for x in sections.get("Research Interests", [])]
    courses, c = [], sections.get("Courses Teaching", [])
    i = 0
    while i < len(c):
        m = re.match(r"^(\S+)\s*-$", c[i])
        if m and i + 1 < len(c):
            courses.append(f"{m.group(1)}:{c[i + 1]}")
            i += 2
        else:
            i += 1
    contact = " ".join(sections.get("Contact Info", []))
    em = EMAIL_RE.search(contact)
    return dict(name=clean_name(name), designation=desig, department=dept,
                email=em.group(0).lower() if em else "",
                research_interests="|".join(interests), courses="|".join(courses), notes="; ".join(notes))


def main():
    index = {}
    with open(os.path.join(RAW, "teachers_index.csv"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            index[r["id"]] = r

    rows = []
    for pid, r in sorted(index.items(), key=lambda kv: int(kv[0])):
        path = os.path.join(RAW, f"teacher_{pid}.txt")
        url = r["url"]
        if not os.path.exists(path):
            rows.append(dict(web_id=pid, url=url, name=clean_name(r["list_name"]), designation=r["list_designation"],
                             department="", email="", research_interests="", courses="",
                             status="not downloaded (website error)", source=f"quest.edu.pk teacher page {pid}",
                             verified_date=r["fetched"], notes="to be collected"))
            continue
        p = parse_profile(path)
        rows.append(dict(web_id=pid, url=url, status="ok", source=f"quest.edu.pk {url}",
                         verified_date=r["fetched"], **p))

    cols = ["web_id", "url", "name", "designation", "department", "email", "research_interests",
            "courses", "status", "source", "verified_date", "notes"]
    with open(os.path.join(OUT, "web_professors.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    depts = Counter(r["department"] for r in rows if r["department"])
    with open(os.path.join(OUT, "web_departments.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["department", "staff_count"])
        for d, n in sorted(depts.items()):
            w.writerow([d, n])

    # possible matches between photo staff and website staff
    photo = list(csv.DictReader(open(os.path.join(BASE, "csv", "nodes_Professor.csv"), encoding="utf-8-sig")))
    out = []
    for p in photo:
        names = [p["name"]] + [a for a in p["aliases"].split("|") if a]
        ptoks = {t for n in names for t in name_tokens(n)}
        cands = []
        for r in rows:
            wt = set(name_tokens(r["name"]))
            common = ptoks & wt
            if len(common) >= 2 and wt:
                score = round(len(common) / max(len(wt), len(name_tokens(p["name"])) or 1), 2)
                cands.append((score, r, sorted(common)))
        cands.sort(key=lambda x: -x[0])
        for score, r, common in cands[:3]:
            out.append([p["id"], p["name"], p["department"], r["web_id"], r["name"], r["designation"],
                        r["department"], " ".join(common), score, "", ""])
        if not cands:
            out.append([p["id"], p["name"], p["department"], "", "(no candidate found)", "", "", "", 0, "", ""])
    with open(os.path.join(OUT, "match_candidates.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["photo_id", "photo_name", "photo_department", "web_id", "web_name", "web_designation",
                    "web_department", "shared_words", "score", "same_person? (yes/no)", "notes"])
        w.writerows(out)

    ok = sum(1 for r in rows if r["status"] == "ok")
    print(f"web profiles: {len(rows)}  parsed ok: {ok}  not downloaded: {len(rows) - ok}")
    print(f"departments seen: {len(depts)}   profiles with a department: {sum(depts.values())}")
    print(f"profiles with an official email: {sum(1 for r in rows if r['email'])}")
    print(f"match candidate rows: {len(out)}")
    print("\nFiles written to data\\staging")


if __name__ == "__main__":
    sys.exit(main())
