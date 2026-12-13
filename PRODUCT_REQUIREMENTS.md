# EDUVAULT — Product Requirements Document (PRD)

## 1. Executive Summary

**EDUVAULT** is a white-label-capable, multi-tenant, global SaaS platform for managing, processing, storing, sharing, and cryptographically verifying academic records, transcripts, and digital credentials.

- **Headline:** *"Your Academic Records. Securely Stored. Accessible Anywhere."*
- **Mission:** Eliminate friction, fraud, and delays in academic result processing, transcript issuance, and third-party credential verification across secondary schools, colleges, polytechnics, universities, technical institutes, and professional bodies worldwide.

---

## 2. Target Personas & Roles (RBAC / ABAC)

| Role | Scope | Core Capabilities |
|---|---|---|
| **Platform Super Admin** (`super_admin`, `finance_officer`, `support_officer`, `security_admin`) | Global | Approve/suspend institutions, manage subscription plans, pricing, currencies, platform branding, revenue analytics, transactions, verification oversight, support tickets, security & audit logs. |
| **Institution Administrator** (`institution_admin`) | Tenant (Institution) | Institution onboarding & branding, faculties/departments/programmes/courses, staff & student registration, CSV/XLSX bulk import, academic sessions & grading schemes, final result publication, transcript & verification processing, billing. |
| **Academic Staff / Lecturer** (`lecturer`) | Assigned Courses | View assigned courses & enrolled students, enter or CSV-import CA & exam scores, edit draft scores, submit results for review, view submission history & course analytics. Cannot publish final results without explicit permission. |
| **Examination Officer / Registrar** (`exam_officer`, `registrar`) | Tenant (Institution) | Review submitted scores, anomaly/missing-score detection, grade calculation & validation, multi-level approval/rejection, publish approved results, authorize result corrections, generate & digitally sign official transcripts. |
| **Student** (`student`) | Personal + Enrolled Institutions | View academic profile, published results, GPA/CGPA trends, academic standing; download unofficial statements; request official transcripts; generate time-limited/one-time sharing links; manage parent/guardian access; approve/deny employer verification requests; retain lifetime access post-graduation. |
| **Parent / Guardian / Sponsor** (`parent`) | Authorized Wards | Create account, link to student via verified invitation/consent code (never by student ID alone), view authorized wards' published results, GPA/CGPA summaries, attendance, and notifications; revoke link. |
| **Employer / Recruiter / Verifying Org** (`employer`, `verifying_org`) | Organization | Register organization, verify identity, subscribe to verification plans, submit candidate-consented verification requests, verify uploaded PDFs/QR codes/credential hashes, inspect verification reports & audit history, manage recruitment team. |

---

## 3. Core Functional Domains

### 3.1 Institutional Onboarding & White-Labeling
- Multi-step registration capturing institution name, category (Secondary School, College, Polytechnic, University, TVET, Professional Training, Other), country, state/region, city, physical address, website, official email, phone, accreditation/registration number, logo, authorized representative details, and accreditation documents.
- Pending → Under Review → Approved / Rejected / Suspended lifecycle managed by Platform Super Admin.
- Only approved institutions may publish official results or issue signed credentials.
- Configurable branding per tenant (logo, primary/accent colors, transcript header/footer, white-label domain support).

### 3.2 Flexible Global Academic Engine
- **Hierarchy:** Institution → Faculty/School → Department → Programme → Level/Class → Course/Subject.
- **Calendars:** Academic Sessions → Semesters (1st, 2nd, Summer) or Terms (1st, 2nd, 3rd) → Examination Periods.
- **Secondary School Support:** Junior/Senior classes, 3 terms, CA + Exam breakdown, subject grades, total scores, optional class positions, teacher & principal remarks, attendance summaries.
- **Tertiary Support:** Credit units, course registration, CA + Exam, grade points, Semester GPA, CGPA, academic standing, degree classification, graduation eligibility.
- **Configurable Grading Schemes:** No hardcoded country assumptions. Institutions configure scales (e.g., 4.0, 5.0, 100-point percentage, UK Honours, ECTS), grade bands, pass marks, special statuses (`INC`, `W`, `DEF`, `RESIT`), and repeat/grade-replacement rules.

