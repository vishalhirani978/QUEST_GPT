"""Phase 1 finisher: combines the photo data with the website data into the final CSV set.

Reads  : data/csv_photo_only/   (copy of the photo-based CSVs, made automatically on first run)
         data/staging/web_professors.csv
Writes : data/csv/*.csv         the final files that Phase 2 will load into Neo4j
         data/staging/review_to_confirm.csv   matches you may still want to decide yourself
         data/staging/alias_collisions.csv    names that point at more than one person
         data/staging/skipped_non_academic.csv, to_be_collected.csv

Default decisions (change them by editing the data, then re-running; it is safe to re-run):
  - Exact same-name matches are merged, but an AI Department person is only merged with a website
    person in the Artificial Intelligence department.
  - Uncertain matches are NOT merged; they are listed for review and noted on the person.
  - Admin/office staff are left out. Phone numbers are not stored.

Run from the graphchat folder:   python data\\finalize_phase1.py
"""
import csv, os, re, shutil, sys
from collections import defaultdict
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
CSV, PHOTO, STG = (os.path.join(BASE, d) for d in ("csv", "csv_photo_only", "staging"))
TODAY = date.today().isoformat()
BASECOLS = ["id", "name", "aliases", "source", "verified_date"]

OFFICIAL = [
    "Artificial Intelligence", "Basic Science and Related Studies", "Biomedical Engineering",
    "Building and Architectural Engineering", "Chemical Engineering", "Chemistry", "Civil Engineering",
    "Civil Engineering Technology", "Computer Science", "Computer Systems Engineering", "Cyber Security",
    "Data Science", "Electrical (Automation & Control Engineering)", "Electrical Engineering",
    "Electronic Engineering", "Energy Systems Engineering", "English (Language and Literature)",
    "Environment Engineering", "Food Engineering Technology", "Industrial and Manufacturing Engineering",
    "Information Technology", "Mathematics and Statistics", "Mechanical Engineering", "Physics",
    "Software Engineering", "Telecommunication Engineering"]
TITLES = {"dr", "prof", "engr", "mr", "ms", "mrs", "miss"}
# A name shared by two different people gets the alias on both, so the chatbot asks which one.
EXTRA_ALIASES = {"Mr. Atta Muhammad Solangi": ["Atta Muhammad"]}


