# EDUVAULT — Subscriptions, Billing & Payment Gateway Documentation

## 1. Multi-Tenant SaaS Plan Tiers
- **Institutional Plans (`target_type="institution"`):** Starter, Professional, Enterprise (monthly/yearly).
- **Student Options (`target_type="student"`):** Published academic results are **always free and accessible**. Optional fees apply only to official/transfer/final transcript requests (configurable per institution via `settings_json.transcript_fees`, waivable by Registrars with audit logging).
- **Employer Plans (`target_type="employer"`):** Pay-As-You-Go and Monthly/Annual recruitment verification plans.

## 2. Payment Gateway Abstraction (`app/services/payments.py`)
EDUVAULT selects or honors the appropriate gateway by country/preference:
- **Paystack:** Live `POST https://api.paystack.co/transaction/initialize` + `GET /transaction/verify/{ref}` + HMAC-SHA512 (`x-paystack-signature`) webhook verification.
- **Flutterwave:** Live `POST https://api.flutterwave.com/v3/payments` + `GET /transactions/verify_by_reference` + `verif-hash` verification.
- **Stripe:** Live `POST https://api.stripe.com/v1/checkout/sessions` + `GET /v1/checkout/sessions/{id}` + `Stripe-Signature` (`t=<ts>,v1=<hmac_sha256>`) timestamp-tolerant verification.
- **RevenueCat (Mobile IAP — iOS & Android):** Flutter `purchases_flutter` SDK + `POST /billing/webhooks/revenuecat` (`Authorization: Bearer <REVENUECAT_WEBHOOK_SECRET>`) + `POST /billing/revenuecat/sync` server-side entitlement sync.

## 3. Security Guarantees
- **Zero Frontend Trust:** Payments transition to `succeeded` strictly via signature-verified webhooks or server-to-server provider verification (`settle_payment`), cross-checking minor-unit amounts and currency codes.
- **Sandbox Safety:** `POST /billing/sandbox/{ref}/complete` is hard-disabled whenever `APP_ENV=production` or a live provider key is configured.
- **Invoices & Refunds:** `GET /billing/payments/{id}/invoice-pdf` generates downloadable PDF invoices; `POST /billing/payments/{id}/refund` processes authorized refunds and cancels linked subscriptions.
