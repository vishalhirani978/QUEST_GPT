import re

BANNED = r"\b(CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|LOAD|FOREACH|CALL|GRANT|REVOKE)\b"

class Unsafe(Exception):
    pass

def validate(query):
    q = re.sub(r"^```(?:cypher)?|```$", "", query.strip(), flags=re.I).strip()
    q = q.rstrip(";").strip()
    # blank out strings, so a course called "Set Theory" is not rejected
    bare = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", "''", q)
    if ";" in bare:
        raise Unsafe("multiple statements")
    if "//" in bare or "/*" in bare:
        raise Unsafe("comments")
    if re.search(BANNED, bare, re.I):
        raise Unsafe("write or procedure keyword")
    if re.search(r"\b_(AuditLog|EntityType|RelationType)\b", q):
        raise Unsafe("internal data")
    if re.search(r"(?:\bMATCH|,|=)\s*\(\s*\w*\s*(?:\)(?!\s*[-<])|\{|WHERE\b)", bare, re.I):
        raise Unsafe("unlabelled match")
    if not re.match(r"(MATCH|OPTIONAL MATCH)\b", bare, re.I) or not re.search(r"\bRETURN\b", bare, re.I):
        raise Unsafe("not a read query")
    if not re.search(r"\bLIMIT\s+\d+\s*$", bare, re.I):
        q += "\nLIMIT 50"
    return q