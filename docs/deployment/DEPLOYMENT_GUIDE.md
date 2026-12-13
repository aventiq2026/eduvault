# EDUVAULT — Deployment Guide (Docker & AWS)

## 1. Local / Staging Docker Compose
```bash
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec postgres psql -U eduvault -d eduvault -f /dev/stdin < infrastructure/deployment/postgres_rls.sql
```

## 2. Production AWS Deployment (`Development` → `Staging` → `Production`)
1. **Database:** Provision Amazon RDS PostgreSQL 16 (Multi-AZ, KMS encryption). Run `alembic upgrade head` followed by `infrastructure/deployment/postgres_rls.sql`.
2. **Backend & Workers:** Build `infrastructure/docker/backend.Dockerfile` and deploy two ECS Fargate services behind an HTTPS Application Load Balancer:
   - `eduvault-api`: `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4`
   - `eduvault-worker`: `celery -A app.workers.celery_app worker --loglevel=info`
3. **Secrets:** Inject `JWT_SECRET_KEY`, `KEY_ENCRYPTION_MASTER_SECRET`, `DATABASE_URL`, and payment secrets from AWS Secrets Manager.
4. **Web Frontend:** Build `apps/web` (`npm run build`) and deploy `dist/` to S3 + CloudFront with SPA fallback to `/index.html`.
