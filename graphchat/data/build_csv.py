"""Phase 1: builds data/csv/*.csv from the AI Department photos.

Edit the data below, then run:  python data\\build_csv.py
The script checks that every relationship points at an existing node.
All values were transcribed by hand from photographed papers (2026-12-18).
"""
import csv, os, sys
from datetime import datetime

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "csv")
os.makedirs(OUT, exist_ok=True)
VERIFIED = "2026-12-19"          # date this transcription was made
SRC_STAFF = "AI Dept staff list (photographed 2026-12-18)"
SRC_NOTE = "Handwritten note, AI Dept (photographed 2026-12-18)"

def src_tt(batch, date):         # timetable source text, as decided in the roadmap
    return f"AI Dept timetable {batch}, {date}"

BASE = ["id", "name", "aliases", "source", "verified_date"]

# ---------------------------------------------------------------- University
university = [dict(
    id="uni-quest",
    name="Quaid-e-Awam University of Engineering, Science & Technology",
    aliases="QUEST|Quaid-e-Awam University", city="Nawabshah", province="Sindh",
    country="Pakistan", email="info@quest.edu.pk", phone="+92 244 9370367",
    website="https://quest.edu.pk",
    source="quest.edu.pk homepage (stored copy 2026-12-18)",
    verified_date="2026-12-18", notes="")]

# --------------------------------------------------------------- Department
department = [dict(
    id="dept-ai", name="Department of Artificial Intelligence",
    aliases="AI Department|AI Dept|Artificial Intelligence Department",
    email="asghar.ali@quest.edu.pk", phone="+92-244-930542", website="ai.quest.edu.pk",
    source="AI Dept timetable letterhead (photographed 2026-12-18)",
    verified_date=VERIFIED,
    notes="Contact details are printed on the department letterhead")]

# ---------------------------------------------------------------- Professors
# (id, name, aliases, designation, status, department, source, notes)
P = [
 ("prof-asghar-ali-chandio", "Prof. Dr. Asghar Ali Chandio", "Dr. Asghar Ali Chandio|Prof. Dr. Asghar Ali|Asghar Ali", "Professor / Chairman", "active", "dept-ai", SRC_STAFF, "Alias 'Prof. Dr. Asghar Ali' comes from timetables; merge to confirm"),
 ("prof-adnan-manzoor-rajper", "Prof. Dr. Adnan Manzoor Rajper", "", "Professor", "on leave", "dept-ai", SRC_STAFF, "Kept separate from Prof. Dr. Adnan Ahmed until confirmed"),
 ("prof-shafiullah-soomro", "Dr. Shafiullah Soomro", "", "Associate Professor", "on leave", "dept-ai", SRC_STAFF, ""),
 ("prof-muniba-memon", "Dr. Muniba Memon", "Muniba Memon|Dr. Muniba", "Associate Professor", "active", "dept-ai", SRC_STAFF, ""),
 ("prof-zeeshan-rasool", "Mr. Zeeshan Rasool", "Zeeshan Rasool", "Assistant Professor", "active", "dept-ai", SRC_STAFF, ""),
 ("prof-atta-muhammad-panhyar", "Mr. Atta Muhammad Panhyar", "Mr. Atta Muhammad|Atta Muhammad", "Assistant Professor", "active", "dept-ai", SRC_STAFF, "Alias from timetables; merge to confirm"),
 ("prof-tooba-ali", "Ms. Tooba Ali", "Tooba Ali", "Lab Instructor", "active", "dept-ai", SRC_STAFF, ""),
 ("prof-wajahat-ali-wassan", "Mr. Wajahat Ali Wassan", "Mr. Wajahat Ali|Wajahat Ali", "Teaching Assistant", "active", "dept-ai", SRC_STAFF, "Alias from timetables; merge to confirm"),
 ("prof-abrar-ahmed-junejo", "Abrar Ahmed Junejo", "", "Contract Lecturer", "active", "dept-ai", SRC_NOTE, "Handwritten; spelling and designation to confirm"),
 ("prof-awais-rajper", "Awais Rajper", "", "Teaching Assistant", "active", "dept-ai", SRC_NOTE, "Handwritten; spelling to confirm"),
]
# Teachers seen only in timetables: department unknown until confirmed
T = [
 ("prof-intesab-hussain", "Prof. Dr. Intesab Hussain", "23AI"),
 ("prof-shan-kumar", "Mr. Shan Kumar", "23AI"),
 ("prof-faryal-arshad", "Ms. Faryal Arshad", "24AI"),
 ("prof-adnan-ahmed", "Prof. Dr. Adnan Ahmed", "25AI"),
 ("prof-wazir-ali-jamro", "Dr. Wazir Ali Jamro", "25AI"),
 ("prof-kashif-bhutto", "Engr. Kashif Bhutto", "25AI"),
 ("prof-abbas-ali-ghoto", "Dr. Abbas Ali Ghoto", "25AI"),
 ("prof-saleemullah-bhutto", "Mr. Saleemullah Bhutto", "26AI"),
 ("prof-syed-saeed-ahmed-shah", "Syed Saeed Ahmed Shah", "26AI"),
 ("prof-shuja-shah", "Mr. Shuja Shah", "26AI"),
 ("prof-riaz-hussain-memon", "Engr. Riaz Hussain Memon", "26AI"),
 ("prof-muzaffar-bashir", "Dr. Muzaffar Bashir", "26AI"),
]
TT_DATE = {"23AI": "14-09-2026", "24AI": "14-09-2026", "25AI": "14-09-2026", "26AI": "07-09-2026"}
professor = []
for i, n, a, d, s, dep, so, no in P:
    professor.append(dict(id=i, name=n, aliases=a, designation=d, status=s, department=dep, source=so, verified_date=VERIFIED, notes=no))
