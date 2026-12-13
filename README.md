# EDUVAULT — Global Academic Records Management & Verification Platform

> **Your Academic Records. Securely Stored. Accessible Anywhere.**

EDUVAULT is a production-oriented, white-label-capable, multi-tenant international SaaS platform connecting educational institutions, students, parents/guardians, employers, and universities through secure academic records, configurable global grading, digitally signed PDF transcripts, and instant cryptographic verification.

---

## Architecture & Tech Stack

- **Backend (`backend/`)**: Python 3.10+, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL (with Row-Level Security policies), Redis, Celery, Argon2id, PyJWT (rotating refresh tokens), PyOTP (2FA), Cryptography (Ed25519 digital signatures + SHA-256 hashing), ReportLab + QRCode (official PDF transcripts), openpyxl (CSV/XLSX bulk imports).
- **Web Frontend (`apps/web/`)**: React 18, TypeScript, Vite, Tailwind CSS (Light / Dark / System theme toggle), TanStack Query, React Router, Recharts, Lucide Icons, i18next (EN, FR, ES, AR).
- **Mobile App (`apps/mobile/`)**: Flutter (Android & iOS), Riverpod, GoRouter, Dio, FlutterSecureStorage, Local Auth (Biometrics), Mobile Scanner (QR Verification).
- **Infrastructure (`infrastructure/`, `docker-compose.yml`)**: Docker Compose (PostgreSQL 16, Redis 7, FastAPI, Celery Worker, Nginx Web), AWS ECS/RDS/S3 deployment blueprint.

---

## Core Documentation (All 17 Guides)

1. [README](README.md)
2. [Product Requirements](PRODUCT_REQUIREMENTS.md)
3. [System Architecture](SYSTEM_ARCHITECTURE.md)
4. [Database Design & ERD](DATABASE_DESIGN.md)
5. [REST API Specification](API_SPECIFICATION.md)
6. [Authentication & Session Security](docs/security/AUTHENTICATION.md)
7. [Role & Permission Matrix](docs/security/ROLE_PERMISSION_MATRIX.md)
8. [Institution Onboarding Guide](docs/user-guides/INSTITUTION_ONBOARDING_GUIDE.md)
9. [Student User Guide](docs/user-guides/STUDENT_USER_GUIDE.md)
10. [Parent & Guardian Guide](docs/user-guides/PARENT_USER_GUIDE.md)
11. [Employer Verification Guide](docs/user-guides/EMPLOYER_VERIFICATION_GUIDE.md)
12. [Subscriptions & Payment Infrastructure](docs/architecture/SUBSCRIPTIONS_AND_PAYMENTS.md)
13. [Security & Data Protection](docs/security/SECURITY_COMPLIANCE.md)
14. [Deployment Guide (Docker & AWS)](docs/deployment/DEPLOYMENT_GUIDE.md)
15. [Environment Configuration Guide](docs/deployment/ENVIRONMENT_CONFIG_GUIDE.md)
16. [Backup & Disaster Recovery Guide](docs/deployment/BACKUP_DISASTER_RECOVERY.md)
17. [Mobile Application Build Guide](docs/deployment/MOBILE_BUILD_GUIDE.md)
18. [Testing & QA Documentation](docs/architecture/TESTING_DOCUMENTATION.md)

---

## Quick Start (Local Development)

### 1. Backend API
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```
Open interactive Swagger API docs at `http://localhost:8000/docs`.

### 2. Web Frontend
```bash
cd apps/web
npm install
npm run dev
```
Open the platform at `http://localhost:5173`.

### 3. Docker Compose (Full Stack with PostgreSQL & Redis)
```bash
docker compose up --build
```

### 4. Mobile App (Flutter)
```bash
cd apps/mobile
flutter pub get
flutter run --dart-define=EDUVAULT_API_URL=http://10.0.2.2:8000/api/v1
```

---

## Seeded Development Accounts (Dev Only)

| Role | Email | Password |
|---|---|---|
| Platform Super Admin | `superadmin@eduvault.org` | `SuperAdmin123!` |
| Institution Admin (University) | `admin@meridian.edu` | `Institution123!` |
| Examination Officer (University) | `examofficer@meridian.edu` | `ExamOfficer123!` |
| Lecturer (University — Engineering/CS) | `lecturer@meridian.edu` | `Lecturer123!` |
| Student (University) | `student@meridian.edu` | `Student123!` |
| Principal / Admin (Secondary School) | `principal@royalcrest.edu` | `Principal123!` |
| Examination Officer (Secondary School) | `exams@royalcrest.edu` | `ExamOfficer123!` |
| Subject Teacher (Secondary School) | `teacher@royalcrest.edu` | `Lecturer123!` |
| Parent / Guardian | `parent@eduvault.org` | `Parent123!` |
| Employer / Recruiter | `recruiter@globaltech.org` | `Employer123!` |

---

## Running Automated Tests

```bash
cd backend
pytest -v
```
