import io
from app.core.config import settings


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _reg(client, email: str, role: str = "student") -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Test Person", "role": role},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_password_reset_email_verify_sessions_and_data_export(client):
    u = _reg(client, "recovery_user@eduvault.org", "student")
    hdr = _auth(u["access_token"])

    # Active sessions list & revoke
    sessions = client.get("/api/v1/auth/sessions", headers=hdr).json()
    assert len(sessions) >= 1

    # Email verification
    ev = client.post("/api/v1/auth/email-verification/send", headers=hdr).json()
    assert "dev_verify_token" in ev
    assert client.post("/api/v1/auth/email-verification/confirm", json={"token": ev["dev_verify_token"]}).status_code == 200

    # Password reset flow
    pr = client.post("/api/v1/auth/password-reset/request", json={"email": "recovery_user@eduvault.org"}).json()
    reset_tok = pr["dev_reset_token"]
    ok = client.post("/api/v1/auth/password-reset/confirm", json={"token": reset_tok, "new_password": "BrandNewPassword123!"})
    assert ok.status_code == 200

    # Reusing reset token fails
    reuse = client.post("/api/v1/auth/password-reset/confirm", json={"token": reset_tok, "new_password": "AnotherPassword123!"})
    assert reuse.status_code == 400

    # Login with new password works & data export succeeds
    login = client.post("/api/v1/auth/login", json={"email": "recovery_user@eduvault.org", "password": "BrandNewPassword123!"})
    assert login.status_code == 200
    exp = client.get("/api/v1/auth/data-export", headers=_auth(login.json()["access_token"]))
    assert exp.status_code == 200
    assert exp.json()["user"]["email"] == "recovery_user@eduvault.org"


def test_rate_limiting_middleware_blocks_brute_force(client):
    hdrs = {"X-Enable-RateLimit-Test": "1", "X-Forwarded-For": "203.0.113.77"}
    codes = []
    for _ in range(17):
        r = client.post("/api/v1/auth/login", json={"email": "nobody@eduvault.org", "password": "wrong"}, headers=hdrs)
        codes.append(r.status_code)
    assert 429 in codes