for i, n, b in T:
    professor.append(dict(id=i, name=n, aliases="", designation="", status="", department="unknown",
                          source=src_tt(b, TT_DATE[b]), verified_date=VERIFIED,
                          notes="Appears only in timetables; department unknown until confirmed"))

# ------------------------------------------------------------------- Batches
batch = []
for bid, yr, sem, start in [("23AI", "Final Year, 1st Semester", 7, "2026-09-14"),
                            ("24AI", "3rd Year, 1st Semester", 5, "2026-09-14"),
                            ("25AI", "2nd Year, 1st Semester", 3, "2026-09-14"),
                            ("26AI", "1st Year, 1st Semester", 1, "2026-09-07")]:
    batch.append(dict(id=f"batch-{bid}", name=f"{bid} Batch", aliases=bid, year_label=yr,
                      semester_number=sem, start_date=start,
                      source=src_tt(bid, TT_DATE[bid]), verified_date=VERIFIED, notes=""))

# ------------------------------------------------------------------- Courses
# (batch, code, name, theory_cr, lab_cr, notes)
C = [
 ("23AI", "IS", "Information Security", 3, 0, ""),
 ("23AI", "DL", "Deep Learning", 3, 1, ""),
 ("23AI", "PM", "Project Management", 2, 0, ""),
 ("23AI", "TBW", "Technical & Business Writing", 3, 0, "Printed as T&BW"),
 ("24AI", "OS", "Operating Systems", 2, 1, ""),
 ("24AI", "ANNDL", "Artificial Neural Networks & Deep Learning", 3, 1, "Printed as ANN&DL"),
 ("24AI", "CN", "Computer Networks", 2, 1, ""),
 ("24AI", "KRR", "Knowledge Representation & Reasoning", 3, 0, ""),
 ("24AI", "IM", "Introduction to Management", 2, 0, ""),
 ("24AI", "TA", "Theory of Automata", 2, 0, ""),
 ("25AI", "DS", "Data Structures", 3, 1, ""),
 ("25AI", "SWE", "Software Engineering", 3, 0, ""),
 ("25AI", "AI", "Artificial Intelligence", 3, 1, ""),
 ("25AI", "DBS", "Database Systems", 3, 1, ""),
 ("25AI", "SP", "Statistics and Probability", 3, 0, "Printed as S&P"),
 ("26AI", "CF", "Computer Fundamentals", 2, 1, ""),
 ("26AI", "PF", "Programming Fundamentals", 3, 1, ""),
 ("26AI", "IS", "Islamic Studies / Ethics", 2, 0, "Not Information Security (that is 23AI-IS)"),
 ("26AI", "DM", "Discrete Mathematics", 3, 0, ""),
 ("26AI", "FE", "Functional English", 3, 0, ""),
 ("26AI", "AP", "Applied Physics", 2, 0, ""),
 ("26AI", "PC1", "Pre-Calculus-I", 3, 0, "Only for pre-medical students; printed as PC-I / PC-1"),
]
course = []
for b, code, name, th, lab, no in C:
    alias = code if code not in ("TBW", "ANNDL", "SP", "PC1") else {"TBW": "T&BW", "ANNDL": "ANN&DL", "SP": "S&P", "PC1": "PC-I|PC-1"}[code]
    course.append(dict(id=f"course-{b}-{code}", name=name, aliases=alias, code=f"{b}-{code}",
                       credit_hours=f"{th}+{lab}", theory_credits=th, lab_credits=lab, batch=b,
                       source=src_tt(b, TT_DATE[b]), verified_date=VERIFIED, notes=no))

