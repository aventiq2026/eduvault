# EDUVAULT — AWS Production Deployment Guide

## Recommended AWS Architecture

| Layer | AWS Service | Configuration |
|---|---|---|
| **Web Frontend** | S3 + CloudFront CDN | Static Vite build with HTTPS (ACM), SPA fallback to `index.html` |
| **API & Workers** | Amazon ECS (Fargate) + ALB | Separate services for `eduvault-api` (uvicorn/gunicorn) and `eduvault-worker` (Celery) |
| **Primary Database** | Amazon RDS for PostgreSQL 16 (Multi-AZ) | Encrypted at rest (KMS), automated 30-day backups, RLS policies from `postgres_rls.sql` |
| **Cache & Broker** | Amazon ElastiCache for Redis | TLS enabled, separate DBs for cache and Celery broker |
| **Document Storage** | Amazon S3 (Private Bucket) | Server-side encryption (SSE-KMS), Block Public Access enabled, pre-signed URLs |
| **Secrets & Keys** | AWS Secrets Manager + AWS KMS | Stores `JWT_SECRET_KEY`, `KEY_ENCRYPTION_MASTER_SECRET`, DB credentials, payment webhook secrets |
| **Observability** | Amazon CloudWatch + Sentry | Structured JSON logs, latency/error alarms, audit log archival |

## Deployment Checklist
1. Provision VPC with public subnets (ALB) and private subnets (ECS, RDS, ElastiCache).
2. Store production secrets in AWS Secrets Manager (never commit `.env` files).
3. Run Alembic migrations: `alembic upgrade head`.
4. Apply PostgreSQL RLS policies: `psql $DATABASE_URL -f infrastructure/deployment/postgres_rls.sql`.
5. Deploy `backend` and `worker` container images built from `infrastructure/docker/backend.Dockerfile`.
6. Build `apps/web` with `VITE_API_BASE_URL=https://api.yourdomain.com/api/v1` and sync `dist/` to S3 + invalidate CloudFront.
