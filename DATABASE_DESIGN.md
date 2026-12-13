# EDUVAULT — Database Design & Entity Relationship Model

## 1. Design Principles

- **Primary Database:** PostgreSQL 16 (normalized 3NF relational schema with JSON columns for institution-configurable grading rules and metadata).
- **Primary Keys:** UUIDv4 strings (`CHAR(36)` / PostgreSQL `UUID`) for non-enumerable, globally unique identifiers.
- **Timestamps:** UTC `created_at` and `updated_at` on every table.
- **Immutability:** Published academic results and issued credentials are versioned and audited; official records are never silently overwritten.
- **Tenant Isolation:** Institutional tables include indexed `institution_id` foreign keys and PostgreSQL Row-Level Security (RLS) policies.

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ INSTITUTION_MEMBERSHIPS : holds
    INSTITUTIONS ||--o{ INSTITUTION_MEMBERSHIPS : has
    INSTITUTIONS ||--o{ FACULTIES : contains
    FACULTIES ||--o{ DEPARTMENTS : contains
    DEPARTMENTS ||--o{ PROGRAMMES : offers
    PROGRAMMES ||--o{ COURSES : includes
    INSTITUTIONS ||--o{ ACADEMIC_SESSIONS : defines
    ACADEMIC_SESSIONS ||--o{ ACADEMIC_PERIODS : contains
    INSTITUTIONS ||--o{ GRADING_SCHEMES : configures
    INSTITUTIONS ||--o{ STUDENTS : enrolls
    USERS ||--o{ STUDENTS : profile
    STUDENTS ||--o{ COURSE_REGISTRATIONS : registers
    COURSES ||--o{ COURSE_REGISTRATIONS : has
    COURSE_REGISTRATIONS ||--o{ ACADEMIC_RESULTS : produces
    ACADEMIC_RESULTS ||--o{ RESULT_CORRECTIONS : tracks
    STUDENTS ||--o{ GUARDIAN_LINKS : authorizes
    USERS ||--o{ GUARDIAN_LINKS : guardian
    STUDENTS ||--o{ TRANSCRIPT_REQUESTS : submits
    TRANSCRIPT_REQUESTS ||--o| CREDENTIALS : issues
    INSTITUTIONS ||--o{ INSTITUTION_SIGNING_KEYS : owns
    CREDENTIALS ||--o{ SHARE_LINKS : shared_via
    CREDENTIALS ||--o{ VERIFICATION_REQUESTS : verified_by
    SUBSCRIPTION_PLANS ||--o{ SUBSCRIPTIONS : defines
    SUBSCRIPTIONS ||--o{ PAYMENTS : billed_via
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : triggers
```

---

## 3. Core Tables Specification

### 3.1 Identity, Auth & RBAC
- **`users`**: `id`, `email` (unique), `password_hash` (Argon2id), `full_name`, `phone`, `role` (global default role), `is_active`, `is_verified`, `mfa_enabled`, `mfa_secret`, `preferred_theme` (`light`/`dark`/`system`), `preferred_locale`, `last_login_at`, `created_at`, `updated_at`.
- **`refresh_tokens`**: `id`, `user_id`, `token_hash`, `family_id`, `expires_at`, `revoked_at`, `user_agent`, `ip_address`.
- **`institution_memberships`**: `id`, `user_id`, `institution_id`, `role` (`institution_admin`, `lecturer`, `exam_officer`, `registrar`, `student`), `permissions_json`, `is_active`, `created_at`.

### 3.2 Institutions & Onboarding
- **`institutions`**: `id`, `name`, `slug` (unique), `category`, `country`, `state_region`, `city`, `address`, `website`, `official_email`, `phone`, `accreditation_number`, `logo_url`, `primary_color`, `accent_color`, `rep_name`, `rep_designation`, `accreditation_doc_url`, `status` (`pending`, `approved`, `rejected`, `suspended`), `rejection_reason`, `approved_by`, `approved_at`, `settings_json`, `created_at`.
- **`institution_signing_keys`**: `id`, `institution_id`, `key_id`, `algorithm` (`Ed25519`), `public_key_pem`, `encrypted_private_key`, `is_active`, `created_at`, `revoked_at`.

### 3.3 Academic Structure
- **`faculties`**: `id`, `institution_id`, `name`, `code`, `description`.
- **`departments`**: `id`, `institution_id`, `faculty_id`, `name`, `code`, `description`.
- **`programmes`**: `id`, `institution_id`, `department_id`, `name`, `code`, `degree_type`, `duration_years`, `min_credits_graduation`.
- **`courses`**: `id`, `institution_id`, `department_id`, `programme_id`, `code`, `title`, `credit_units`, `level`, `lecturer_user_id`, `is_elective`.
- **`academic_sessions`**: `id`, `institution_id`, `name` (e.g., `2025/2026`), `start_date`, `end_date`, `is_current`.
- **`academic_periods`**: `id`, `institution_id`, `session_id`, `name` (e.g., `First Semester`, `Term 1`), `period_type` (`semester`, `term`, `trimester`), `order_index`, `is_current`.
- **`grading_schemes`**: `id`, `institution_id`, `name`, `scale_type` (`gpa_4`, `gpa_5`, `percentage`, `letter`, `custom`), `max_point`, `pass_mark`, `rules_json` (ordered bands, classifications, repeat policy), `is_default`.

### 3.4 Students, Guardians & Enrollments
- **`students`**: `id`, `institution_id`, `user_id` (nullable until invited student claims account), `student_number` (unique per institution), `full_name`, `email`, `date_of_birth`, `gender`, `faculty_id`, `department_id`, `programme_id`, `current_level`, `admission_year`, `graduation_year`, `status` (`active`, `graduated`, `withdrawn`, `suspended`), `is_imported_historical`.
- **`guardian_links`**: `id`, `student_id`, `guardian_user_id`, `relationship`, `invite_code`, `status` (`pending`, `active`, `revoked`), `can_view_results`, `can_view_attendance`, `can_download_reports`, `authorized_at`, `revoked_at`.
- **`course_registrations`**: `id`, `institution_id`, `student_id`, `course_id`, `session_id`, `period_id`, `status` (`registered`, `withdrawn`, `deferred`, `repeated`).

### 3.5 Results & Approval Workflow
- **`academic_results`**: `id`, `institution_id`, `student_id`, `course_id`, `session_id`, `period_id`, `ca_score`, `exam_score`, `total_score`, `grade`, `grade_point`, `credit_units`, `remark`, `teacher_comment`, `principal_comment`, `attendance_pct`, `status` (`draft`, `submitted`, `exam_officer_approved`, `registrar_approved`, `published`, `rejected`), `rejection_reason`, `submitted_by`, `approved_by_exam_officer`, `approved_by_registrar`, `published_at`, `version`, `is_imported_historical`, `is_historical_verified`.
- **`result_corrections`**: `id`, `institution_id`, `result_id`, `requested_by`, `previous_values_json`, `proposed_values_json`, `justification`, `status` (`pending`, `approved`, `rejected`), `reviewed_by`, `reviewed_at`.

### 3.6 Transcripts, Digital Credentials, Sharing & Verification
- **`transcript_requests`**: `id`, `institution_id`, `student_id`, `transcript_type` (`unofficial`, `official`, `interim`, `final`, `transfer`, `consolidated`), `recipient_name`, `recipient_email`, `delivery_method` (`download`, `institution_digital`, `physical`), `purpose`, `fee_amount`, `currency`, `payment_status`, `status` (`pending`, `in_review`, `approved`, `generated`, `delivered`, `rejected`), `credential_id`, `notes`.
- **`credentials`**: `id`, `institution_id`, `student_id`, `credential_type` (`transcript`, `result_statement`, `certificate`), `document_ref` (unique), `verification_code` (unique short token), `payload_json`, `document_hash` (SHA-256), `signature_b64` (Ed25519), `signing_key_id`, `pdf_storage_path`, `version`, `status` (`valid`, `revoked`), `revocation_reason`, `revoked_at`, `issued_by`, `issued_at`, `blockchain_tx_ref`.
- **`share_links`**: `id`, `student_id`, `credential_id`, `token` (unique), `scope_json`, `recipient_email`, `recipient_org`, `expires_at`, `max_views`, `view_count`, `allow_download`, `is_revoked`, `created_at`.
- **`organizations`**: `id`, `owner_user_id`, `name`, `org_type` (`employer`, `university`, `scholarship`, `government`, `licensing`, `evaluation`), `country`, `website`, `official_email`, `registration_number`, `is_verified`, `created_at`.
- **`verification_requests`**: `id`, `organization_id`, `requested_by_user_id`, `student_id`, `institution_id`, `credential_id`, `purpose`, `consent_status` (`pending_student`, `approved`, `denied`), `verification_status` (`pending`, `verified`, `discrepancy`, `revoked`, `rejected`), `report_json`, `verified_by`, `verified_at`, `created_at`.

### 3.7 Subscriptions, Payments, Notifications & Governance
- **`subscription_plans`**: `id`, `code`, `name`, `target_type` (`institution`, `student`, `employer`), `billing_interval` (`monthly`, `yearly`, `pay_as_you_go`), `price_amount`, `currency`, `student_limit`, `verification_limit`, `features_json`, `is_active`.
- **`subscriptions`**: `id`, `plan_id`, `institution_id`, `organization_id`, `user_id`, `status` (`active`, `past_due`, `cancelled`, `trialing`), `current_period_start`, `current_period_end`, `provider` (`stripe`, `paystack`, `flutterwave`), `provider_sub_id`.
- **`payments`**: `id`, `subscription_id`, `user_id`, `institution_id`, `organization_id`, `amount`, `currency`, `provider`, `provider_reference` (unique), `status` (`pending`, `succeeded`, `failed`, `refunded`), `purpose`, `invoice_number`, `metadata_json`, `paid_at`.
- **`notifications`**: `id`, `user_id`, `channel` (`in_app`, `email`, `sms`, `push`), `category`, `title`, `message`, `is_read`, `metadata_json`, `created_at`.
- **`audit_logs`**: `id`, `actor_user_id`, `institution_id`, `action`, `resource_type`, `resource_id`, `ip_address`, `details_json`, `created_at`.
- **`support_tickets`**: `id`, `user_id`, `institution_id`, `subject`, `description`, `priority`, `status` (`open`, `in_progress`, `resolved`, `closed`), `created_at`.
- **`platform_settings`**: `key` (PK), `value_json`, `updated_by`, `updated_at`.