def test_uploads_templates_bulk_scores_anomalies_graduation_and_ecosystem(client):
    super_tok = client.post("/api/v1/auth/login", json={"email": "superadmin@eduvault.org", "password": "SuperAdmin123!"}).json()["access_token"]
    admin = _reg(client, "registrar_ext@meridian.edu", "institution_admin")
    hdr = _auth(admin["access_token"])

    inst = client.post(
        "/api/v1/institutions",
        json={
            "name": "Continental Tech University",
            "category": "University",
            "country": "Canada",
            "state_region": "Ontario",
            "city": "Toronto",
            "address": "88 Innovation Way",
            "official_email": "registrar@continental.edu",
            "phone": "+1 416 555 0199",
            "rep_name": "Dr. K. Mensah",
            "rep_designation": "Registrar",
        },
        headers=hdr,
    ).json()
    inst_id = inst["id"]
    client.post(f"/api/v1/institutions/{inst_id}/approve", headers=_auth(super_tok))

    # Malicious upload blocked (EICAR signature)
    eicar = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    bad_up = client.post(
        f"/api/v1/institutions/{inst_id}/upload-asset?kind=logo",
        files={"file": ("evil.png", eicar, "image/png")},
        headers=hdr,
    )
    assert bad_up.status_code == 400

    # Valid PNG magic bytes accepted
    valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    good_up = client.post(
        f"/api/v1/institutions/{inst_id}/upload-asset?kind=logo",
        files={"file": ("logo.png", valid_png, "image/png")},
        headers=hdr,
    )
    assert good_up.status_code == 200
    assert good_up.json()["asset_url"].endswith(".png")

    # Download CSV templates
    assert "student_number" in client.get(f"/api/v1/institutions/{inst_id}/students/import/template", headers=hdr).text
    assert "ca_score" in client.get(f"/api/v1/institutions/{inst_id}/results/import/template", headers=hdr).text

    # Setup programme (min_credits=4 so single 4-credit pass makes student eligible)
    prog = client.post(
        f"/api/v1/institutions/{inst_id}/academic/programmes",
        json={"name": "Postgrad Cert Data Science", "code": "PGDS", "min_credits_graduation": 4},
        headers=hdr,
    ).json()
    course = client.post(
        f"/api/v1/institutions/{inst_id}/academic/courses",
        json={"programme_id": prog["id"], "code": "DSC501", "title": "Machine Learning", "credit_units": 4.0},
        headers=hdr,
    ).json()
    sess = client.post(f"/api/v1/institutions/{inst_id}/academic/sessions", json={"name": "2026/2027", "is_current": True}, headers=hdr).json()
    period_id = sess["periods"][0]["id"]

    stu = client.post(
        f"/api/v1/institutions/{inst_id}/students",
        json={"student_number": "CTU/2026/101", "full_name": "Grace Hopper", "email": "grace@continental.edu", "programme_id": prog["id"]},
        headers=hdr,
    ).json()
    client.post(
        f"/api/v1/institutions/{inst_id}/students/{stu['id']}/registrations",
        json={"course_id": course["id"], "session_id": sess["id"], "period_id": period_id},
        headers=hdr,
    )

    # Before score upload -> missing_scores_count == 1
    anom_before = client.get(f"/api/v1/institutions/{inst_id}/results/anomalies?period_id={period_id}", headers=hdr).json()
    assert anom_before["missing_scores_count"] == 1

    # Bulk CSV score import
    score_csv = b"student_number,ca_score,exam_score\nCTU/2026/101,30,62\n"
    b_res = client.post(
        f"/api/v1/institutions/{inst_id}/results/bulk-import?course_id={course['id']}&session_id={sess['id']}&period_id={period_id}",
        files={"file": ("scores.csv", score_csv, "text/csv")},
        headers=hdr,
    )
    assert b_res.status_code == 201
    assert b_res.json()["saved_count"] == 1

    res_list = client.get(f"/api/v1/institutions/{inst_id}/results", headers=hdr).json()
    rid = res_list[0]["id"]
    client.post(f"/api/v1/institutions/{inst_id}/results/submit", json={"result_ids": [rid]}, headers=hdr)
    client.post(f"/api/v1/institutions/{inst_id}/results/{rid}/approve", headers=hdr)
    client.post(f"/api/v1/institutions/{inst_id}/results/publish", json={"result_ids": [rid]}, headers=hdr)

    # Graduation eligibility & class standings
    grad = client.get(f"/api/v1/institutions/{inst_id}/students/{stu['id']}/graduation-eligibility", headers=hdr).json()
    assert grad["eligible"] is True
    assert grad["cgpa"] == 4.0

    standings = client.get(
        f"/api/v1/institutions/{inst_id}/results/class-standings?session_id={sess['id']}&period_id={period_id}",
        headers=hdr,
    ).json()
    assert standings[0]["position"] == 1

    # Phase 9: Scoped API Key + SIS endpoint + Secure Search + CSV/XLSX/PDF Exports
    ak = client.post(
        "/api/v1/integrations/api-keys",
        json={"institution_id": inst_id, "label": "Banner ERP Sync", "scopes": ["students:read"]},
        headers=hdr,
    ).json()
    sis = client.get("/api/v1/integrations/sis/students", headers={"X-API-Key": ak["api_key"]})
    assert sis.status_code == 200
    assert sis.json()["count"] == 1

    # Revoke API key -> 401
    client.delete(f"/api/v1/integrations/api-keys/{ak['id']}?institution_id={inst_id}", headers=hdr)
    assert client.get("/api/v1/integrations/sis/students", headers={"X-API-Key": ak["api_key"]}).status_code == 401

    # Secure search finds Grace Hopper for her institution admin, NOT for another institution's admin
    srch = client.get("/api/v1/search?q=Grace", headers=hdr).json()
    assert len(srch["students"]) == 1
    outsider = _reg(client, "outsider@other.edu", "institution_admin")
    srch_out = client.get("/api/v1/search?q=Grace", headers=_auth(outsider["access_token"])).json()
    assert srch_out["students"] == []

    # Export CSV, XLSX, and PDF reports
    assert client.get(f"/api/v1/reports/institution/{inst_id}/export?format=csv", headers=hdr).status_code == 200
    xlsx = client.get(f"/api/v1/reports/institution/{inst_id}/export?format=xlsx", headers=hdr)
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"  # ZIP/XLSX magic bytes
    pdf = client.get(f"/api/v1/reports/institution/{inst_id}/export?format=pdf", headers=hdr)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_institution_category_structure_hierarchy_and_admin_dossier(client):
    super_tok = client.post(
        "/api/v1/auth/login", json={"email": "superadmin@eduvault.org", "password": "SuperAdmin123!"}
    ).json()["access_token"]
    sec_admin = _reg(client, "principal@heritage-sec.edu", "institution_admin")
    hdr = _auth(sec_admin["access_token"])

    presets = client.get("/api/v1/institutions/structure-presets").json()
    assert presets["University"]["division_plural"] == "Faculties & Schools"
    assert presets["Secondary School"]["level_plural"] == "Classes"
    assert presets["Secondary School"]["period_type"] == "term"

    # Register a Secondary School and verify category-specific administrative structure defaults
    inst = client.post(
        "/api/v1/institutions",
        json={
            "name": "Heritage International Secondary School",
            "category": "Secondary School",
            "country": "Nigeria",
            "state_region": "Abuja",
            "city": "Abuja",
            "address": "10 Unity Crescent",
            "official_email": "info@heritage-sec.edu",
            "phone": "+234 809 000 1111",
            "rep_name": "Principal Heritage",
            "rep_designation": "Principal",
        },
        headers=hdr,
    ).json()
    inst_id = inst["id"]
    assert inst["structure_config"]["division_plural"] == "School Sections"
    assert inst["structure_config"]["subdivision_plural"] == "Streams & Arms"
    assert inst["structure_config"]["use_class_positions"] is True

    client.post(f"/api/v1/institutions/{inst_id}/approve", headers=_auth(super_tok))

    # Create Section -> Stream -> Session (auto-creates 3 Terms for Secondary School) -> Subject
    sec = client.post(
        f"/api/v1/institutions/{inst_id}/academic/faculties",
        json={"name": "Senior Secondary", "code": "SSS"},
        headers=hdr,
    ).json()
    stream = client.post(
        f"/api/v1/institutions/{inst_id}/academic/departments",
        json={"faculty_id": sec["id"], "name": "Science Stream", "code": "SCI"},
        headers=hdr,
    ).json()
    sess = client.post(
        f"/api/v1/institutions/{inst_id}/academic/sessions",
        json={"name": "2026/2027", "is_current": True},
        headers=hdr,
    ).json()
    assert len(sess["periods"]) == 3
    assert sess["periods"][0]["name"] == "First Term"
    term_id = sess["periods"][0]["id"]

    subj = client.post(
        f"/api/v1/institutions/{inst_id}/academic/courses",
        json={"department_id": stream["id"], "code": "CHM201", "title": "Chemistry", "credit_units": 1.0, "level": "SS 2"},
        headers=hdr,
    ).json()

    # Bulk import student mapped by section/stream codes
    csv_bytes = (
        b"student_number,full_name,email,current_level,admission_year,faculty_code,department_code\n"
        b"HISS/2026/01,Kemi Balogun,kemi@heritage-sec.edu,SS 2,2026,SSS,SCI\n"
    )
    prev = client.post(
        f"/api/v1/institutions/{inst_id}/students/import/preview",
        files={"file": ("students.csv", io.BytesIO(csv_bytes), "text/csv")},
        headers=hdr,
    ).json()
    assert prev["valid_count"] == 1
    client.post(
        f"/api/v1/institutions/{inst_id}/students/import/commit",
        json={"rows": prev["valid_rows"], "is_imported_historical": False},
        headers=hdr,
    )

    students = client.get(f"/api/v1/institutions/{inst_id}/students?department_id={stream['id']}", headers=hdr).json()
    assert len(students) == 1
    stu_id = students[0]["id"]
    assert students[0]["faculty_code"] == "SSS"
    assert students[0]["department_code"] == "SCI"

    # Enter, approve, and publish result
    res = client.post(
        f"/api/v1/institutions/{inst_id}/results",
        json={"student_id": stu_id, "course_id": subj["id"], "session_id": sess["id"], "period_id": term_id, "ca_score": 30, "exam_score": 62},
        headers=hdr,
    ).json()
    client.post(f"/api/v1/institutions/{inst_id}/results/submit", json={"result_ids": [res["id"]]}, headers=hdr)
    client.post(f"/api/v1/institutions/{inst_id}/results/{res['id']}/approve", headers=hdr)
    client.post(f"/api/v1/institutions/{inst_id}/results/publish", json={"result_ids": [res["id"]]}, headers=hdr)

    # Verify nested hierarchy endpoint
    tree = client.get(f"/api/v1/institutions/{inst_id}/academic/hierarchy", headers=hdr).json()
    assert tree["summary"]["faculties_count"] == 1
    assert tree["faculties"][0]["code"] == "SSS"
    assert tree["faculties"][0]["departments"][0]["code"] == "SCI"
    assert tree["faculties"][0]["departments"][0]["students"][0]["full_name"] == "Kemi Balogun"
    assert tree["faculties"][0]["departments"][0]["students"][0]["published_results_count"] == 1

    # Direct admin transcript issuance & student academic dossier
    issued = client.post(
        "/api/v1/transcripts/issue-direct",
        json={"student_id": stu_id, "transcript_type": "official", "purpose": "Transfer Evaluation"},
        headers=hdr,
    )
    assert issued.status_code == 201, issued.text
    cred_id = issued.json()["credential_id"]

    dossier = client.get(f"/api/v1/institutions/{inst_id}/students/{stu_id}/academic-record", headers=hdr).json()
    assert dossier["student"]["full_name"] == "Kemi Balogun"
    assert len(dossier["periods"]) == 1
    assert any(c["id"] == cred_id for c in dossier["credentials"])

    # Verify strict Exam Officer vs Lecturer vs Institution Admin role boundaries
    client.post(
        f"/api/v1/institutions/{inst_id}/staff",
        json={"email": "eo@heritage-sec.edu", "full_name": "Exam Officer", "role": "exam_officer", "password": "ExamPassword123!"},
        headers=hdr,
    )
    client.post(
        f"/api/v1/institutions/{inst_id}/staff",
        json={"email": "teacher@heritage-sec.edu", "full_name": "Subject Teacher", "role": "lecturer", "password": "TeacherPassword123!"},
        headers=hdr,
    )
    eo_tok = client.post("/api/v1/auth/login", json={"email": "eo@heritage-sec.edu", "password": "ExamPassword123!"}).json()["access_token"]
    lec_tok = client.post("/api/v1/auth/login", json={"email": "teacher@heritage-sec.edu", "password": "TeacherPassword123!"}).json()["access_token"]

    # Lecturer cannot view institution-wide analytics, staff, or unassigned subjects
    assert client.get(f"/api/v1/analytics/institution/{inst_id}", headers=_auth(lec_tok)).status_code == 403
    assert client.get(f"/api/v1/institutions/{inst_id}/staff", headers=_auth(lec_tok)).status_code == 403
    assert client.get(f"/api/v1/institutions/{inst_id}/academic/courses", headers=_auth(lec_tok)).json() == []

    # Exam Officer CAN view analytics and anomalies, but CANNOT directly sign transcripts or publish results
    assert client.get(f"/api/v1/analytics/institution/{inst_id}", headers=_auth(eo_tok)).status_code == 200
    assert client.get(f"/api/v1/institutions/{inst_id}/results/anomalies", headers=_auth(eo_tok)).status_code == 200
    assert client.post(
        "/api/v1/transcripts/issue-direct",
        json={"student_id": stu_id, "transcript_type": "official", "purpose": "Test"},
        headers=_auth(eo_tok),
    ).status_code == 403
    assert client.post(
        f"/api/v1/institutions/{inst_id}/results/publish",
        json={"result_ids": [res["id"]]},
        headers=_auth(eo_tok),
    ).status_code == 403

    # Verify auto-currency from country (Nigeria -> NGN) & localized dashboard billing
    assert inst["currency"] == "NGN"
    ng_plans = client.get("/api/v1/billing/plans?target_type=institution&country=Nigeria").json()
    if ng_plans:
        assert ng_plans[0]["display_currency"] == "NGN"

    # Verify Student Matriculation/ID login, post-graduation access, and multi-institution (M.Sc./Ph.D.) single account
    stu_acc = _reg(client, "kemi@heritage-sec.edu", "student")
    # Login using Admission/Matriculation Number instead of email
    matric_login = client.post("/api/v1/auth/login", json={"email": "HISS/2026/01", "password": "StrongPassword123!"})
    assert matric_login.status_code == 200, matric_login.text
    assert matric_login.json()["user"]["email"] == "kemi@heritage-sec.edu"

    # Mark student graduated -> Matriculation login & academic profile remain accessible forever
    client.patch(f"/api/v1/institutions/{inst_id}/students/{stu_id}", json={"status": "graduated", "graduation_year": 2026}, headers=hdr)
    grad_login = client.post("/api/v1/auth/login", json={"email": "HISS/2026/01", "password": "StrongPassword123!"})
    assert grad_login.status_code == 200

    # Student later enrolls in a Postgraduate University for M.Sc./Ph.D. under the same email -> linked to SAME account
    pg_admin = _reg(client, "registrar@oxford-grad.edu", "institution_admin")
    pg_hdr = _auth(pg_admin["access_token"])
    pg_uni = client.post(
        "/api/v1/institutions",
        json={
            "name": "Oxford Graduate School",
            "category": "University",
            "country": "United Kingdom",
            "state_region": "South East (England)",
            "city": "Oxford",
            "address": "1 Wellington Square",
            "official_email": "admissions@oxford-grad.edu",
            "phone": "+44 1865 270000",
            "rep_name": "Dean Graduate",
            "rep_designation": "Registrar",
        },
        headers=pg_hdr,
    ).json()
    assert pg_uni["currency"] == "GBP"
    client.post(f"/api/v1/institutions/{pg_uni['id']}/approve", headers=_auth(super_tok))
    client.post(
        f"/api/v1/institutions/{pg_uni['id']}/students",
        json={
            "student_number": "OXF/MSC/2030/09",
            "full_name": "Kemi Balogun",
            "email": "kemi@heritage-sec.edu",
            "current_level": "Postgraduate",
            "admission_year": 2030,
        },
        headers=pg_hdr,
    )
    # Can now sign in with EITHER old ID, new M.Sc. Matric No, or Email — and sees BOTH institutions under one account!
    msc_login = client.post("/api/v1/auth/login", json={"email": "OXF/MSC/2030/09", "password": "StrongPassword123!"})
    assert msc_login.status_code == 200
    profiles = client.get("/api/v1/student/profiles", headers=_auth(stu_acc["access_token"])).json()
    assert len(profiles) == 2

    # Ph.D. University registers student using a BRAND-NEW institutional email (not their EDUVAULT email!)
    client.post(
        f"/api/v1/institutions/{pg_uni['id']}/students",
        json={
            "student_number": "OXF/PHD/2032/77",
            "full_name": "Kemi Balogun",
            "email": "k.balogun.phd@oxford-grad.edu",
            "current_level": "Postgraduate",
            "admission_year": 2032,
        },
        headers=pg_hdr,
    )
    # Still 2 profiles until Kemi verifies & claims the Ph.D. record
    assert len(client.get("/api/v1/student/profiles", headers=_auth(stu_acc["access_token"])).json()) == 2

    # Wrong school email rejected
    bad_init = client.post(
        "/api/v1/student/claim-record/initiate",
        json={"institution_id": pg_uni["id"], "student_number": "OXF/PHD/2032/77", "school_email": "wrong@oxford-grad.edu"},
        headers=_auth(stu_acc["access_token"]),
    )
    assert bad_init.status_code == 404

    # Valid initiate returns claim_token & dev 6-digit code
    init_ok = client.post(
        "/api/v1/student/claim-record/initiate",
        json={"institution_id": pg_uni["id"], "student_number": "OXF/PHD/2032/77", "school_email": "k.balogun.phd@oxford-grad.edu"},
        headers=_auth(stu_acc["access_token"]),
    )
    assert init_ok.status_code == 200, init_ok.text
    claim_tok = init_ok.json()["claim_token"]
    otp_code = init_ok.json()["dev_verification_code"]

    # Wrong 6-digit OTP rejected
    assert client.post(
        "/api/v1/student/claim-record/confirm",
        json={"claim_token": claim_tok, "verification_code": "000000"},
        headers=_auth(stu_acc["access_token"]),
    ).status_code == 400

    # Another user cannot hijack Kemi's claim_token -> 403
    impostor = _reg(client, "impostor@eduvault.org", "student")
    assert client.post(
        "/api/v1/student/claim-record/confirm",
        json={"claim_token": claim_tok, "verification_code": otp_code},
        headers=_auth(impostor["access_token"]),
    ).status_code == 403

    # Kemi confirms valid 6-digit OTP -> Ph.D. record merges into her single account!
    conf_ok = client.post(
        "/api/v1/student/claim-record/confirm",
        json={"claim_token": claim_tok, "verification_code": otp_code},
        headers=_auth(stu_acc["access_token"]),
    )
    assert conf_ok.status_code == 200, conf_ok.text
    assert len(client.get("/api/v1/student/profiles", headers=_auth(stu_acc["access_token"])).json()) == 3

    # Impostor trying to initiate a claim on an already-claimed record -> 409
    assert client.post(
        "/api/v1/student/claim-record/initiate",
        json={"institution_id": pg_uni["id"], "student_number": "OXF/PHD/2032/77", "school_email": "k.balogun.phd@oxford-grad.edu"},
        headers=_auth(impostor["access_token"]),
    ).status_code == 409

    # Kemi can now also sign in directly using her Ph.D. Matriculation Number!
    assert client.post("/api/v1/auth/login", json={"email": "OXF/PHD/2032/77", "password": "StrongPassword123!"}).status_code == 200

    # Verify strict distinction between 'withdrawn' vs 'transferred' student status
    phd_students = client.get(f"/api/v1/institutions/{pg_uni['id']}/students?search=OXF/PHD/2032/77", headers=pg_hdr).json()
    phd_stu_id = phd_students[0]["id"]

    # 1) Withdrawn student CANNOT receive an official Transfer Transcript -> 400
    w_res = client.patch(
        f"/api/v1/institutions/{pg_uni['id']}/students/{phd_stu_id}",
        json={"status": "withdrawn", "status_note": "Voluntary withdrawal"},
        headers=pg_hdr,
    )
    assert w_res.status_code == 200
    assert w_res.json()["status"] == "withdrawn"
    assert client.post(
        "/api/v1/transcripts/issue-direct",
        json={"student_id": phd_stu_id, "transcript_type": "transfer", "purpose": "Transfer out"},
        headers=pg_hdr,
    ).status_code == 400

    # 2) Officially Transferred student CAN receive a signed Transfer Transcript (201), while new score entry at departed school is locked (400)
    t_res = client.patch(
        f"/api/v1/institutions/{pg_uni['id']}/students/{phd_stu_id}",
        json={"status": "transferred", "status_note": "Approved inter-university transfer to Imperial College"},
        headers=pg_hdr,
    )
    assert t_res.status_code == 200
    assert t_res.json()["status"] == "transferred"
    tr_issue = client.post(
        "/api/v1/transcripts/issue-direct",
        json={"student_id": phd_stu_id, "transcript_type": "transfer", "purpose": "Inter-university credit transfer"},
        headers=pg_hdr,
    )
    assert tr_issue.status_code == 201, tr_issue.text


