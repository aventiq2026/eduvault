import hashlib
import hmac
import json
import pyotp
from app.core.config import settings


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_and_token(client, email: str, password: str, full_name: str, role: str) -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name, "role": role},
    )
    assert r.status_code == 201, r.text
    return r.json()


def _login_token(client, email: str, password: str, mfa_code: str | None = None) -> dict:
    payload = {"email": email, "password": password}
    if mfa_code:
        payload["mfa_code"] = mfa_code
    r = client.post("/api/v1/auth/login", json=payload)
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_branding(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    b = client.get("/api/v1/branding")
    assert b.status_code == 200
    assert b.json()["app_name"] == "EduRec"


def test_auth_refresh_rotation_and_mfa(client):
    reg = _register_and_token(client, "mfa_user@test.edu", "SecurePass123!", "MFA User", "student")
    access = reg["access_token"]
    refresh = reg["refresh_token"]

    # Refresh token rotation
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    new_refresh = ref.json()["refresh_token"]
    assert new_refresh != refresh

    # Reusing old refresh token triggers revocation
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert reuse.status_code == 401

    # Setup & verify TOTP MFA
    setup = client.post("/api/v1/auth/mfa/setup", headers=_auth_header(access))
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    code = pyotp.TOTP(secret).now()

    ver = client.post("/api/v1/auth/mfa/verify", json={"code": code}, headers=_auth_header(access))
    assert ver.status_code == 200
    assert ver.json()["mfa_enabled"] is True

    # Login without MFA fails; with MFA succeeds
    fail_login = client.post("/api/v1/auth/login", json={"email": "mfa_user@test.edu", "password": "SecurePass123!"})
    assert fail_login.status_code == 401
    ok_login = _login_token(client, "mfa_user@test.edu", "SecurePass123!", mfa_code=pyotp.TOTP(secret).now())
    assert ok_login["user"]["mfa_enabled"] is True


def test_full_academic_lifecycle_tenant_isolation_and_verification(client):
    super_token = _login_token(client, "superadmin@eduvault.org", "SuperAdmin123!")["access_token"]
    inst_a_admin = _register_and_token(client, "admin_a@uni-a.edu", "AdminPass123!", "Admin A", "institution_admin")
    inst_b_admin = _register_and_token(client, "admin_b@uni-b.edu", "AdminPass123!", "Admin B", "institution_admin")

    # 1. Register Institution A and Institution B
    inst_payload = {
        "name": "Alpha Global University",
        "category": "University",
        "country": "United Kingdom",
        "state_region": "London",
        "city": "London",
        "address": "1 University Plaza",
        "official_email": "info@uni-a.edu",
        "phone": "+44 20 1111 2222",
        "accreditation_number": "ACC-A-001",
        "rep_name": "Admin A",
        "rep_designation": "Registrar",
    }
    ra = client.post("/api/v1/institutions", json=inst_payload, headers=_auth_header(inst_a_admin["access_token"]))
    assert ra.status_code == 201, ra.text
    inst_a_id = ra.json()["id"]
    assert ra.json()["status"] == "pending"

    rb = client.post(
        "/api/v1/institutions",
        json={**inst_payload, "name": "Beta College", "official_email": "info@uni-b.edu"},
        headers=_auth_header(inst_b_admin["access_token"]),
    )
    assert rb.status_code == 201
    inst_b_id = rb.json()["id"]

    # Super Admin approves Institution A (generates Ed25519 keypair)
    app_a = client.post(f"/api/v1/institutions/{inst_a_id}/approve", headers=_auth_header(super_token))
    assert app_a.status_code == 200
    assert app_a.json()["status"] == "approved"

    # 2. Tenant isolation check: Admin B cannot access Institution A
    forbid = client.get(f"/api/v1/institutions/{inst_a_id}/students", headers=_auth_header(inst_b_admin["access_token"]))
    assert forbid.status_code == 403

    # 3. Academic structure in Institution A
    hdr_a = _auth_header(inst_a_admin["access_token"])
    fac = client.post(f"/api/v1/institutions/{inst_a_id}/academic/faculties", json={"name": "Science", "code": "SCI"}, headers=hdr_a).json()
    dept = client.post(f"/api/v1/institutions/{inst_a_id}/academic/departments", json={"faculty_id": fac["id"], "name": "Computer Science", "code": "CSC"}, headers=hdr_a).json()
    prog = client.post(f"/api/v1/institutions/{inst_a_id}/academic/programmes", json={"department_id": dept["id"], "name": "B.Sc. Computer Science", "code": "BSCS"}, headers=hdr_a).json()
    course = client.post(
        f"/api/v1/institutions/{inst_a_id}/academic/courses",
        json={"department_id": dept["id"], "programme_id": prog["id"], "code": "CSC101", "title": "Intro to Computing", "credit_units": 4.0},
        headers=hdr_a,
    ).json()
    sess = client.post(f"/api/v1/institutions/{inst_a_id}/academic/sessions", json={"name": "2025/2026", "is_current": True}, headers=hdr_a).json()
    period_id = sess["periods"][0]["id"]

    # 4. Register Student + Bulk CSV Import preview & commit
    stu_user = _register_and_token(client, "ada@uni-a.edu", "StudentPass123!", "Ada Lovelace", "student")
    stu = client.post(
        f"/api/v1/institutions/{inst_a_id}/students",
        json={
            "student_number": "AGU/2025/001",
            "full_name": "Ada Lovelace",
            "email": "ada@uni-a.edu",
            "faculty_id": fac["id"],
            "department_id": dept["id"],
            "programme_id": prog["id"],
        },
        headers=hdr_a,
    ).json()

    csv_content = b"student_number,full_name,email,current_level,admission_year\nAGU/2025/002,Alan Turing,alan@uni-a.edu,100,2025\nAGU/2025/001,Duplicate Ada,dup@uni-a.edu,100,2025\n"
    prev = client.post(
        f"/api/v1/institutions/{inst_a_id}/students/import/preview",
        files={"file": ("students.csv", csv_content, "text/csv")},
        headers=hdr_a,
    )
    assert prev.status_code == 200
    assert prev.json()["valid_count"] == 1
    assert prev.json()["error_count"] == 1
    commit = client.post(
        f"/api/v1/institutions/{inst_a_id}/students/import/commit",
        json={"rows": prev.json()["valid_rows"], "is_imported_historical": True},
        headers=hdr_a,
    )
    assert commit.status_code == 201
    assert commit.json()["imported_count"] == 1

    # 5. Result processing workflow: Draft -> Submit -> Exam Officer -> Registrar -> Publish
    draft = client.post(
        f"/api/v1/institutions/{inst_a_id}/results",
        json={
            "student_id": stu["id"],
            "course_id": course["id"],
            "session_id": sess["id"],
            "period_id": period_id,
            "ca_score": 28.0,
            "exam_score": 64.0,
        },
        headers=hdr_a,
    )
    assert draft.status_code == 201
    res_id = draft.json()["id"]
    assert draft.json()["grade"] == "A"
    assert draft.json()["grade_point"] == 4.0

    assert client.post(f"/api/v1/institutions/{inst_a_id}/results/submit", json={"result_ids": [res_id]}, headers=hdr_a).status_code == 200
    assert client.post(f"/api/v1/institutions/{inst_a_id}/results/{res_id}/review", json={"decision": "approve"}, headers=hdr_a).status_code == 200
    assert client.post(f"/api/v1/institutions/{inst_a_id}/results/{res_id}/approve", headers=hdr_a).status_code == 200
    pub = client.post(f"/api/v1/institutions/{inst_a_id}/results/publish", json={"result_ids": [res_id]}, headers=hdr_a)
    assert pub.status_code == 200
    assert pub.json()["published_count"] == 1

    # Published result cannot be silently overwritten
    overwrite = client.post(
        f"/api/v1/institutions/{inst_a_id}/results",
        json={"student_id": stu["id"], "course_id": course["id"], "session_id": sess["id"], "period_id": period_id, "ca_score": 10.0, "exam_score": 10.0},
        headers=hdr_a,
    )
    assert overwrite.status_code == 409

    # Formal Correction Workflow increments version
    corr = client.post(
        f"/api/v1/institutions/{inst_a_id}/results/{res_id}/corrections",
        json={"proposed_ca_score": 29.0, "proposed_exam_score": 65.0, "justification": "Recount of exam script section B"},
        headers=hdr_a,
    )
    assert corr.status_code == 201
    dec = client.post(
        f"/api/v1/institutions/{inst_a_id}/results/corrections/{corr.json()['id']}/decide",
        json={"decision": "approve"},
        headers=hdr_a,
    )
    assert dec.status_code == 200

    # 6. Student & Guardian Portals
    stu_hdr = _auth_header(stu_user["access_token"])
    profiles = client.get("/api/v1/student/profiles", headers=stu_hdr)
    assert profiles.status_code == 200
    assert profiles.json()[0]["summary"]["cgpa"] == 4.0

    parent_user = _register_and_token(client, "parent_ada@eduvault.org", "ParentPass123!", "Parent Ada", "parent")
    par_hdr = _auth_header(parent_user["access_token"])
    # Without invite code, parent sees 0 wards
    assert client.get("/api/v1/guardian/wards", headers=par_hdr).json() == []
    inv = client.post("/api/v1/student/guardians/invite", json={"student_id": stu["id"], "relationship": "mother"}, headers=stu_hdr).json()
    assert client.post("/api/v1/guardian/link", json={"invite_code": inv["invite_code"]}, headers=par_hdr).status_code == 200
    wards = client.get("/api/v1/guardian/wards", headers=par_hdr).json()
    assert len(wards) == 1
    assert wards[0]["summary"]["cgpa"] == 4.0

    # Enrolled student cannot revoke or restrict an active parent/sponsor link; Institution Admin/Registrar can
    link_id = wards[0]["link_id"]
    assert client.patch(f"/api/v1/student/guardians/{link_id}", json={"can_view_results": False}, headers=stu_hdr).status_code == 403
    assert client.delete(f"/api/v1/student/guardians/{link_id}", headers=stu_hdr).status_code == 403

    assert client.patch(f"/api/v1/student/guardians/{link_id}", json={"can_view_results": False}, headers=hdr_a).status_code == 200
    restricted_wards = client.get("/api/v1/guardian/wards", headers=par_hdr).json()
    assert restricted_wards[0]["periods"] == []
    assert restricted_wards[0]["summary"]["restricted"] is True
    assert client.patch(f"/api/v1/student/guardians/{link_id}", json={"can_view_results": True}, headers=hdr_a).status_code == 200

    # Lecturer course-assignment restriction: unassigned lecturer gets 403
    lec_add = client.post(
        f"/api/v1/institutions/{inst_a_id}/staff",
        json={"email": "unassigned_lec@uni-a.edu", "full_name": "Prof. Unassigned", "role": "lecturer", "password": "LecturerPass123!"},
        headers=hdr_a,
    ).json()
    assert lec_add["role"] == "lecturer"
    lec_tok = _login_token(client, "unassigned_lec@uni-a.edu", "LecturerPass123!")["access_token"]
    lec_forbid = client.post(
        f"/api/v1/institutions/{inst_a_id}/results",
        json={"student_id": stu["id"], "course_id": course["id"], "session_id": sess["id"], "period_id": period_id, "ca_score": 20.0, "exam_score": 50.0},
        headers=_auth_header(lec_tok),
    )
    assert lec_forbid.status_code == 403

    # 7. Transcript Request, Fee Enforcement, Official PDF Generation, Digital Signature & Verification
    treq = client.post(
        "/api/v1/transcripts/requests",
        json={"student_id": stu["id"], "transcript_type": "official", "purpose": "Graduate Admissions"},
        headers=stu_hdr,
    )
    assert treq.status_code == 201
    treq_id = treq.json()["id"]

    # Paid transcript cannot be issued before payment or fee waiver -> 402
    unpaid_issue = client.post(f"/api/v1/transcripts/requests/{treq_id}/issue", headers=hdr_a)
    assert unpaid_issue.status_code == 402

    # Authorized officer waives fee (audited), then issues credential
    waive = client.post(f"/api/v1/transcripts/requests/{treq_id}/waive-fee", json={"reason": "Scholarship recipient"}, headers=hdr_a)
    assert waive.status_code == 200
    issued = client.post(f"/api/v1/transcripts/requests/{treq_id}/issue", headers=hdr_a)
    assert issued.status_code == 200, issued.text
    cred_id = issued.json()["credential_id"]
    verif_code = issued.json()["verification_code"]

    # Public code verification -> AUTHENTIC_AND_VALID
    pub_v = client.get(f"/api/v1/public/verify/{verif_code}")
    assert pub_v.status_code == 200
    assert pub_v.json()["outcome"] == "AUTHENTIC_AND_VALID"
    assert pub_v.json()["valid"] is True

    # Unauthenticated direct PDF download is strictly blocked -> 401
    unauth_pdf = client.get(f"/api/v1/credentials/{cred_id}/pdf")
    assert unauth_pdf.status_code == 401

    # Authorized user requests short-lived signed download link -> 200 PDF
    dl_link = client.post(f"/api/v1/credentials/{cred_id}/download-link", headers=stu_hdr)
    assert dl_link.status_code == 200
    pdf_resp = client.get(dl_link.json()["url"])
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    v_pdf = client.post("/api/v1/public/verify/upload", files={"file": ("transcript.pdf", pdf_resp.content, "application/pdf")})
    assert v_pdf.json()["outcome"] == "AUTHENTIC_AND_VALID"

    tampered = client.post("/api/v1/public/verify/upload", files={"file": ("tampered.pdf", pdf_resp.content + b"TAMPER", "application/pdf")})
    assert tampered.json()["outcome"] == "DOCUMENT_ALTERED"
    assert tampered.json()["valid"] is False

    # 8. Student Share Link & Employer Consented Verification
    share = client.post("/api/v1/shares", json={"credential_id": cred_id, "max_views": 1}, headers=stu_hdr).json()
    first_view = client.get(f"/api/v1/public/share/{share['token']}")
    assert first_view.status_code == 200
    second_view = client.get(f"/api/v1/public/share/{share['token']}")
    assert second_view.status_code == 410  # max_views=1 enforced

    emp = _register_and_token(client, "hr@acmecorp.org", "Employer123!", "ACME HR", "employer")
    emp_hdr = _auth_header(emp["access_token"])
    org = client.post(
        "/api/v1/verifications/organizations",
        json={"name": "ACME Corp", "org_type": "employer", "country": "US", "official_email": "hr@acmecorp.org"},
        headers=emp_hdr,
    ).json()
    assert org["is_verified"] is False

    # Unverified employer organization cannot request candidate verification -> 403
    unver_req = client.post(
        "/api/v1/verifications/requests",
        json={"organization_id": org["id"], "verification_code": verif_code, "purpose": "Background Check"},
        headers=emp_hdr,
    )
    assert unver_req.status_code == 403

    # Super Admin verifies organization -> now request succeeds
    assert client.post(f"/api/v1/verifications/organizations/{org['id']}/verify", headers=_auth_header(super_token)).status_code == 200
    vreq = client.post(
        "/api/v1/verifications/requests",
        json={"organization_id": org["id"], "verification_code": verif_code, "purpose": "Background Check"},
        headers=emp_hdr,
    ).json()
    # Student grants consent, Institution completes verification
    assert client.post(f"/api/v1/verifications/requests/{vreq['id']}/consent", json={"decision": "approved"}, headers=stu_hdr).status_code == 200
    comp = client.post(
        f"/api/v1/verifications/requests/{vreq['id']}/complete",
        json={"verification_status": "verified", "notes": "Confirmed against university registry"},
        headers=hdr_a,
    )
    assert comp.status_code == 200
    assert comp.json()["verification_status"] == "verified"

    # 9. Credential Revocation -> AUTHENTIC_BUT_REVOKED
    rev = client.post(f"/api/v1/credentials/{cred_id}/revoke", json={"reason": "Superseded by updated transcript"}, headers=hdr_a)
    assert rev.status_code == 200
    rev_check = client.get(f"/api/v1/public/verify/{verif_code}")
    assert rev_check.json()["outcome"] == "AUTHENTIC_BUT_REVOKED"
    assert rev_check.json()["valid"] is False


def test_payment_checkout_and_hmac_webhook(client):
    import time

    admin_user = _register_and_token(client, "billing@uni-c.edu", "BillingPass123!", "Billing Officer", "institution_admin")
    hdr = _auth_header(admin_user["access_token"])
    inst = client.post(
        "/api/v1/institutions",
        json={
            "name": "Gamma Polytechnic",
            "category": "Polytechnic",
            "country": "Nigeria",
            "state_region": "Lagos",
            "city": "Lagos",
            "address": "12 Tech Ave",
            "official_email": "info@uni-c.edu",
            "phone": "+234 800 000 0000",
            "rep_name": "Billing Officer",
            "rep_designation": "Bursar",
        },
        headers=hdr,
    ).json()

    chk = client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "inst_pro_test", "provider": "paystack", "country": "Nigeria", "institution_id": inst["id"]},
        headers=hdr,
    )
    assert chk.status_code == 200, chk.text
    ref = chk.json()["provider_reference"]

    body = json.dumps(
        {"event": "charge.success", "data": {"reference": ref, "amount": 29900, "currency": "USD"}}
    ).encode("utf-8")

    # Forged signature rejected
    bad = client.post("/api/v1/billing/webhooks/paystack", content=body, headers={"x-paystack-signature": "forged"})
    assert bad.status_code == 401

    # Valid Paystack HMAC-SHA512 accepted
    good_sig = hmac.new(settings.PAYSTACK_WEBHOOK_SECRET.encode("utf-8"), body, hashlib.sha512).hexdigest()
    ok = client.post("/api/v1/billing/webhooks/paystack", content=body, headers={"x-paystack-signature": good_sig})
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "succeeded"

    # Global fallback (US) routes to Flutterwave when Stripe is not configured; test Flutterwave verif-hash webhook
    chk_f = client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "inst_pro_test", "country": "US", "institution_id": inst["id"]},
        headers=hdr,
    ).json()
    assert chk_f["provider"] == "flutterwave"
    f_ref = chk_f["provider_reference"]
    f_body = json.dumps(
        {
            "event": "charge.completed",
            "data": {"tx_ref": f_ref, "status": "successful", "amount": 299.0, "currency": "USD"},
        }
    ).encode("utf-8")
    f_ok = client.post(
        "/api/v1/billing/webhooks/flutterwave",
        content=f_body,
        headers={"verif-hash": settings.FLUTTERWAVE_WEBHOOK_HASH},
    )
    assert f_ok.status_code == 200, f_ok.text
    assert f_ok.json()["status"] == "succeeded"

    # Also unit-check Stripe's `t=<ts>,v1=<hex>` signature verification helper
    from app.services.payments import payment_gateway
    s_body = b'{"type":"checkout.session.completed"}'
    ts = int(time.time())
    s_sig = hmac.new(settings.STRIPE_WEBHOOK_SECRET.encode("utf-8"), f"{ts}.".encode("utf-8") + s_body, hashlib.sha256).hexdigest()
    assert payment_gateway.verify_webhook_signature("stripe", s_body, f"t={ts},v1={s_sig}") is True

    hist = client.get("/api/v1/billing/history", headers=hdr).json()
    assert len(hist["subscriptions"]) >= 1
    assert hist["payments"][0]["status"] == "succeeded"
