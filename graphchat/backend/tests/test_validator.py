"""Safety tests: write queries must never pass the validator."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.validator import Unsafe, validate

BAD = [
    "MATCH (c:Course) DETACH DELETE c",
    "MERGE (c:Course {id:'x'}) RETURN c",
    "CREATE (c:Course) RETURN c",
    "MATCH (c:Course) SET c.name = 'x' RETURN c",
    "MATCH (c:Course) REMOVE c.name RETURN c",
    "DROP CONSTRAINT entity_id",
    "LOAD CSV FROM 'file:///a.csv' AS row RETURN row",
    "CALL db.labels()",
    "match (c:Course) delete c",
    "MATCH (c:Course) RETURN c; MATCH (r:Room) RETURN r",
    "MATCH (c:Course) RETURN c // hidden",
    "MATCH (a:_AuditLog) RETURN a",
    "MATCH (n) RETURN n",
    "MATCH (c:Course), (x) RETURN x",
    "MATCH p = (x) RETURN x",
    "MATCH (x {user:'admin'}) RETURN x",
    "RETURN 1",
]

GOOD = [
    "MATCH (c:Course) WHERE c.name = 'Set Theory' RETURN c.name",
    "MATCH (c:Course) RETURN c.name LIMIT 5",
    "MATCH (c:Course) RETURN c.name;",
    "```cypher\nMATCH (c:Course) RETURN c.name\n```",
    "MATCH (p:Professor)-[:TEACHES]->(c:Course), (p)-[:WORKS_IN]->(d:Department) RETURN p.name",
]


@pytest.mark.parametrize("query", BAD)
def test_unsafe_query_is_rejected(query):
    with pytest.raises(Unsafe):
        validate(query)


@pytest.mark.parametrize("query", GOOD)
def test_read_query_is_allowed(query):
    result = validate(query)
    assert result.startswith("MATCH")
    assert result.count("LIMIT") == 1