# EDUVAULT — Backup & Disaster Recovery Guide

## 1. Recovery Objectives
- **RPO (Recovery Point Objective):** ≤ 5 minutes via Amazon RDS Point-in-Time Recovery (PITR) WAL archiving.
- **RTO (Recovery Time Objective):** ≤ 30 minutes via Multi-AZ RDS failover and stateless ECS container scaling.

## 2. Critical Assets to Back Up
1. **PostgreSQL Primary Database:** Automated daily snapshots (35-day retention) + cross-region encrypted snapshot replication.
2. **Private Document Storage (S3):** S3 Versioning + Object Lock (Governance/Compliance mode) on `transcripts/` + Cross-Region Replication (CRR).
3. **Master Encryption Key (`KEY_ENCRYPTION_MASTER_SECRET` / KMS Key):** Backed up in AWS KMS with multi-region key replication. Losing this key prevents decrypting institutional Ed25519 private signing keys (existing public keys in `institution_signing_keys` still verify previously issued credentials).

## 3. Disaster Recovery Drill Procedure
1. Restore latest RDS snapshot into isolated recovery subnet.
2. Point staging ECS task definition to restored RDS endpoint and replicated S3 bucket.
3. Run `/health` check and verify a known `VRF-...` credential via `/api/v1/public/verify/{code}` to confirm cryptographic key & database consistency.