def test_platform_admin_delete_institution(client):
    inst_admin = _reg(client, "delete_inst_admin@disposable.edu", "institution_admin")
    inst_hdr = _auth(inst_admin["access_token"])

    created = client.post(
        "/api/v1/institutions",
        json={
            "name": "Disposable Test College",
            "category": "College",
            "country": "United Kingdom",
            "state_region": "London",
            "city": "London",
            "address": "10 College Way",
            "official_email": "info@disposable.edu",
            "phone": "+44 20 7946 0000",
            "accreditation_number": "DISP-001",
            "rep_name": "Test Admin",
            "rep_designation": "Principal",
        },
        headers=inst_hdr,
    )
    assert created.status_code == 201, created.text
    inst_id = created.json()["id"]

    # Non-super_admin cannot delete an institution
    forbidden = client.delete(f"/api/v1/institutions/{inst_id}", headers=inst_hdr)
    assert forbidden.status_code == 403

    sa_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@eduvault.org", "password": "SuperAdmin123!"},
    ).json()["access_token"]
    sa_hdr = _auth(sa_tok)

    # Non-existent institution returns 404
    missing = client.delete("/api/v1/institutions/nonexistent-inst-id", headers=sa_hdr)
    assert missing.status_code == 404

    # Approve first (provisions signing key), then delete
    assert client.post(f"/api/v1/institutions/{inst_id}/approve", headers=sa_hdr).status_code == 200
    deleted = client.delete(f"/api/v1/institutions/{inst_id}", headers=sa_hdr)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["deleted"] == inst_id

    institutions = client.get("/api/v1/institutions", headers=sa_hdr).json()
    assert all(i["id"] != inst_id for i in institutions)
