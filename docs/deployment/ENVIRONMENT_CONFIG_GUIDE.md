# EDUVAULT — Environment Configuration Guide

Copy `.env.example` to `.env` (never commit `.env` or private keys to version control).

| Variable | Required in Prod | Description |
|---|:---:|---|
| `APP_ENV` | Yes | `development`, `test`, `staging`, or `production` |
| `DATABASE_URL` | Yes | `postgresql+psycopg2://user:pass@host:5432/eduvault` (SQLite supported for local dev) |
| `REDIS_URL` | Recommended | `redis://host:6379/0` |
| `JWT_SECRET_KEY` | Yes | Minimum 64-character high-entropy secret for HS256 JWT signing |
| `KEY_ENCRYPTION_MASTER_SECRET` | Yes | Secret used to derive the Fernet key encrypting institution Ed25519 private keys at rest |
| `FRONTEND_URL` | Yes | Public web origin (e.g., `https://app.eduvault.org`) embedded in QR verification URLs |
| `CORS_ORIGINS` | Yes | Comma-separated allowed origins |
| `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET` | Optional | Stripe live/test API key and `whsec_...` signing secret |
| `PAYSTACK_SECRET_KEY` / `PAYSTACK_WEBHOOK_SECRET` | Optional | Paystack secret key |
| `FLUTTERWAVE_SECRET_KEY` / `FLUTTERWAVE_WEBHOOK_HASH` | Optional | Flutterwave secret key and webhook hash |
| `BLOCKCHAIN_ANCHOR_ENABLED` | No | `true` / `false` (optional modular Hyperledger anchor) |