### 3.3 Result Processing, Approval & Immutable Corrections
1. Lecturer enters/imports scores → automatic validation (bounds, missing scores, duplicates, anomalies).
2. Lecturer submits batch → status `SUBMITTED`.
3. Examination Officer reviews → `EXAM_OFFICER_APPROVED` or `REJECTED` (with reason).
4. Registrar/Admin performs final approval → `REGISTRAR_APPROVED`.
5. Authorized officer publishes → `PUBLISHED` (notifies students and authorized parents).
6. **Immutable History:** Published results are never silently overwritten. Corrections require a formal **Result Correction Request** with justification, approval workflow, version increment, and permanent audit log entry.

### 3.4 Transcript Generation & Digital Credentials
- Types: Unofficial, Official, Interim, Final, Transfer, Consolidated Academic Statement.
- Professionally formatted PDF with institutional logo, student bio, session-by-session courses, credit units, grades, GPA/CGPA, degree classification, authorized signature block, unique document reference number, cryptographic SHA-256 hash, Ed25519/RSA digital signature, and scannable QR code.
- **Transcript Request Workflow:** Request → Purpose/Recipient → Payment (if applicable) → Institutional Review → Generation & Digital Signing → Delivery (Download / Direct Institution-to-Institution / Physical dispatch tracking).

### 3.5 Cryptographic Verification & Public Verification Portal
- Public verification endpoint & UI (`/verify` and `/verify/:verificationCode`): resolves credential ID, checks institution recognition, verifies SHA-256 document hash & asymmetric digital signature, checks revocation registry, returns one of:
  - `AUTHENTIC_AND_VALID`
  - `AUTHENTIC_BUT_REVOKED`
  - `INVALID_SIGNATURE`
  - `DOCUMENT_ALTERED`
  - `NOT_FOUND`
  - `INSTITUTION_NOT_RECOGNIZED`
- Privacy-preserving: never leaks private student data publicly beyond what the holder's sharing policy permits.
- Optional modular blockchain anchoring interface (hashes & revocation events only — never PII).

### 3.6 Secure Student Record Sharing
- Students generate tokenized sharing links for full transcripts, selected semesters, or individual result statements.
- Controls: recipient email/org, expiration date, one-time vs. time-limited access, downloadable toggle, instant revocation, and full access audit log.

### 3.7 Subscriptions, Billing & Payment Abstraction
- **Institutional Plans:** Starter, Professional, Enterprise (monthly/yearly, configurable student limits & feature flags).
- **Student Plans:** Free basic access (published results never locked behind a student paywall) + pay-as-you-go official transcripts & premium sharing.
- **Employer Plans:** Pay-as-you-go verification, Monthly, Annual, Enterprise.
- **Payment Abstraction Layer:** Unified interface supporting **Stripe**, **Paystack**, and **Flutterwave**, with server-side webhook signature verification, multi-currency pricing, invoicing, receipts, and refund workflows.

### 3.8 Cross-Platform Experience & Accessibility
- **Web App (React + TypeScript + Tailwind):** Full marketing site + 5 role-specific dashboards + public verification portal.
- **Mobile App (Flutter — Android & iOS):** Clean Architecture + Riverpod + GoRouter + Dio + Biometrics + QR Scanner + Secure Offline Cache.
- **Mandatory Theme System:** Light, Dark, and System Default modes persisted across sessions.
- **Internationalization (i18next):** English default; structured for French, Spanish, Arabic, and localized dates, currencies, and grading conventions.

---

## 4. Non-Functional Requirements

- **Security:** Argon2id password hashing, JWT access + rotating refresh tokens, TOTP 2FA, strict tenant isolation (application + PostgreSQL RLS), rate limiting, append-only audit logging, zero secrets in client bundles.
- **Compliance-Ready Architecture:** Configurable retention policies, minor privacy safeguards, data export & deactivation workflows aligned with NDPA (Nigeria), GDPR, UK GDPR, and FERPA considerations.
- **Reliability & Scalability:** Modular monolith FastAPI backend, PostgreSQL primary store, Redis cache/broker, Celery async workers, S3-compatible object storage, Docker & AWS ECS/RDS ready.
