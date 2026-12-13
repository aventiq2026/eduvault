# EDUVAULT — Institution Onboarding Guide

See full step-by-step workflow in [USER_GUIDES.md](USER_GUIDES.md#1-institution-onboarding-guide-institution-admin-registrar-exam-officer-lecturer):
1. Register as `institution_admin` and complete the 3-step onboarding wizard (`/institution-onboarding`).
2. Upload institutional logo and accreditation PDF (`POST /api/v1/institutions/{id}/upload-asset`).
3. Receive platform approval & automatic Ed25519 signing key provisioning.
4. Configure Faculties, Departments, Programmes, Courses, Sessions/Periods, and custom Grading Schemes.
5. Add Staff (`lecturer`, `exam_officer`, `registrar`) and import Students via CSV/XLSX preview & commit.
6. Run the multi-level result approval pipeline and issue digitally signed PDF transcripts.
