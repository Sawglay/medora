# Medora API

Base path: `/api/v1`. Interactive docs run at `/api/docs` on the backend.

Log in with `POST /auth/login`, then send `Authorization: Bearer <token>`.

Every error has the shape `{"error": {"code", "message", "message_th", "details"}}`.

## Auth

| Method | Path | Login | Notes |
|---|---|---|---|
| POST | `/auth/register` | no |  |
| POST | `/auth/login` | no |  |
| GET | `/auth/me` | yes |  |
| POST | `/auth/logout` | yes |  |

## Patients

| Method | Path | Login | Notes |
|---|---|---|---|
| POST | `/patients/me/registration` | yes |  |
| GET | `/patients/me` | yes |  |
| PUT | `/patients/me` | yes |  |
| GET | `/patients` | yes |  |
| POST | `/patients` | yes |  |
| GET | `/patients/{patient_id}` | yes |  |
| PUT | `/patients/{patient_id}` | yes |  |

## Catalog

| Method | Path | Login | Notes |
|---|---|---|---|
| GET | `/departments` | no |  |
| POST | `/departments` | yes |  |
| PUT | `/departments/{department_id}` | yes |  |
| GET | `/specializations` | no |  |
| POST | `/specializations` | yes |  |
| GET | `/services` | no |  |
| POST | `/services` | yes |  |
| PUT | `/services/{service_id}` | yes |  |
| GET | `/doctors` | no |  |
| POST | `/doctors` | yes |  |
| GET | `/doctors/{doctor_id}` | no |  |
| PUT | `/doctors/{doctor_id}` | yes |  |
| DELETE | `/doctors/{doctor_id}` | yes | Doctors are deactivated, never deleted, because appointment history refers to them. |
| POST | `/doctors/{doctor_id}/availability` | yes |  |
| DELETE | `/doctors/{doctor_id}/availability/{availability_id}` | yes |  |
| GET | `/slots` | no | Bookable slots only. Always computed from PostgreSQL at request time. |
| POST | `/slots` | yes |  |
| GET | `/slots/manage` | yes |  |
| POST | `/slots/generate` | yes |  |
| PUT | `/slots/{slot_id}` | yes |  |

## Appointments

| Method | Path | Login | Notes |
|---|---|---|---|
| GET | `/appointments/me` | yes |  |
| POST | `/appointments` | yes |  |
| GET | `/appointments` | yes |  |
| GET | `/appointments/{appointment_id}` | yes |  |
| POST | `/appointments/{appointment_id}/cancel` | yes |  |
| POST | `/appointments/{appointment_id}/reschedule` | yes |  |
| PATCH | `/appointments/{appointment_id}/status` | yes |  |

## Stats

| Method | Path | Login | Notes |
|---|---|---|---|
| GET | `/stats/overview` | yes |  |

## Admin

| Method | Path | Login | Notes |
|---|---|---|---|
| GET | `/admin/staff` | yes |  |
| POST | `/admin/staff` | yes |  |
| PUT | `/admin/staff/{staff_id}` | yes |  |
| GET | `/admin/audit-logs` | yes |  |
| GET | `/admin/settings` | yes |  |
| PUT | `/admin/settings` | yes |  |

## Chat

| Method | Path | Login | Notes |
|---|---|---|---|
| POST | `/chat/sessions` | yes |  |
| GET | `/chat/sessions/latest` | yes |  |
| GET | `/chat/sessions/{session_id}` | yes |  |
| POST | `/chat/sessions/{session_id}/messages` | yes |  |
| POST | `/chat/sessions/{session_id}/select-slot` | yes |  |
| POST | `/chat/sessions/{session_id}/decision` | yes |  |
| GET | `/chat/status` | no |  |

## Hospital

| Method | Path | Login | Notes |
|---|---|---|---|
| GET | `/hospital/info` | no |  |
| GET | `/hospital/faqs` | no |  |
| GET | `/health` | no |  |
