"""Neo4j connection with separate read and write sessions.
Neo4j Community has no user roles, so read-only is enforced by:
  (a) the chatbot only using read_session() (server refuses writes in read mode)
  (b) the validator (Phase 3) blocking write Cypher
Only the admin/import code may call write_session()."""
from neo4j import GraphDatabase, READ_ACCESS, WRITE_ACCESS
from app import config

_driver = GraphDatabase.driver(
    config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD)
)

def read_session():
    return _driver.session(default_access_mode=READ_ACCESS)

def write_session():
    return _driver.session(default_access_mode=WRITE_ACCESS)

def close():
    _driver.close()