# --------------------------------------------------------------------- Rooms
rooms = {"AI Room 01": "room-ai-01", "AI Room 02": "room-ai-02", "AI Room 03": "room-ai-03",
         "AI Room 04": "room-ai-04", "AI Lab": "room-ai-lab", "CSE Lab": "room-cse-lab"}
room = [dict(id=i, name=n, aliases="", source="AI Dept timetables (photographed 2026-12-18)",
             verified_date=VERIFIED,
             notes="Room name as printed; owning department not stated" if "Lab" in n else "")
        for n, i in rooms.items()]

# ------------------------------------------- Teaching: (course, professor, kind)
TEACH = [
 ("23AI-IS", "prof-intesab-hussain", "theory"),
 ("23AI-DL", "prof-zeeshan-rasool", "theory"), ("23AI-DL", "prof-tooba-ali", "lab"),
 ("23AI-PM", "prof-muniba-memon", "theory"),
 ("23AI-TBW", "prof-shan-kumar", "theory"),
 ("24AI-OS", "prof-atta-muhammad-panhyar", "theory"), ("24AI-OS", "prof-atta-muhammad-panhyar", "lab"),
 ("24AI-ANNDL", "prof-asghar-ali-chandio", "theory"), ("24AI-ANNDL", "prof-tooba-ali", "lab"),
 ("24AI-CN", "prof-faryal-arshad", "theory"), ("24AI-CN", "prof-faryal-arshad", "lab"),
 ("24AI-KRR", "prof-muniba-memon", "theory"),
 ("24AI-IM", "prof-wajahat-ali-wassan", "theory"), ("24AI-IM", "prof-asghar-ali-chandio", "theory"),
 ("24AI-TA", "prof-zeeshan-rasool", "theory"),
 ("25AI-DS", "prof-adnan-ahmed", "theory"), ("25AI-DS", "prof-tooba-ali", "lab"),
 ("25AI-SWE", "prof-muniba-memon", "theory"),
 ("25AI-AI", "prof-wazir-ali-jamro", "theory"), ("25AI-AI", "prof-kashif-bhutto", "lab"),
 ("25AI-DBS", "prof-asghar-ali-chandio", "theory"), ("25AI-DBS", "prof-asghar-ali-chandio", "lab"),
 ("25AI-SP", "prof-abbas-ali-ghoto", "theory"),
 ("26AI-CF", "prof-zeeshan-rasool", "theory"), ("26AI-CF", "prof-zeeshan-rasool", "lab"),
 ("26AI-PF", "prof-atta-muhammad-panhyar", "theory"), ("26AI-PF", "prof-atta-muhammad-panhyar", "lab"),
 ("26AI-IS", "prof-saleemullah-bhutto", "theory"),
 ("26AI-DM", "prof-syed-saeed-ahmed-shah", "theory"),
 ("26AI-FE", "prof-shuja-shah", "theory"),
 ("26AI-AP", "prof-riaz-hussain-memon", "theory"),
 ("26AI-PC1", "prof-muzaffar-bashir", "theory"),
]

