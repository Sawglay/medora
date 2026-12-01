"""Cypher used by Medora. Availability is deliberately absent: it lives only in PostgreSQL."""

CONSTRAINTS = [
    "CREATE CONSTRAINT hospital_id IF NOT EXISTS FOR (n:Hospital) REQUIRE n.pg_id IS UNIQUE",
    "CREATE CONSTRAINT department_id IF NOT EXISTS FOR (n:Department) REQUIRE n.pg_id IS UNIQUE",
    "CREATE CONSTRAINT doctor_id IF NOT EXISTS FOR (n:Doctor) REQUIRE n.pg_id IS UNIQUE",
    "CREATE CONSTRAINT specialization_id IF NOT EXISTS FOR (n:Specialization) REQUIRE n.pg_id IS UNIQUE",
    "CREATE CONSTRAINT service_id IF NOT EXISTS FOR (n:Service) REQUIRE n.pg_id IS UNIQUE",
]

CLEAR = "MATCH (n) WHERE n:Hospital OR n:Department OR n:Doctor OR n:Specialization OR n:Service DETACH DELETE n"

UPSERT_HOSPITAL = "MERGE (h:Hospital {pg_id: 1}) SET h.name_en = $name_en, h.name_th = $name_th"

UPSERT_DEPARTMENTS = """
UNWIND $rows AS row
MERGE (d:Department {pg_id: row.id})
SET d.code = row.code, d.name_en = row.name_en, d.name_th = row.name_th, d.active = row.active, d.terms = row.terms
WITH d
MATCH (h:Hospital {pg_id: 1})
MERGE (h)-[:HAS_DEPARTMENT]->(d)
"""

UPSERT_SPECIALIZATIONS = """
UNWIND $rows AS row
MERGE (s:Specialization {pg_id: row.id})
SET s.name_en = row.name_en, s.name_th = row.name_th, s.terms = row.terms
"""

UPSERT_DOCTORS = """
UNWIND $rows AS row
MERGE (doc:Doctor {pg_id: row.id})
SET doc.full_name = row.full_name, doc.full_name_th = row.full_name_th, doc.active = row.active
WITH doc, row
MATCH (dep:Department {pg_id: row.department_id})
MERGE (dep)-[:HAS_DOCTOR]->(doc)
"""

LINK_SPECIALIZATIONS = """
UNWIND $rows AS row
MATCH (doc:Doctor {pg_id: row.doctor_id}), (s:Specialization {pg_id: row.specialization_id})
MERGE (doc)-[:HAS_SPECIALIZATION]->(s)
"""

UPSERT_SERVICES = """
UNWIND $rows AS row
MERGE (s:Service {pg_id: row.id})
SET s.name_en = row.name_en, s.name_th = row.name_th, s.active = row.active, s.terms = row.terms
WITH s, row
MATCH (dep:Department {pg_id: row.department_id})
MERGE (dep)-[:OFFERS_SERVICE]->(s)
"""

# A patient's phrase ("heart specialist", "ตรวจหัวใจ") matches when it contains a known term or a term contains it.
DOCTORS_BY_SPECIALIZATION = """
MATCH (dep:Department)-[:HAS_DOCTOR]->(doc:Doctor)-[:HAS_SPECIALIZATION]->(s:Specialization)
WHERE doc.active = true AND dep.active = true AND any(t IN s.terms WHERE t CONTAINS $term OR $term CONTAINS t)
RETURN DISTINCT doc.pg_id AS doctor_id
"""

DOCTORS_BY_DEPARTMENT = """
MATCH (dep:Department)-[:HAS_DOCTOR]->(doc:Doctor)
WHERE doc.active = true AND dep.active = true AND any(t IN dep.terms WHERE t CONTAINS $term OR $term CONTAINS t)
RETURN DISTINCT doc.pg_id AS doctor_id
"""

DOCTORS_BY_SERVICE = """
MATCH (dep:Department)-[:OFFERS_SERVICE]->(s:Service), (dep)-[:HAS_DOCTOR]->(doc:Doctor)
WHERE doc.active = true AND dep.active = true AND s.active = true
  AND any(t IN s.terms WHERE t CONTAINS $term OR $term CONTAINS t)
RETURN DISTINCT doc.pg_id AS doctor_id
"""

DOCTOR_GRAPH_CONTEXT = """
MATCH (h:Hospital)-[:HAS_DEPARTMENT]->(dep:Department)-[:HAS_DOCTOR]->(doc:Doctor {pg_id: $doctor_id})
OPTIONAL MATCH (doc)-[:HAS_SPECIALIZATION]->(s:Specialization)
WITH h, dep, doc, collect(DISTINCT s.name_en) AS specializations
OPTIONAL MATCH (dep)-[:OFFERS_SERVICE]->(svc:Service)
RETURN h.name_en AS hospital, dep.name_en AS department, doc.full_name AS doctor, specializations,
       collect(DISTINCT svc.name_en) AS services
"""

COUNT_NODES = "MATCH (n) RETURN count(n) AS nodes"
