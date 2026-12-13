# EDUVAULT — Role & Permission Matrix (RBAC + Tenant ABAC)

| Capability | Super Admin | Finance / Support / Security Admin | Institution Admin | Registrar | Exam Officer | Lecturer | Student | Parent / Guardian | Employer / Verifying Org |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Approve / Suspend Institutions | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Verify Employer Organizations | ✅ | Support / Security | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Manage Global Plans & Refunds | ✅ | Finance | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| View Platform Audit Logs | ✅ | Security | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Configure Institution Structure & Staff | ✅ | ❌ | ✅ (Own Tenant) | Structure | Structure | View | ❌ | ❌ | ❌ |
| Register / Bulk Import Students | ✅ | ❌ | ✅ (Own Tenant) | ✅ | ✅ | View | ❌ | ❌ | ❌ |
| Enter / Upload Draft Scores | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ (**Assigned Courses Only**) | ❌ | ❌ | ❌ |
| Exam Officer Result Review | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Final Registrar Approval & Publish | ✅ | ❌ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Approve Formal Result Corrections | ✅ | ❌ | ✅ | ✅ | ❌ | Request Only | ❌ | ❌ | ❌ |
| Issue / Revoke Signed Transcripts | ✅ | ❌ | ✅ | ✅ | ❌ | ❌ | Request | ❌ | ❌ |
| View Student Published Results | ✅ | ❌ | ✅ (Own Tenant) | ✅ | ✅ | Assigned | ✅ (Own) | ✅ (**Invite + `can_view_results`**) | ✅ (**Verified Org + Student Consent**) |
| Create / Revoke Record Share Links | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ (Own) | ❌ | ❌ |
| Signed Credential PDF Download | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ | ✅ (Signed 5m Link) | ✅ (`can_download_reports`) | Via Share Token |
