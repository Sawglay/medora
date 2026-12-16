# Database

![ER diagram](er-diagram.png)

Source: `er-diagram.mmd`. Schema lives in `backend/app/models/__init__.py`, and Alembic migrations in `backend/migrations`.

## Tables

| Table | Purpose |
|---|---|
| roles, users | Accounts, password hashes, consent record, login lockout |
| patients | Patient identity and contact details, with a unique `patient_code` |
| registrations | Each registration event: channel, reason for visit, preferred department |
| staff | Staff profile linked to a user |
| departments, services | Hospital structure, in English and Thai |
| doctors, specializations, doctor_specializations | Doctors and their many-to-many specializations |
| doctor_availability | Weekly working pattern, used to generate slots |
| appointment_slots | Concrete bookable times; unique per doctor and start time |
| appointments | Bookings, with status history fields and an idempotency key |
| conversations | Chat session, transcript and pending action; purged after 24 hours |
| hospital_faqs | Bilingual FAQ content for retrieval |
| audit_logs | Who did what, when, from where |
| system_settings | Administrator-managed configuration |

## Relationships

- A user has one role. A user may own one patient record or one staff record. Patients registered by staff at the counter have no user.
- A department has many doctors and services. A doctor belongs to one department and has many specializations.
- A doctor has many slots. A slot has any number of cancelled appointments, and at most one active appointment.

## The double-booking guarantee

```sql
CREATE UNIQUE INDEX uq_appointment_active_slot ON appointments (slot_id) WHERE status <> 'cancelled';
```

Even code that bypasses the booking engine cannot create a second active booking for a slot. A test proves this with a direct insert. Cancelling frees the slot automatically, because cancelled rows fall outside the index.

Times are stored as `timestamptz` and shown in Asia/Bangkok.
