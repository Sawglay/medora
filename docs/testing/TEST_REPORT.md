# Medora test report

Run on 2 November 2026, on the code in this package.

**Summary:** the workflow works end to end on real PostgreSQL in a real browser. The AI's language understanding has not been tested, because no GPT model was reachable. Real Neo4j and the Docker images have not been run either. Those checks are listed under "Not yet tested", with commands.

## How to read the results

| Label | Meaning |
|---|---|
| Live | Ran for real: real PostgreSQL, real browser, real HTTP |
| Stand-in | Ran the real code path against a substitute, so it proves the plumbing only |
| Not measured | No result exists, and none is claimed |

The substitutes:

- **LLM:** `backend/scripts/offline_llm_stub.py`, a keyword-rule server that speaks the OpenAI API. Medora reaches it through the real OpenAI SDK. It shows that tool calling, gating and failure handling work. It says nothing about how well GPT understands patients.
- **Graph:** FalkorDB, an embedded openCypher engine, runs Medora's actual Cypher. It shows the query logic works. It does not show the Neo4j connection, constraints or sync work on a Neo4j server.

## Automated results

| Suite | Result | Label |
|---|---|---|
| Backend pytest | 135 of 135 passed, 91% line coverage of `app/` | Live PostgreSQL; LLM and graph are stand-ins |
| Frontend unit tests | 5 of 5 passed | Live |
| Browser acceptance run (`frontend/e2e/acceptance.cjs`) | 18 of 18 steps passed, on two consecutive runs, through the production build behind nginx | Live browser and PostgreSQL; LLM is a stand-in |
| 20 scripted conversations (`scripts/evaluate.py --stub`) | 20 of 20 passed | LLM is a stand-in |
| Concurrent booking | 20 simultaneous attempts on one slot: 1 succeeded, 19 refused | Live |
| Direct SQL double booking | Refused by the unique index | Live |
| `docker compose config` | Valid, with and without the stub profile | Config check only: containers were not started |
| nginx config | Served the production build and proxied the API, using a local nginx with the shipped config (host and port adjusted) | Live |
| Alembic | Upgrade and full downgrade both ran | Live |

## Scenarios A to J

| Scenario | Result | Evidence | Label |
|---|---|---|---|
| A. Successful registration | Pass | Patient ID issued only after confirmation | Stand-in LLM, live database |
| B. Incomplete registration | Pass | Asked only for the phone number | Stand-in LLM |
| C. Doctor discovery | Pass | Both cardiologists returned, from the database | Stand-in LLM and stand-in graph |
| D. Successful appointment | Pass | Appointment ID issued and row present in PostgreSQL | Stand-in LLM, live database |
| E. Unavailable appointment | Pass | Slot taken between summary and confirm: nothing booked, alternatives offered | Live booking logic |
| F. Duplicate booking | Pass | 1 of 20 concurrent attempts won; repeated requests with one key made one booking | Live |
| G. Staff management | Pass | Staff viewed, edited and changed status in the browser | Live |
| H. Unauthorized access | Pass | 403 for patients on staff and admin routes, including with a forged role claim | Live |
| I. Appointment cancellation | Pass | Slot was bookable again by another patient | Live |
| J. Bilingual conversation | Pass for the plumbing | Thai registration and booking completed in the browser | Stand-in LLM: Thai understanding not tested |

## Error scenarios

All 12 are covered by automated tests. Missing fields, invalid phone, email and dates, unknown doctors, unavailable slots, duplicate bookings, expired sessions, database failure, AI failure, wrong permissions and unsupported questions each return a clear message and a way forward. The database failure was simulated.

## Evaluation targets

| Metric | Target | Result | Status |
|---|---|---|---|
| Double bookings | 0 | 0 | **Met** on live PostgreSQL, including under concurrency |
| Appointment correctness | 100% in test scenarios | 100% (3 of 3 scripted bookings) with the stand-in | Booking logic met; **not yet measured with GPT** |
| Registration completion | ≥90% | 100% (6 of 6) with the stand-in | **Not measured with GPT**: the stand-in figure does not count |
| Required-field accuracy | ≥95% | 100% (29 of 29) with the stand-in | **Not measured with GPT**: the stand-in figure does not count |
| Task completion time | Against manual workflow | No manual baseline | **Not measured** |
| User satisfaction | ≥4/5 | No participants | **Not measured** |

The stand-in's 100% figures come from conversations its rules were written to handle, so please don't quote them as results. For the report, run `python -m scripts.evaluate` with a real key and use `docs/testing/evaluation-gpt.json`. Task time and satisfaction need a small user study comparing Medora with a paper or web form.

## Not yet tested

| What | Why | How to test it |
|---|---|---|
| Real GPT behaviour, English and Thai | No API key, and OpenAI is unreachable from the build environment | `python -m scripts.evaluate`, then try the walkthrough by hand |
| Default model `gpt-6-luna` | Chosen from OpenAI's deprecation page, since gpt-4o-mini shuts down on 14 January 2027. Its behaviour with strict tool schemas is untested. | Change `OPENAI_MODEL` if it is unavailable on your account |
| Neo4j server | The server could not be downloaded in the build environment | README, "Real Neo4j" |
| Docker images | Docker has no running daemon there, and registries were blocked | `docker compose up --build` |
| Screen readers, real phones, Windows | Not available | Manual check. Layout was checked in Chromium at 390px and 1280px wide |
| Thai wording | Written by the same AI, not reviewed by a native speaker | Have a Thai speaker read `frontend/src/contexts/strings.ts`, `backend/app/ai/text.py` and the FAQs |

## Defects found by testing, and fixed

| Defect | Effect | Fix |
|---|---|---|
| Retrieval threshold too low | Unrelated questions received hospital answers | Measured scores on 27 questions and set 0.30 |
| Retry waiting behind its own original request | A repeated request got "slot unavailable" instead of the booking | Check the idempotency key again after taking the lock |
| Slot generation count | The API reported -1 slots created | Count the returned rows |
| Chat history window | In a long one-field-at-a-time registration, the earliest answers dropped out of the model's context | Drop old tool detail first and keep patient answers |
| Evaluation metrics | A crashed scenario vanished from the denominator and inflated the score | Denominators now come from the scenario list |
| Calendar on phones | Hidden status text caused sideways scrolling | Contained it within its row |

## Known limitations

**Security and privacy**
- Logout discards the token in the browser, but the token stays valid on the server until it expires (60 minutes).
- The token is kept in browser storage. Production would use secure cookies.
- Only login has rate limiting. The chat endpoint has none, so a user could run up API cost.
- PDPA support covers the notice, consent record, data minimisation, audit log and retention. There is no self-service export or deletion, and no legal review has happened.

**AI**
- The emergency notice is a keyword match, so it will miss many phrasings. It is a safety prompt, not triage.
- The reply guard catches common phrasings of false success, not every possible wording.
- The retrieval threshold rests on a small question set.

**Features**
- Staff cannot reschedule or book for a patient in the interface. The API supports both.
- In the interface, administrators can add services but not edit or remove them. The API can update services. Specializations can be added through the API only.
- Admin edits to FAQs are not implemented; FAQs come from the seed data.
- The Kaggle dataset is not loaded. All records are generated, so no historical row can be mistaken for live availability.
- Seeded slots last 6 weeks.
- The dashboard and the patient's appointment list update on page load, not by live push.
