# Architecture

![Architecture](architecture.png)

Source: `architecture.mmd`.

## How a booking flows through the system

1. The patient's message reaches the chat orchestrator, with the patient's identity taken from their login token.
2. The orchestrator sends the conversation and tool schemas to GPT. Schemas are strict, so arguments must match exactly.
3. GPT asks for `search_doctors`. The graph finds relevant doctors, then PostgreSQL supplies their live open times.
4. The patient picks a time. `create_appointment` re-checks it, stores a pending action with a single-use token, and shows a summary. Nothing is saved.
5. The patient confirms. Backend code runs the booking without involving the model: lock the slot row, re-check availability, insert, commit.
6. The success message and slip are built from the committed record.

## Knowledge graph

```
(Hospital)-[:HAS_DEPARTMENT]->(Department)-[:HAS_DOCTOR]->(Doctor)-[:HAS_SPECIALIZATION]->(Specialization)
(Department)-[:OFFERS_SERVICE]->(Service)
```

Example, from `backend/app/knowledge_graph/queries.py`. "Heart specialist" and "ตรวจหัวใจ" both match through terms stored on each node:

```cypher
MATCH (dep:Department)-[:HAS_DOCTOR]->(doc:Doctor)-[:HAS_SPECIALIZATION]->(s:Specialization)
WHERE doc.active = true AND dep.active = true
  AND any(t IN s.terms WHERE t CONTAINS $term OR $term CONTAINS t)
RETURN DISTINCT doc.pg_id AS doctor_id
```

The graph is rebuilt from PostgreSQL at seed time and after each administrator change. If Neo4j is down, discovery falls back to an equivalent search in PostgreSQL, retries after 30 seconds, and labels its source. `/api/v1/health` reports which is in use.

## Hospital knowledge retrieval

FAQs and the files in `data/knowledge_base` are indexed per language with character n-gram TF-IDF. Thai has no spaces between words, so character n-grams work without a Thai word segmenter. Retrieval runs offline and sends nothing to a third party.

A top score below 0.30 returns "not found", and the assistant must say it does not have the information. That threshold came from 27 hand-written questions, so treat it as a starting point.

## Decisions worth defending in a presentation

- **Confirmation lives outside the model.** A prompt can only ask a model to wait. This design means it cannot do otherwise.
- **Slot taps skip the model.** Choosing a time on a card goes straight to the backend, so confirming still works when the AI is down.
- **Failures are explicit.** When OpenAI fails, the patient is told nothing was processed and is pointed to the Book page.
- **Minimal chat retention.** Conversations are purged 24 hours after their last activity. Chat text does go to OpenAI, and the privacy notice says so.
