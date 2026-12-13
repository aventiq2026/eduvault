# EDUVAULT — Security & Data Protection Documentation

## 1. Cryptographic Digital Credentials
- **Institution Signing Keys:** Upon Super Admin approval (`POST /institutions/{id}/approve`), EDUVAULT generates an **Ed25519** keypair. The private key is encrypted at rest via `Fernet` (derived from `KEY_ENCRYPTION_MASTER_SECRET` / AWS KMS).
- **Dual Integrity Hashes:** Every issued transcript stores:
  1. `document_hash`: SHA-256 over canonical sorted JSON (`canonical_json_hash`), signed with Ed25519 (`signature_b64`).
  2. `pdf_sha256`: SHA-256 over the exact rendered PDF byte stream, enabling instant tamper detection on `POST /public/verify/upload`.
- **Signed Short-Lived Downloads:** Direct unauthenticated access to `/credentials/{id}/pdf` is blocked (`401`). Authorized users request a 5-minute scoped JWT via `POST /credentials/{id}/download-link` (or present an active, non-expired `share_token` with `allow_download=true`).

## 2. Multi-Tenant Isolation
- **Application Layer:** Every institutional route calls `assert_institution_access(db, user, institution_id, allowed_roles=...)` and filters queries by `institution_id`.
- **Database Layer (PostgreSQL RLS):** `infrastructure/deployment/postgres_rls.sql` enables `FORCE ROW LEVEL SECURITY` with a **fail-closed** policy requiring either `institution_id = current_setting('app.current_institution_id', true)` or explicit `app.is_platform_bypass = 'true'`.

## 3. API Protection, Upload Scanning & Auditability
- **Rate Limiting:** `RateLimitMiddleware` enforces strict per-IP sliding windows on `/auth/login`, `/auth/password-reset/*` (15 req/min), and `/public/verify/*` (60 req/min).
- **Upload Validation:** `/institutions/{id}/upload-asset` enforces 5 MB size limits, file extension allowlists, magic-byte header verification, and blocks executable/script/EICAR signatures.
- **Append-Only Audit Trail:** Sensitive actions write immutable records to `audit_logs`.
- **Regulatory Alignment:** Supports GDPR, UK GDPR, FERPA, and Nigeria Data Protection Act (NDPA) compliance workflows via consent-gated disclosures, guardian permission flags, `GET /auth/data-export`, and `POST /auth/deactivate` (subject to institutional legal review).
