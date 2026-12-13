# EDUVAULT — REST API Specification (v1)

Base URL: `/api/v1`  
Authentication: `Authorization: Bearer <access_token>` (JWT)  
OpenAPI Docs: `/docs` (Swagger UI) and `/redoc`

---

## 1. Authentication & Security (`/api/v1/auth`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Register a user (`student`, `parent`, `employer`, `institution_admin`) |
| `POST` | `/auth/login` | Authenticate with email/password (+ optional TOTP code), returns access + refresh tokens |
| `POST` | `/auth/refresh` | Rotate refresh token and issue new token pair |
| `POST` | `/auth/logout` | Revoke active refresh token |
| `GET` | `/auth/me` | Return authenticated user profile, memberships, theme & locale preferences |
| `PATCH` | `/auth/me` | Update profile, theme (`light`/`dark`/`system`), locale, notification preferences |
| `POST` | `/auth/mfa/setup` | Generate TOTP secret & provisioning URI |
| `POST` | `/auth/mfa/verify` | Enable TOTP MFA after verifying 6-digit code |
| `POST` | `/auth/password-reset/request` | Request password reset token |
| `POST` | `/auth/password-reset/confirm` | Reset password with token |

---

## 2. Institutions & Onboarding (`/api/v1/institutions`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/institutions` | Multi-step institutional registration (creates `pending` institution + admin membership) |
| `GET` | `/institutions` | List institutions (Super Admin: all; Users: own memberships) |
| `GET` | `/institutions/{id}` | Get institution profile & branding |
| `PATCH` | `/institutions/{id}` | Update institution profile, logo, colors, settings |
| `POST` | `/institutions/{id}/approve` | Super Admin: approve institution & generate Ed25519 signing keypair |
| `POST` | `/institutions/{id}/reject` | Super Admin: reject institution with reason |
| `POST` | `/institutions/{id}/suspend` | Super Admin: suspend or reactivate institution |
| `GET` | `/institutions/{id}/staff` | List academic & admin staff |
| `POST` | `/institutions/{id}/staff` | Invite/add staff member with role (`lecturer`, `exam_officer`, `registrar`, `institution_admin`) |

---

## 3. Academic Structure (`/api/v1/institutions/{inst_id}/academic`)

| Method | Endpoint | Description |
|---|---|---|
| `GET/POST` | `/faculties` | List or create faculties/schools |
| `GET/POST` | `/departments` | List or create departments |
| `GET/POST` | `/programmes` | List or create academic programmes |
| `GET/POST` | `/courses` | List or create courses/subjects (with lecturer assignment) |
| `GET/POST` | `/sessions` | List or create academic sessions & nested semesters/terms |
| `GET/POST` | `/grading-schemes` | List or configure flexible grading schemes & GPA/CGPA rules |

---

## 4. Students & Bulk Import (`/api/v1/institutions/{inst_id}/students`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/students` | Search & list enrolled students (tenant-isolated) |
| `POST` | `/students` | Register a student (optionally links/creates user account) |
| `GET/PATCH` | `/students/{student_id}` | View or update student record |
| `POST` | `/students/import/preview` | Upload CSV/XLSX to validate, detect duplicates & preview rows |
| `POST` | `/students/import/commit` | Commit validated bulk student import with audit log |
| `POST` | `/students/{student_id}/registrations` | Register student for courses in a session/period |

---

## 5. Results & Multi-Level Approval (`/api/v1/institutions/{inst_id}/results`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/results` | Filter results by session, period, course, student, status |
| `POST` | `/results` | Enter or update draft CA/Exam scores (auto-computes grade & grade points via active grading scheme) |
| `POST` | `/results/bulk-import` | CSV/XLSX bulk score upload with anomaly & missing-score validation |
| `POST` | `/results/submit` | Lecturer submits draft results for review (`draft` → `submitted`) |
| `POST` | `/results/{id}/review` | Exam Officer approves (`exam_officer_approved`) or rejects (`rejected`) |
| `POST` | `/results/{id}/approve` | Registrar final approval (`registrar_approved`) |
| `POST` | `/results/publish` | Publish approved results (`published`) & notify students/guardians |
| `POST` | `/results/{id}/corrections` | Request formal correction on a published result |
| `POST` | `/results/corrections/{corr_id}/decide` | Approve/reject correction (increments result version + writes audit log) |

---

## 6. Student & Parent Portals (`/api/v1/student`, `/api/v1/guardian`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/student/profile` | Student academic profile & institution details |
| `GET` | `/student/results` | Published results grouped by session/period with GPA, CGPA & standing |
| `GET` | `/student/analytics` | GPA/CGPA trend series & course performance summary |
| `POST` | `/student/guardians/invite` | Generate verified guardian authorization invite code |
| `GET/DELETE` | `/student/guardians` | List or revoke authorized parents/guardians |
| `POST` | `/guardian/link` | Parent links to ward using verified invite code |
| `GET` | `/guardian/wards` | List authorized wards |
| `GET` | `/guardian/wards/{student_id}/results` | View authorized ward's published results & performance |

---

## 7. Transcripts, Credentials, Sharing & Verification

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/transcripts/requests` | Student submits transcript request |
| `GET` | `/transcripts/requests` | List transcript requests (scoped by student or institution) |
| `POST` | `/transcripts/requests/{id}/issue` | Institution approves, generates PDF, hashes (SHA-256) & signs (Ed25519) |
| `GET` | `/credentials/{id}/pdf` | Download signed official PDF transcript (authorized users or valid share token) |
| `POST` | `/credentials/{id}/revoke` | Institution revokes credential with reason |
| `POST` | `/shares` | Student creates time-limited or one-time sharing link |
| `GET/DELETE` | `/shares` | List or revoke sharing links |
| `GET` | `/public/share/{token}` | Access shared credential via valid token (logs access) |
| `GET` | `/public/verify/{verification_code}` | Public QR/code cryptographic verification (privacy-preserving) |
| `POST` | `/public/verify/upload` | Verify uploaded PDF hash against registered credential |
| `POST` | `/verifications/organizations` | Register employer or verifying organization |
| `POST` | `/verifications/requests` | Employer requests candidate-consented verification |
| `POST` | `/verifications/requests/{id}/consent` | Student approves or denies verification request |
| `POST` | `/verifications/requests/{id}/complete` | Institution completes verification & issues signed report |

---

## 8. Subscriptions, Payments, Notifications & Admin

| Method | Endpoint | Description |
|---|---|---|
| `GET/POST` | `/billing/plans` | List active plans (public) or create/edit plans (Super Admin) |
| `POST` | `/billing/checkout` | Initialize checkout session (`stripe`, `paystack`, `flutterwave`) |
| `POST` | `/billing/webhooks/{provider}` | Verified webhook handler (HMAC signature check) |
| `GET` | `/billing/subscriptions` | View current subscriptions & payment/invoice history |
| `GET` | `/notifications` | List user notifications & mark read |
| `GET` | `/analytics/institution/{id}` | Institution analytics dashboard metrics |
| `GET` | `/analytics/platform` | Super Admin global SaaS analytics (MRR, ARR, institutions, verifications) |
| `GET` | `/admin/audit-logs` | Super Admin / Security Admin audit trail viewer |
| `GET/POST` | `/support/tickets` | Support center tickets |