# ------------------------- Sessions: (batch-code, kind, day, start, end, room)
S = [
 # 23AI (Friday is Thesis Day, no classes)
 ("23AI-TBW", "TH", "Monday", "08:30", "10:30", "AI Room 02"),
 ("23AI-DL", "TH", "Monday", "11:00", "12:00", "AI Room 02"),
 ("23AI-DL", "TH", "Tuesday", "08:30", "10:30", "AI Room 02"),
 ("23AI-PM", "TH", "Tuesday", "11:00", "13:00", "AI Room 02"),
 ("23AI-IS", "TH", "Wednesday", "08:30", "10:30", "AI Room 02"),
 ("23AI-DL", "PR", "Wednesday", "11:00", "14:00", "AI Lab"),
 ("23AI-TBW", "TH", "Thursday", "08:30", "09:30", "AI Room 02"),
 ("23AI-IS", "TH", "Thursday", "09:30", "10:30", "AI Room 02"),
 # 24AI
 ("24AI-CN", "TH", "Monday", "08:30", "10:30", "AI Room 01"),
 ("24AI-ANNDL", "TH", "Monday", "11:00", "13:00", "AI Room 01"),
 ("24AI-OS", "PR", "Monday", "13:00", "14:00", "CSE Lab"),
 ("24AI-OS", "PR", "Tuesday", "08:30", "10:30", "CSE Lab"),
 ("24AI-ANNDL", "PR", "Tuesday", "11:00", "14:00", "AI Lab"),
 ("24AI-CN", "PR", "Wednesday", "08:30", "10:30", "CSE Lab"),
 ("24AI-KRR", "TH", "Wednesday", "11:00", "13:00", "AI Room 01"),
 ("24AI-OS", "TH", "Thursday", "08:30", "10:30", "AI Room 01"),
 ("24AI-IM", "TH", "Thursday", "11:00", "13:00", "AI Room 01"),
 ("24AI-KRR", "TH", "Thursday", "13:00", "14:00", "AI Room 01"),
 ("24AI-TA", "TH", "Friday", "08:30", "10:30", "AI Room 01"),
 ("24AI-ANNDL", "TH", "Friday", "10:30", "11:30", "AI Room 01"),
 # 25AI
 ("25AI-AI", "TH", "Monday", "08:30", "10:30", "AI Room 03"),
 ("25AI-DS", "TH", "Monday", "11:00", "12:00", "AI Room 03"),
 ("25AI-DS", "PR", "Monday", "12:00", "15:00", "CSE Lab"),
 ("25AI-DS", "TH", "Tuesday", "08:30", "10:30", "AI Room 03"),
 ("25AI-SP", "TH", "Tuesday", "11:00", "12:00", "AI Room 03"),
 ("25AI-DBS", "TH", "Tuesday", "12:00", "13:00", "AI Room 03"),
 ("25AI-AI", "TH", "Tuesday", "13:00", "14:00", "AI Room 03"),
 ("25AI-DBS", "TH", "Wednesday", "08:30", "10:30", "AI Room 03"),
 ("25AI-AI", "PR", "Wednesday", "11:00", "14:00", "CSE Lab"),
 ("25AI-SWE", "TH", "Thursday", "08:30", "10:30", "AI Room 03"),
 ("25AI-SP", "TH", "Thursday", "11:00", "13:00", "AI Room 03"),
 ("25AI-DBS", "PR", "Friday", "08:30", "10:30", "CSE Lab"),
 ("25AI-SWE", "TH", "Friday", "10:30", "11:30", "AI Room 03"),
 # 26AI (Friday last slot printed '12:30 am'; corrected to 12:30 pm)
 ("26AI-PF", "TH", "Monday", "08:30", "10:30", "AI Room 04"),
 ("26AI-DM", "TH", "Monday", "11:00", "12:00", "AI Room 04"),
 ("26AI-PC1", "TH", "Monday", "12:00", "13:00", "AI Room 04"),
 ("26AI-AP", "TH", "Tuesday", "08:30", "10:30", "AI Room 04"),
 ("26AI-FE", "TH", "Tuesday", "11:00", "12:00", "AI Room 04"),
 ("26AI-PF", "PR", "Tuesday", "12:00", "15:00", "CSE Lab"),
 ("26AI-FE", "TH", "Wednesday", "08:30", "10:30", "AI Room 04"),
 ("26AI-PF", "TH", "Wednesday", "11:00", "12:00", "AI Room 04"),
 ("26AI-CF", "PR", "Wednesday", "12:00", "15:00", "CSE Lab"),
 ("26AI-IS", "TH", "Thursday", "08:30", "10:30", "AI Room 04"),
 ("26AI-CF", "TH", "Thursday", "11:00", "13:00", "AI Room 04"),
 ("26AI-DM", "TH", "Friday", "08:30", "10:30", "AI Room 04"),
 ("26AI-PC1", "TH", "Friday", "10:30", "12:30", "AI Room 04"),
]
KIND = {"TH": "theory", "PR": "lab"}
timeslot, sched, held = [], [], []
for ccode, k, day, st, en, rm in S:
    b = ccode.split("-")[0]
    sid = f"slot-{ccode}-{k}-{day[:3].lower()}-{st.replace(':','')}"
    cname = next(c["name"] for c in course if c["code"] == ccode)
    note = "Printed '12:30 am', corrected to 12:30 pm" if (ccode == "26AI-PC1" and day == "Friday") else ""
    timeslot.append(dict(id=sid, name=f"{cname} ({b}) {day} {st}-{en} ({KIND[k]})", aliases="",
                         day=day, start=st, end=en, kind=KIND[k],
                         source=src_tt(b, TT_DATE[b]), verified_date=VERIFIED, notes=note))
    sched.append(dict(from_id=f"course-{ccode}", to_id=sid, source=src_tt(b, TT_DATE[b]), verified_date=VERIFIED, notes=""))
    held.append(dict(from_id=sid, to_id=rooms[rm], source=src_tt(b, TT_DATE[b]), verified_date=VERIFIED, notes=""))