def rd(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def wr(name, cols, rows, folder=CSV):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def toks(s):
    return [t for t in re.findall(r"[a-z]+", s.lower()) if t not in TITLES]


def tidy(name):
    """Remove brackets / long trailing remarks from a website name; return (name, remark)."""
    notes = []
    m = re.search(r"\(([^)]*)\)\s*$", name)
    if m:
        notes.append(m.group(1))
        name = name[:m.start()].strip()
    parts = re.split(r"\s*-\s+", name, maxsplit=1)
    if len(parts) == 2:
        if len(parts[1]) > 25:
            name = parts[0]
            notes.append(parts[1])
        else:
            name = parts[0] + " " + parts[1]
    return re.sub(r"\s+", " ", name).strip(" -"), "; ".join(notes)


def main():
    if not os.path.isdir(PHOTO):
        shutil.copytree(CSV, PHOTO)
    errors = []

    # ------------------------------------------------------------ departments
    dept_rows = rd(os.path.join(PHOTO, "nodes_Department.csv"))
    dept_id = {"Artificial Intelligence": "dept-ai"}
    for d in dept_rows:
        if d["id"] == "dept-ai" and "Artificial Intelligence" not in d["aliases"].split("|"):
            d["aliases"] = (d["aliases"] + "|Artificial Intelligence").strip("|")
    for n in OFFICIAL:
        if n not in dept_id:
            dept_id[n] = f"dept-{slug(n)}"
            dept_rows.append(dict(id=dept_id[n], name=n, aliases="", email="", phone="", website="",
                                  source="quest.edu.pk teachers page (department filter)",
                                  verified_date=TODAY, notes=""))

    def dept_ids(s):
        if s in dept_id:
            return [dept_id[s]]
        parts = [p.strip() for p in s.split(",")]
        return [dept_id[p] for p in parts] if parts and all(p in dept_id for p in parts) else []

    # -------------------------------------------------------------- professors
    photo = rd(os.path.join(PHOTO, "nodes_Professor.csv"))
    web = [r for r in rd(os.path.join(STG, "web_professors.csv"))]
    web_ok = [r for r in web if r["status"] == "ok"]
    for r in web_ok:
        r["clean"], r["remark"] = tidy(r["name"])

    review, merged_web = [], set()
    profs, dept_of = [], defaultdict(list)       # dept_of: prof id -> list of dept ids
    for p in photo:
        p.update(email="", web_url="")
        profs.append(p)
        if p["department"] == "dept-ai":
            dept_of[p["id"]] = ["dept-ai"]
        ptoks = {t for n in [p["name"]] + [a for a in p["aliases"].split("|") if a] for t in toks(n)}
        cands = []
        for r in web_ok:
            wt = set(toks(r["clean"]))
            common = ptoks & wt
            if len(common) >= 2 and wt:
                cands.append((len(common) / max(len(wt), len(toks(p["name"])) or 1), r))
        cands.sort(key=lambda x: -x[0])
        exact = [r for s, r in cands if s == 1.0]
        done = False
        if len(exact) == 1 and exact[0]["web_id"] not in merged_web:
            r = exact[0]
            r_depts = dept_ids(r["department"])
            if p["department"] == "dept-ai" and "dept-ai" not in r_depts:
                reason = "same name but different department on the website"
            elif not r_depts and p["department"] != "dept-ai":
                reason = "same name but website department not academic"
            else:
                merged_web.add(r["web_id"])
                p["email"], p["web_url"] = r["email"], r["url"]
                p["source"] += f"; quest.edu.pk teacher page {r['web_id']}"
                if r["clean"] != p["name"] and r["clean"] not in p["aliases"].split("|"):
                    p["aliases"] = (p["aliases"] + "|" + r["clean"]).strip("|")
                if p["department"] == "unknown":
                    p["department"] = (r_depts or ["unknown"])[0]
                    dept_of[p["id"]] = r_depts
                    p["notes"] = p["notes"].replace("Appears only in timetables; department unknown until confirmed", "").strip("; ")
                note = f"merged with website page {r['web_id']} by exact name"
                if r["designation"] and r["designation"] != p["designation"]:
                    note += f"; website designation: {r['designation']}"
                p["notes"] = (p["notes"] + "; " + note).strip("; ")
                done = True
            if not done:
                review.append([p["id"], p["name"], r["web_id"], r["clean"], r["designation"], r["department"],
                               1.0, reason, ""])
        elif len(exact) > 1:
            for r in exact:
                review.append([p["id"], p["name"], r["web_id"], r["clean"], r["designation"], r["department"],
                               1.0, "several website people with this name", ""])
        if not done:
            for s, r in cands[:3]:
                if s >= 0.6 and s < 1.0:
                    review.append([p["id"], p["name"], r["web_id"], r["clean"], r["designation"], r["department"],
                                   round(s, 2), "partial name match", ""])
            best = next(((s, r) for s, r in cands if s >= 0.6), None)
            if best:
                p["notes"] = (p["notes"] + f"; possible website match: {best[1]['clean']} "
                              f"({best[1]['department']}, page {best[1]['web_id']}) - to confirm").strip("; ")

    skipped, to_collect, web_profs = [], [], []
    for r in web:
        if r["status"] != "ok":
            to_collect.append([r["web_id"], r["url"]])
    for r in web_ok:
        if r["web_id"] in merged_web:
            continue
        ids = dept_ids(r["department"])
        if not r["clean"] or r["clean"].lower() == "none" or not ids:
            skipped.append([r["web_id"], r["clean"], r["department"], r["designation"]])
            continue
        pid = f"prof-{slug(r['clean'])}-{r['web_id']}"
        note = "; ".join(x for x in [r["remark"], r["notes"]] if x)
        web_profs.append(dict(id=pid, name=r["clean"], aliases="|".join(EXTRA_ALIASES.get(r["clean"], [])),
                              source=r["source"], verified_date=r["verified_date"],
                              designation=r["designation"], status="", department=ids[0],
                              email=r["email"], web_url=r["url"], notes=note, _web=r))
        dept_of[pid] = ids
    profs += web_profs
    prof_src = {p["id"]: p for p in profs}

    # ---------------------------------------------------- research areas, courses
    ra, ra_rel, courses, teach = {}, set(), {}, []
    photo_courses = rd(os.path.join(PHOTO, "nodes_Course.csv"))
    taken = {c["id"] for c in photo_courses}
    for p in web_profs + [x for x in profs if x.get("web_url") and x not in web_profs]:
        r = next((w for w in web_ok if w["url"] == p["web_url"]), None)
        if not r:
            continue
        for x in r["research_interests"].split("|"):
            s = re.sub(r"\s+", " ", x).strip()
            if s and len(s) <= 80:
                ra.setdefault(slug(s), s)
                ra_rel.add((p["id"], "ra-" + slug(s), r["source"], r["verified_date"]))
        for x in r["courses"].split("|"):
            if ":" not in x:
                continue
            code, cname = x.split(":", 1)
            cid = "course-" + re.sub(r"[^A-Za-z0-9\-]", "", code).upper()
            if cid == "course-" or cid in taken:
                continue
            courses.setdefault(cid, dict(id=cid, name=cname.strip(), aliases="", code=code.strip().upper(),
                                         credit_hours="", theory_credits="", lab_credits="", batch="",
                                         source=r["source"], verified_date=r["verified_date"],
                                         notes="Catalogue course from a teacher's website profile"))
            teach.append(dict(from_id=p["id"], to_id=cid, kind="unspecified", source=r["source"],
                              verified_date=r["verified_date"], notes=""))

    # ------------------------------------------- homepage starter graph (spec section 5)
    HP, HPD = "quest.edu.pk homepage", TODAY
    portals = [dict(id="portal-ug-apply", name="Undergraduate application portal", aliases="", url="https://quest.edu.pk/apply-now/", purpose="Apply for undergraduate admission"),
               dict(id="portal-pg-apply", name="Postgraduate application portal", aliases="", url="https://pgs.quest.edu.pk", purpose="Apply for postgraduate admission"),
               dict(id="portal-journal", name="QUEST Research Journal", aliases="", url="https://publications.quest.edu.pk/", purpose="Research journal portal")]
    libs = [dict(id="lib-opac", name="QUEST Library OPAC", aliases="OPAC|Library catalogue", url="https://opac.quest.edu.pk/", access_scope="public"),
            dict(id="lib-hec", name="HEC Digital Library access", aliases="HEC Digital Library", url="http://www.digitallibrary.edu.pk/quaideawam.html", access_scope="public link")]
    for x in portals + libs:
        x.update(source=HP, verified_date=HPD, notes="")
    offices = [dict(id="office-admissions", name="Admissions", aliases="Admissions Office", email="admissions@quest.edu.pk", phone="", source=HP, verified_date=HPD, notes="")]
    labs = [dict(id="lab-ai-ml", name="AI and Machine Learning Lab", aliases="AI Lab|AI & ML Lab", source=HP, verified_date=HPD,
                 notes="Owning department not stated on the homepage; link left empty until confirmed")]
    for nm in ("Artificial Intelligence and Machine Learning", "Green Energy", "Bioengineering and Health Technology"):
        ra.setdefault(slug(nm), nm)
    achievements = [dict(id="ach-ee-grant", name="Research grant for sustainable energy research", aliases="", year="", source=HP, verified_date=HPD, notes="Electrical Engineering department"),
                    dict(id="ach-robotics-2024", name="Best Robotics Team", aliases="", year="2024", source=HP, verified_date=HPD, notes="Robotics club; national robotics competition")]
    ra_rows = [dict(id="ra-" + k, name=v, aliases="", source=(HP if v in ("Artificial Intelligence and Machine Learning", "Green Energy", "Bioengineering and Health Technology") else "quest.edu.pk teacher profiles"),
                    verified_date=TODAY, notes="") for k, v in sorted(ra.items())]

    # ------------------------------------------------------------------ write nodes
    uni = rd(os.path.join(PHOTO, "nodes_University.csv"))
    wr("nodes_University.csv", BASECOLS + ["city", "province", "country", "email", "phone", "website", "notes"], uni)
    wr("nodes_Department.csv", BASECOLS + ["email", "phone", "website", "notes"], dept_rows)
    wr("nodes_Professor.csv", BASECOLS + ["designation", "status", "department", "email", "web_url", "notes"], profs)
    wr("nodes_Batch.csv", BASECOLS + ["year_label", "semester_number", "start_date", "notes"], rd(os.path.join(PHOTO, "nodes_Batch.csv")))
    wr("nodes_Course.csv", BASECOLS + ["code", "credit_hours", "theory_credits", "lab_credits", "batch", "notes"], photo_courses + list(courses.values()))
    wr("nodes_Room.csv", BASECOLS + ["notes"], rd(os.path.join(PHOTO, "nodes_Room.csv")))
    wr("nodes_TimeSlot.csv", BASECOLS + ["day", "start", "end", "kind", "notes"], rd(os.path.join(PHOTO, "nodes_TimeSlot.csv")))
    wr("nodes_Portal.csv", BASECOLS + ["url", "purpose", "notes"], portals)
    wr("nodes_LibraryResource.csv", BASECOLS + ["url", "access_scope", "notes"], libs)
    wr("nodes_Office.csv", BASECOLS + ["email", "phone", "notes"], offices)
    wr("nodes_Laboratory.csv", BASECOLS + ["notes"], labs)
    wr("nodes_ResearchArea.csv", BASECOLS + ["notes"], ra_rows)
    wr("nodes_Achievement.csv", BASECOLS + ["year", "notes"], achievements)

    # --------------------------------------------------------------- relationships
    R = ["from_id", "to_id", "source", "verified_date", "notes"]
    works = []
    for p in profs:
        for d in dept_of.get(p["id"], []):
            works.append(dict(from_id=p["id"], to_id=d, source=p["source"], verified_date=p["verified_date"], notes=""))
    photo_teach = rd(os.path.join(PHOTO, "rels_TEACHES.csv"))
    wr("rels_WORKS_IN.csv", R, works)
    wr("rels_STUDIES.csv", R, rd(os.path.join(PHOTO, "rels_STUDIES.csv")))
    wr("rels_TEACHES.csv", R[:2] + ["kind"] + R[2:], photo_teach + teach)
    wr("rels_SCHEDULED_AT.csv", R, rd(os.path.join(PHOTO, "rels_SCHEDULED_AT.csv")))
    wr("rels_HELD_IN.csv", R, rd(os.path.join(PHOTO, "rels_HELD_IN.csv")))
    wr("rels_PROVIDES.csv", R, [dict(from_id="uni-quest", to_id=x["id"], source=HP, verified_date=HPD, notes="") for x in portals + libs])
    wr("rels_HAS_OFFICE.csv", R, [dict(from_id="uni-quest", to_id="office-admissions", source=HP, verified_date=HPD, notes="")])
    wr("rels_FOCUSES_ON.csv", R, [dict(from_id="lab-ai-ml", to_id="ra-artificial-intelligence-and-machine-learning", source=HP, verified_date=HPD, notes="")])
    wr("rels_RECEIVED.csv", R, [dict(from_id="dept-electrical-engineering", to_id="ach-ee-grant", source=HP, verified_date=HPD, notes="")])
    wr("rels_HAS_DEPARTMENT.csv", R, [dict(from_id="uni-quest", to_id=d["id"], source="quest.edu.pk teachers page (department filter)",
                                           verified_date=TODAY, notes="Interim link until faculties are collected") for d in dept_rows])
    wr("rels_RESEARCHES.csv", R, [dict(from_id=a, to_id=b, source=c, verified_date=d, notes="") for a, b, c, d in sorted(ra_rel)])

    # ------------------------------------------------------------------ review files
    wr("review_to_confirm.csv", ["photo_id", "photo_name", "web_id", "web_name", "web_designation", "web_department",
                                  "score", "reason", "same_person (yes/no)"],
       [dict(zip(["photo_id", "photo_name", "web_id", "web_name", "web_designation", "web_department", "score", "reason", "same_person (yes/no)"], r)) for r in review], STG)
    by_alias = defaultdict(set)
    for p in profs:
        for a in [p["name"]] + [x for x in p["aliases"].split("|") if x]:
            by_alias[a.lower()].add(p["id"])
    coll = [dict(alias=a, ids=" | ".join(sorted(v))) for a, v in sorted(by_alias.items()) if len(v) > 1]
    wr("alias_collisions.csv", ["alias", "ids"], coll, STG)
    wr("skipped_non_academic.csv", ["web_id", "name", "department", "designation"],
       [dict(zip(["web_id", "name", "department", "designation"], r)) for r in skipped], STG)
    wr("to_be_collected.csv", ["web_id", "url"], [dict(web_id=a, url=b) for a, b in to_collect], STG)

    # ---------------------------------------------------------------- validation
    all_nodes = {}
    for fn in sorted(os.listdir(CSV)):
        if fn.startswith("nodes_"):
            for r in rd(os.path.join(CSV, fn)):
                if r["id"] in all_nodes:
                    errors.append(f"duplicate id {r['id']} ({fn})")
                all_nodes[r["id"]] = fn
                if not r["source"] or not r["verified_date"]:
                    errors.append(f"missing source/date: {r['id']}")
    nrel = 0
    for fn in sorted(os.listdir(CSV)):
        if fn.startswith("rels_"):
            for r in rd(os.path.join(CSV, fn)):
                nrel += 1
                for e in ("from_id", "to_id"):
                    if r[e] not in all_nodes:
                        errors.append(f"{fn}: unknown id {r[e]}")
    if errors:
        print("PROBLEMS FOUND:")
        for e in errors[:30]:
            print(" -", e)
        sys.exit(1)

    print(f"{len(all_nodes)} nodes, {nrel} relationships. All checks passed.\n")
    print(f"professors total: {len(profs)}  (from photos: {len(photo)}, website only: {len(web_profs)})")
    print(f"photo staff merged with a website profile: {len(merged_web)}")
    print(f"matches left to confirm: {len({(r[0], r[2]) for r in review})}   (data\\staging\\review_to_confirm.csv)")
    print(f"names shared by more than one person: {len(coll)}   (data\\staging\\alias_collisions.csv)")
    print(f"admin/other staff left out: {len(skipped)}   profiles to be collected: {len(to_collect)}")
    print(f"departments: {len(dept_rows)}  research areas: {len(ra_rows)}  catalogue courses added: {len(courses)}")


if __name__ == "__main__":
    sys.exit(main())