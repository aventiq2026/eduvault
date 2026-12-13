# EDUVAULT — User & Stakeholder Guides

## 1. Institution Onboarding Guide (`Institution Admin`, `Registrar`, `Exam Officer`, `Lecturer`)
1. **Register Account:** Visit `/register?role=institution_admin` and complete the 3-step **Guided Institutional Onboarding Wizard** (`/institution-onboarding`).
2. **Upload Logo & Accreditation Docs:** Use `POST /institutions/{id}/upload-asset` to attach official branding and accreditation proof.
3. **Platform Verification:** Once approved by a Platform Super Admin, your dedicated **Ed25519 signing keypair** is provisioned automatically.
4. **Configure Academic Structure:** Add Faculties, Departments, Programmes, Courses, Academic Sessions/Periods, and customize your **Grading Scheme** (4.0, 5.0, Percentage, Letter, repeat policy).
5. **Onboard Staff & Students:** Add Lecturers, Examination Officers, and Registrars under **Staff & Roles**. Register students individually or download the CSV template and run **Bulk Import Preview & Commit**.
6. **Process & Publish Results:** Lecturers enter or CSV-import scores for their assigned courses and click **Submit**. Examination Officers review, Registrars approve, and authorized officers click **Publish**. Corrections to published results require a formal **Result Correction Request**.

---

## 2. Student User Guide (`Student` / `Graduate`)
1. **Sign In:** Log in at `/login` (enable TOTP 2FA under **Security & Settings**). Any pre-registered institutional student profile matching your email links automatically.
2. **View Results & Analytics:** Inspect semester/term GPAs, cumulative CGPA, earned credits, standing, and performance trend charts. Published results remain accessible after graduation.
3. **Official Transcripts:** Submit a request under **My Transcripts**, complete any applicable fee checkout, and click **Official PDF** once issued by your Registrar.
4. **Secure Record Sharing:** Under **Share Records**, generate time-limited (e.g., 72h) or max-view links—optionally scoped to specific semesters—and revoke access anytime.
5. **Guardian & Employer Consents:** Generate **Guardian Invite Codes** (toggle result/attendance/download permissions anytime) and approve or deny **Employer Verification Requests**.

---

## 3. Parent, Guardian & Sponsor Guide (`Parent`)
1. **Create Parent Account:** Register at `/register?role=parent`.
2. **Link Authorized Ward:** Request a `GRD-...` invitation code from your student (parents can never access records using a student ID alone). Enter the code under **Link a Student**.
3. **Monitor Progress:** View authorized wards' published results, GPA summaries, and receive automatic notifications whenever new results are published.

---

## 4. Employer & Verifying Organization Guide (`Employer` / `Verifying Org`)
1. **Instant Public Verification (No Login Needed):** Visit `/verify`, scan the QR code on an EDUVAULT transcript, enter the `VRF-...` code, or drag-and-drop the PDF to verify its SHA-256 hash and Ed25519 signature immediately.
2. **Registered Candidate Verification:** Register at `/register?role=employer`, submit your organization profile, and await platform verification.
3. **Consent-Gated Requests:** Once verified, submit a candidate's `VRF-...` code. After the candidate grants consent and the institution confirms, view the verification outcome and download the official PDF Verification Report.
