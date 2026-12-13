# EDUVAULT — Employer & Verifying Organization Guide

1. **Public Verification (`/verify`):** Enter a `VRF-...` code, scan a transcript QR code, or upload a PDF to verify its SHA-256 digest and Ed25519 institutional signature (`AUTHENTIC_AND_VALID`, `AUTHENTIC_BUT_REVOKED`, `DOCUMENT_ALTERED`, `INVALID_SIGNATURE`, `NOT_FOUND`, `INSTITUTION_NOT_RECOGNIZED`).
2. **Registered Organization Flow:** Register at `/register?role=employer` (or `verifying_org` for universities, scholarship bodies, and licensing agencies) and complete organizational verification.
3. **Candidate-Consented Verification:** Submit a verification request (`POST /api/v1/verifications/requests`). Once the candidate approves consent and the issuing institution completes review, download the PDF Verification Report.
