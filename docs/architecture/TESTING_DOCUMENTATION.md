# EDUVAULT — Automated Testing & Quality Assurance Documentation

## 1. Backend Test Suite (`backend/tests/`)
Run from `backend/`:
```bash
python -m pytest -v
```
Covered scenarios:
- **`test_eduvault_e2e.py`:** Health & branding; Argon2id login, refresh token rotation & reuse family revocation, TOTP 2FA enforcement; Institution onboarding & Super Admin approval with Ed25519 key generation; Cross-institution tenant isolation (`403`); Lecturer unassigned-course restriction (`403`); CSV student bulk import preview & commit; Multi-level result workflow (`draft` → `submitted` → `exam_officer_approved` → `registrar_approved` → `published`), overwrite protection (`409`), and formal audited result correction; Guardian invite-only linking & permission flag enforcement; Paid transcript fee enforcement (`402`), waiver, ReportLab PDF generation, SHA-256 + Ed25519 verification, unauthenticated PDF block (`401`), signed 5-minute download link, tamper detection (`DOCUMENT_ALTERED`), revocation (`AUTHENTIC_BUT_REVOKED`); Share link max-views (`410`); Unverified Employer Org block (`403`) + candidate-consented verification; Paystack HMAC-SHA512 & Stripe `t=...,v1=...` webhook verification.
- **`test_phases_extended.py`:** Single-use password reset, email verification, active sessions & GDPR/NDPA data export; Brute-force rate limiting (`429`); Logo upload magic-byte & EICAR malware signature rejection (`400`); Bulk CSV score import, missing-score anomaly detection, graduation eligibility & class standings; Scoped `X-API-Key` SIS integration & revocation; Tenant-isolated global search; CSV, Excel `.xlsx`, and PDF report exports.

## 2. Web Frontend Build & Automated Checks (`apps/web/`)
```bash
cd apps/web
npm run build
node --test tests/web.test.mjs
```

## 3. Mobile Widget Tests (`apps/mobile/test/widget_test.dart`)
```bash
cd apps/mobile
flutter test
```
