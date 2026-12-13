# EDUVAULT — Development Progress Tracker

**Last Updated:** 2026-12-05  
**Current Status:** Phases 1–10 Implemented & Automated Backend/Web Test Suites Passing

---

## Automated Verification Summary

| Suite / Gate | Command | Result |
|---|---|---|
| **Backend Pytest E2E & Security Suite** | `python -m pytest -v` | ✅ **7 / 7 passed** (`test_eduvault_e2e.py` + `test_phases_extended.py`) |
| **Alembic Database Migration** | `alembic upgrade head` | ✅ **Passed** (`8982243fdfcc_initial_eduvault_schema.py`) |
| **Development Seed Script** | `python -m scripts.seed` | ✅ **Passed** |
| **Web TypeScript + Vite Production Build** | `npm run build` | ✅ **Passed (0 errors, 0 warnings, 21 code-split chunks < 500 kB)** |
| **Web Frontend Automated Checks** | `npm test` (`node --test`) | ✅ **5 / 5 passed** (Zod schemas, routes, theme modes, i18n locales, bundle sizes) |
| **Flutter SDK / Docker / Live PostgreSQL** | External host binaries | ⚠️ **Source & tests authored; binaries (`flutter`, `docker`, `psql`) not installed on local Windows host** |

---

## Completed Modules by Phase

- [x] **Critical Audit Security & Workflow Fixes (7/7 Resolved & Tested)**
  1. Signed 5-minute scoped JWT required for PDF downloads (`POST /credentials/{id}/download-link` + `GET /credentials/{id}/pdf?dl=...`; unauthenticated requests return `401`).
  2. Lecturers restricted strictly to assigned courses (`403` on unassigned courses).
  3. Guardian permission flags (`can_view_results`, `can_view_attendance`, `can_download_reports`) enforced + student `PATCH /student/guardians/{id}`.
  4. Paid transcripts blocked (`402`) until fee is settled via payment checkout or waived by an authorized officer (`POST /transcripts/requests/{id}/waive-fee`).
  5. Fail-closed PostgreSQL Row-Level Security (`infrastructure/deployment/postgres_rls.sql` + `deps.py`).
  6. Employer organizations start `is_verified=False` and require platform verification (`POST /verifications/organizations/{id}/verify`) before requesting candidate records (`403`).
  7. Full `/billing/checkout` callback & verification route (`CheckoutCallbackPage.tsx`) + live Stripe (`t=<ts>,v1=<hex>`), Paystack (HMAC-SHA512), and Flutterwave API integration.

- [x] **Phase 1: Foundation** — FastAPI modular monolith, SQLAlchemy 2.0 (25 normalized tables), Alembic migration, Argon2id, JWT + rotating refresh tokens with reuse family revocation, TOTP 2FA, single-use password reset, email verification, active session revocation, new-IP login alerts, sliding-window rate limiter (`429`), React + TypeScript + Tailwind + Light/Dark/System theme toggle, Zod validation.
- [x] **Phase 2: Institution Management** — 3-step guided onboarding wizard, logo & accreditation upload with magic-byte & EICAR/executable signature scanning, Super Admin approval + Ed25519 keypair provisioning, faculties/departments/programmes/courses CRUD, staff roles & deactivation, student registration, CSV/XLSX templates & bulk import preview/commit.
- [x] **Phase 3: Academic Engine** — Academic sessions & semesters/terms, configurable global grading schemes (no hardcoded country assumptions), course registration, draft score entry, bulk CSV/XLSX score upload, missing-score & boundary anomaly detection, multi-level approval (`draft` → `submitted` → `exam_officer_approved` → `registrar_approved` → `published`), immutable result correction workflow, graduation eligibility check, secondary-school class standings.
- [x] **Phase 4: Student & Parent Experience** — Student portal (CGPA, credits, standing, Recharts GPA/CGPA trend, notifications), verified guardian invitation codes (`GRD-...`), granular guardian permission toggles, Parent portal for multiple wards, Account Security & 2FA panel.
- [x] **Phase 5: Transcript Engine** — Institution-branded ReportLab PDF transcripts with QR codes, signatory block, SHA-256 canonical JSON hash + PDF byte hash, Ed25519 digital signatures, transcript preview, fee payment/waiver, credential revocation registry.
- [x] **Phase 6: Third-Party Verification & Sharing** — Public QR/code & uploaded PDF hash verifier (all 6 cryptographic outcomes), student share links with expiry, max-views, semester scoping & access logs, Employer/Verifying Org portal, candidate-consented verification requests & downloadable PDF verification reports.
- [x] **Phase 7: Commercialization & Billing** — Institutional, Student, and Employer plans, Stripe/Paystack/Flutterwave gateway service, amount/currency cross-checked webhook settlement, PDF invoice downloads, payment refunds, Super Admin plan editor & revenue analytics.
- [x] **Phase 8: Mobile Application (`apps/mobile/`)** — Flutter codebase (Android & iOS) with Riverpod, GoRouter, Dio refresh-token rotation interceptor, encrypted offline student profile cache (`FlutterSecureStorage`) wiped on logout, biometric login (`local_auth`), student results, transcripts & share sheet, guardian portal, QR scanner (`mobile_scanner`), Light/Dark/System theme selector, and widget test (`test/widget_test.dart`).
- [x] **Phase 9: Global Features & Ecosystem** — i18next (EN, FR, ES, AR + RTL), multi-currency plans, GDPR/NDPA data export & account deactivation, scoped ERP/SIS `X-API-Key` authentication & usage tracking, tenant-isolated global search, CSV / Excel `.xlsx` / PDF report exports, modular blockchain anchor interface.
- [x] **Phase 10: Testing, Marketing Website, Docs & Deployment** — Complete public website (`/`, `/about`, `/solutions`, `/security`, `/faq`, `/privacy`, `/terms`, `/verify`), all 17 required documentation guides under root and `docs/`, GitHub Actions CI (`.github/workflows/ci.yml`), Docker Compose & AWS ECS/RDS/S3 deployment configurations.

---

## Known Host Environment Notes
- `flutter`, `docker`, and `psql` are not installed on the current Windows workstation. Once installed on a developer/CI machine, run `docker compose up --build` for PostgreSQL 16 + Redis + Celery and `flutter create --platforms=android,ios . && flutter test` inside `apps/mobile/`.
