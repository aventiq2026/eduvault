# EDUVAULT — Authentication & Session Security Guide

## 1. Password Security
- **Algorithm:** Argon2id (`argon2-cffi`, `time_cost=2`, `memory_cost=64 MiB`, `parallelism=2`).
- Plaintext passwords are never logged, cached, or stored.

## 2. Token Architecture & Rotation
- **Access Token:** Short-lived HS256 JWT (`ACCESS_TOKEN_EXPIRE_MINUTES`, default 60 min) carrying `sub` (UUID), `role`, `type="access"`, `iat`, and `exp`.
- **Refresh Token:** High-entropy 48-byte URL-safe opaque token (`secrets.token_urlsafe(48)`). Only its **SHA-256 hash** is stored in `refresh_tokens`, grouped by `family_id`.
- **Reuse Detection:** On `POST /api/v1/auth/refresh`, if a previously revoked refresh token is presented again, EDUVAULT immediately revokes the **entire `family_id`** and returns `401`.

## 3. Multi-Factor Authentication (TOTP)
- RFC 6238 TOTP (`pyotp`) via `POST /api/v1/auth/mfa/setup` and `POST /api/v1/auth/mfa/verify`.
- Once `mfa_enabled=True`, `POST /api/v1/auth/login` strictly requires a valid 6-digit `mfa_code` (`±1` 30s window).

## 4. Account Recovery, Email Verification & Active Sessions
- **Password Reset:** `POST /auth/password-reset/request` issues a 30-minute scoped JWT bound to a fingerprint of the current `password_hash` (`rid=password_hash[-16:]`), making every reset token single-use automatically once the password changes, and revoking all active refresh sessions.
- **Email Verification:** `POST /auth/email-verification/send` and `POST /auth/email-verification/confirm`.
- **Session Management & New-IP Alerts:** Users inspect active refresh sessions via `GET /auth/sessions` and revoke individual devices via `DELETE /auth/sessions/{id}`. Logins from unrecognized IP addresses generate an automatic in-app security alert.
