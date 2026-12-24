from app import db

# (question, Cypher, minimum rows, maximum rows)
Q = [
 ("Who teaches KRR in 24AI?", "MATCH (p:Professor)-[r:TEACHES]->(c {id:'course-24AI-KRR'}) RETURN p.name, r.kind", 1, 99),
 ("When and where is KRR held?", "MATCH ({id:'course-24AI-KRR'})-[:SCHEDULED_AT]->(t) OPTIONAL MATCH (t)-[:HELD_IN]->(m) RETURN t.day, t.start, t.end, m.name", 2, 99),
 ("What does 25AI study?", "MATCH (b:Batch)-[:STUDIES]->(c) WHERE b.id CONTAINS '25AI' RETURN c.name", 1, 99),
 ("Which room is the 23AI DL lab?", "MATCH ({id:'course-23AI-DL'})-[:SCHEDULED_AT]->(t {kind:'lab'})-[:HELD_IN]->(m) RETURN m.name", 1, 99),
 ("Who works in the AI department?", "MATCH (p:Professor)-[:WORKS_IN]->({id:'dept-ai'}) RETURN p.name", 1, 99),
 ("How many courses does Muniba Memon teach?", "MATCH ({id:'prof-muniba-memon'})-[:TEACHES]->(c) WITH count(DISTINCT c) AS courses WHERE courses > 0 RETURN courses", 1, 1),
 ("24AI Monday timetable?", "MATCH (b:Batch)-[:STUDIES]->(c)-[:SCHEDULED_AT]->(t) WHERE b.id CONTAINS '24AI' AND toLower(t.day) STARTS WITH 'mon' RETURN c.name, t.start, t.end ORDER BY t.start", 1, 99),
 ("Who teaches 26AI courses?", "MATCH (b:Batch)-[:STUDIES]->(c)<-[:TEACHES]-(p) WHERE b.id CONTAINS '26AI' RETURN DISTINCT c.name, p.name", 1, 99),
 ("What can 'IS' mean?", "MATCH (c:Course) WHERE c.id IN ['course-23AI-IS','course-26AI-IS'] RETURN c.id, c.name", 2, 2),
 ("What is held in AI room 1?", "MATCH (t)-[:HELD_IN]->({id:'room-ai-01'}) RETURN t.name", 1, 99),
 ("Who is 'Atta Muhammad'?", "MATCH (p:Professor) WHERE p.name = 'Atta Muhammad' OR 'Atta Muhammad' IN p.aliases RETURN p.name", 2, 99),
 ("Admissions email?", "MATCH (:University)-[:HAS_OFFICE]->(o) RETURN o.name, o.email", 1, 99),
 ("Which portals are provided?", "MATCH (:University)-[:PROVIDES]->(x:Portal) RETURN x.name", 3, 3),
 ("Who received achievements?", "MATCH (d)-[:RECEIVED]->(a:Achievement) RETURN d.name, a.name", 1, 99),
 ("ANNDL prerequisites? (not collected)", "MATCH ({id:'course-24AI-ANNDL'})-[]->(c:Course) RETURN c.name", 0, 0),
]

passed = 0
with db.read_session() as s:
    for number, (question, query, low, high) in enumerate(Q, 1):
        rows = [r.data() for r in s.run(query)]
        ok = low <= len(rows) <= high
        passed += ok
        print(f"\n{number}. {'PASS' if ok else 'FAIL'}  {question}  ({len(rows)} rows)")
        for row in rows[:5]:
            print("   ", row)
print(f"\n{passed}/{len(Q)} passed")
db.close()