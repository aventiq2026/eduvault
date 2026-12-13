# EDUVAULT — System Architecture Document

## 1. Architectural Style

EDUVAULT uses a **Modular Monolith** backend architecture paired with a **Single-Page Web Application (React + TypeScript)** and a **Cross-Platform Mobile Application (Flutter for Android & iOS)**.

This approach avoids premature distributed-systems overhead while enforcing strict domain module boundaries so individual modules (e.g., Transcript PDF Worker, Verification Engine, Payment Gateway) can be extracted into independent services as scale demands.

```mermaid
flowchart TB
    subgraph Clients
        Web["Web App (React + Vite + Tailwind)"]
        Mobile["Mobile App (Flutter iOS/Android)"]
        External["External Systems / SIS / ERP"]
    end

    subgraph Edge["Edge & Gateway"]
        CDN["CloudFront CDN (Static Assets)"]
        ALB["AWS ALB / Reverse Proxy (TLS 1.3)"]
    end

    subgraph Backend["FastAPI Modular Monolith"]
        API["REST API v1 + OpenAPI"]
        Auth["Auth & RBAC/ABAC Guard"]
        Tenant["Tenant Context Middleware"]
        Modules["Domain Modules\n(Institutions, Academic, Results,\nTranscripts, Credentials, Verify,\nBilling, Notifications, Analytics)"]
    end

    subgraph Async["Background Processing"]
        Celery["Celery Workers\n(PDF Generation, Bulk Imports,\nNotifications, Webhooks)"]
        Redis["Redis\n(Cache, Rate Limits, Broker)"]
    end

    subgraph Data["Persistence & Storage"]
        PG["PostgreSQL 16\n(Normalized Schema + RLS)"]
        S3["Private S3 Storage\n(PDFs, Logos, Uploads)"]
        KMS["Key Management\n(Ed25519/RSA Signing Keys)"]
    end

    Web --> CDN
    Web --> ALB
    Mobile --> ALB
    External --> ALB
    ALB --> API
    API --> Auth --> Tenant --> Modules
    Modules --> PG
    Modules --> Redis
    Modules --> S3
    Modules --> KMS
    Modules --> Celery
    Celery --> PG
    Celery --> S3
```

---

## 2. Repository Structure

```text
EDUVAULT/
├── apps/
│   ├── web/                     # React 18 + TypeScript + Vite + Tailwind + TanStack Query + i18next
│   └── mobile/                  # Flutter (Android & iOS) Clean Architecture + Riverpod + GoRouter
├── backend/
│   ├── app/
│   │   ├── api/v1/              # FastAPI routers by domain
│   │   ├── core/                # Config, database, security, crypto, logging, exceptions
│   │   ├── models/              # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   ├── services/            # Business logic (grading, PDF, crypto signing, payments, imports)
│   │   ├── workers/             # Celery tasks (async PDF, notifications, bulk import)
│   │   └── main.py              # FastAPI application entrypoint
│   ├── migrations/              # Alembic migrations (incl. PostgreSQL RLS scripts)
│   ├── scripts/                 # Seed data & admin bootstrap scripts
│   └── tests/                   # Pytest unit, integration, tenant-isolation, and crypto tests
├── infrastructure/
│   ├── docker/                  # Production Dockerfiles (backend, web, worker)
│   ├── aws/                     # AWS ECS/RDS/S3 Terraform/CloudFormation blueprint
│   └── deployment/              # Nginx & deployment configs
├── docs/                        # Extended guides (security, deployment, user guides)
├── docker-compose.yml           # Local full-stack orchestration (PG, Redis, API, Worker, Web)
├── .env.example                 # Environment variable template
└── *.md                         # PRD, Architecture, DB Design, API Spec, Roadmap, Progress
```

---

## 3. Multi-Tenancy & Tenant Isolation Strategy

EDUVAULT enforces **defense-in-depth multi-tenancy**:

1. **Tenant-Scoped Identifiers:** Every institutional entity (`departments`, `programmes`, `courses`, `students`, `results`, `transcripts`, etc.) carries a non-null `institution_id` foreign key.
2. **Application-Layer Enforcement:** FastAPI dependency guards (`require_institution_access`, `require_roles`) extract the authenticated user's active institution membership and scope every SQLAlchemy query to `institution_id`.
3. **Database-Layer Enforcement (PostgreSQL RLS):** In PostgreSQL deployments, Alembic migrations enable Row-Level Security policies using `current_setting('app.current_institution_id', true)` as an additional safeguard against accidental cross-tenant queries.
4. **Cross-Tenant Workflows:** Permitted strictly through explicit, auditable records:
   - Student-authorized `ShareLink` tokens.
   - Candidate-consented `VerificationRequest` records.
   - Guardian-authorized `GuardianLink` records with verified consent.

---

## 4. Security Architecture

- **Authentication:** Argon2id password hashing (`argon2-cffi` / `passlib`), short-lived JWT access tokens (30 min), opaque/JWT rotating refresh tokens stored hashed in PostgreSQL with family revocation on reuse detection.
- **MFA:** TOTP (RFC 6238) two-factor authentication with recovery codes.
- **Digital Credentials & Integrity:**
  - Each approved institution gets a dedicated **Ed25519 asymmetric keypair** (private key encrypted at rest using application master key / AWS KMS; public key stored in `institution_signing_keys`).
  - Official transcripts and credentials are canonically hashed with **SHA-256** and signed with the institution's Ed25519 private key.
  - Verification recomputes/validates the hash, verifies the Ed25519 signature against the institution's registered public key, checks the revocation registry, and verifies institution status.
  - Optional `BlockchainAnchorProvider` interface supports plugging in Hyperledger Fabric without coupling core operations to a blockchain.
- **Audit Logging:** Append-only `audit_logs` table records actor, role, tenant, action, target entity, IP address, metadata diff, and timestamp for all sensitive operations (logins, score edits, approvals, publications, corrections, revocations, verifications, payments).

---

## 5. Key Technical Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Backend Framework | FastAPI + SQLAlchemy 2.0 + Pydantic v2 | High performance, native OpenAPI schema generation, strong typing, mature Python ecosystem for PDF/data/crypto. |
| Primary Database | PostgreSQL 16 (with SQLite compatibility for local/CI tests) | Strong ACID guarantees, RLS for multi-tenancy, JSONB for configurable grading/metadata, seamless Alembic migrations. |
| Digital Signatures | Ed25519 (`cryptography` library) + SHA-256 | Compact, fast, modern, immune to padding-oracle issues, ideal for QR-verifiable credentials. |
| PDF Generation | ReportLab (pure Python, zero OS binary dependency) + `qrcode` | Reliable cross-platform PDF generation (Windows/Linux/Docker) with crisp institutional layouts and embedded QR codes. |
| Web State & UI | React 18 + Vite + TypeScript + Tailwind + TanStack Query + Recharts | Fast builds, strict type safety, responsive dark/light design system, clean server-state caching. |
| Mobile Architecture | Flutter + Riverpod + GoRouter + Dio + FlutterSecureStorage | Single codebase for Android & iOS with strong typing, reactive state, and encrypted offline credential caching. |