# ------------------------------------------------------- Relationship tables
works_in = [dict(from_id=p["id"], to_id="dept-ai", source=p["source"], verified_date=VERIFIED, notes="")
            for p in professor if p["department"] == "dept-ai"]
studies = [dict(from_id=f"batch-{c['batch']}", to_id=c["id"], source=c["source"], verified_date=VERIFIED, notes="") for c in course]
teaches = [dict(from_id=p, to_id=f"course-{c}", kind=k, source=src_tt(c.split('-')[0], TT_DATE[c.split('-')[0]]),
                verified_date=VERIFIED, notes="") for c, p, k in TEACH]

# ------------------------------------------------------------------ Validate
def ids(rows): return {r["id"] for r in rows}
errors = []
node_ids = ids(university) | ids(department) | ids(professor) | ids(batch) | ids(course) | ids(room) | ids(timeslot)
for name, rows in [("WORKS_IN", works_in), ("STUDIES", studies), ("TEACHES", teaches),
                   ("SCHEDULED_AT", sched), ("HELD_IN", held)]:
    for r in rows:
        for end in ("from_id", "to_id"):
            if r[end] not in node_ids:
                errors.append(f"{name}: unknown id {r[end]}")
for name, rows in [("professor", professor), ("course", course), ("timeslot", timeslot)]:
    if len(ids(rows)) != len(rows):
        errors.append(f"duplicate ids in {name}")
for s in timeslot:
    a = datetime.strptime(s["start"], "%H:%M"); b = datetime.strptime(s["end"], "%H:%M")
    if b <= a:
        errors.append(f"bad time range {s['id']}")
# every course should have a theory teacher and at least one session
for c in course:
    if not any(t["to_id"] == c["id"] and t["kind"] == "theory" for t in teaches):
        errors.append(f"no theory teacher: {c['id']}")
    if not any(r["from_id"] == c["id"] for r in sched):
        errors.append(f"no scheduled session: {c['id']}")
if errors:
    print("ERRORS:"); [print(" -", e) for e in errors]; sys.exit(1)

# --------------------------------------------------------------------- Write
def write(fname, cols, rows):
    with open(os.path.join(OUT, fname), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print(f"{fname:28} {len(rows):3} rows")

write("nodes_University.csv", BASE + ["city", "province", "country", "email", "phone", "website", "notes"], university)
write("nodes_Department.csv", BASE + ["email", "phone", "website", "notes"], department)
write("nodes_Professor.csv", BASE + ["designation", "status", "department", "notes"], professor)
write("nodes_Batch.csv", BASE + ["year_label", "semester_number", "start_date", "notes"], batch)
write("nodes_Course.csv", BASE + ["code", "credit_hours", "theory_credits", "lab_credits", "batch", "notes"], course)
write("nodes_Room.csv", BASE + ["notes"], room)
write("nodes_TimeSlot.csv", BASE + ["day", "start", "end", "kind", "notes"], timeslot)
R = ["from_id", "to_id", "source", "verified_date", "notes"]
write("rels_WORKS_IN.csv", R, works_in)
write("rels_STUDIES.csv", R, studies)
write("rels_TEACHES.csv", R[:2] + ["kind"] + R[2:], teaches)
write("rels_SCHEDULED_AT.csv", R, sched)
write("rels_HELD_IN.csv", R, held)
print("\nAll checks passed.")
