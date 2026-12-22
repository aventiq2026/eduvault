def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_delegation_hod_scoping_course_edit_assistant_and_account_delete(client):
    # 1. Register Institution Admin & create a University
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "del_admin@uni.edu",
            "password": "Password123!",
            "full_name": "Uni Admin",
            "role": "institution_admin",
        },
    )
    assert r.status_code == 201, r.text
    admin_tok = r.json()["access_token"]

    inst = client.post(
        "/api/v1/institutions",
        headers=_auth_header(admin_tok),
        json={
            "name": "Delegation Test University",
            "category": "University",
            "country": "Nigeria",
            "state_region": "Lagos",
            "city": "Lagos",
            "address": "1 University Way",
            "official_email": "info@deluni.edu",
            "phone": "+234 8000000000",
            "rep_name": "Uni Admin",
            "rep_designation": "Registrar",
        },
    )
    assert inst.status_code == 201, inst.text
    inst_id = inst.json()["id"]

    # 2. Create Faculty & 2 Departments (CSC and MTH)
    fac = client.post(
        f"/api/v1/institutions/{inst_id}/academic/faculties",
        headers=_auth_header(admin_tok),
        json={"name": "Science", "code": "SCI"},
    ).json()
    dept_csc = client.post(
        f"/api/v1/institutions/{inst_id}/academic/departments",
        headers=_auth_header(admin_tok),
        json={"faculty_id": fac["id"], "name": "Computer Science", "code": "CSC"},
    ).json()
    dept_mth = client.post(
        f"/api/v1/institutions/{inst_id}/academic/departments",
        headers=_auth_header(admin_tok),
        json={"faculty_id": fac["id"], "name": "Mathematics", "code": "MTH"},
    ).json()

    # 3. Create Courses in CSC & MTH
    c_csc = client.post(
        f"/api/v1/institutions/{inst_id}/academic/courses",
        headers=_auth_header(admin_tok),
        json={"department_id": dept_csc["id"], "code": "COURSE CODE (CSC 101)", "title": "Intro CS", "credit_units": 3, "level": "100"},
    ).json()
    c_mth = client.post(
        f"/api/v1/institutions/{inst_id}/academic/courses",
        headers=_auth_header(admin_tok),
        json={"department_id": dept_mth["id"], "code": "MTH 101", "title": "Calculus", "credit_units": 3, "level": "100"},
    ).json()

    # Fix course code via CourseUpdate
    upd = client.patch(
        f"/api/v1/institutions/{inst_id}/academic/courses/{c_csc['id']}",
        headers=_auth_header(admin_tok),
        json={"code": "CSC 101", "title": "Introduction to Computer Science"},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["code"] == "CSC 101"

    # 4. Create Registrar, HOD (scoped to CSC), and Lecturer
    reg_res = client.post(
        f"/api/v1/institutions/{inst_id}/staff",
        headers=_auth_header(admin_tok),
        json={"email": "reg@deluni.edu", "full_name": "Uni Registrar", "role": "registrar"},
    ).json()
    hod_res = client.post(
        f"/api/v1/institutions/{inst_id}/staff",
        headers=_auth_header(admin_tok),
        json={"email": "hod_csc@deluni.edu", "full_name": "CSC HOD", "role": "hod", "department_id": dept_csc["id"]},
    ).json()
    lec_res = client.post(
        f"/api/v1/institutions/{inst_id}/staff",
        headers=_auth_header(admin_tok),
        json={"email": "lec@deluni.edu", "full_name": "Dr. Lec", "role": "lecturer", "department_id": dept_csc["id"]},
    ).json()

    reg_tok = client.post("/api/v1/auth/login", json={"email": "reg@deluni.edu", "password": reg_res["temporary_password"]}).json()["access_token"]
    hod_tok = client.post("/api/v1/auth/login", json={"email": "hod_csc@deluni.edu", "password": hod_res["temporary_password"]}).json()["access_token"]

    # 5. By default in University, Registrar CANNOT allocate lecturer; HOD CAN in CSC, CANNOT in MTH
    reg_alloc = client.patch(
        f"/api/v1/institutions/{inst_id}/academic/courses/{c_csc['id']}",
        headers=_auth_header(reg_tok),
        json={"lecturer_user_id": lec_res["user_id"]},
    )
    assert reg_alloc.status_code == 403

    hod_alloc_mth = client.patch(
        f"/api/v1/institutions/{inst_id}/academic/courses/{c_mth['id']}",
        headers=_auth_header(hod_tok),
        json={"lecturer_user_id": lec_res["user_id"]},
    )
    assert hod_alloc_mth.status_code == 403

    hod_alloc_csc = client.patch(
        f"/api/v1/institutions/{inst_id}/academic/courses/{c_csc['id']}",
        headers=_auth_header(hod_tok),
        json={"lecturer_user_id": lec_res["user_id"]},
    )
    assert hod_alloc_csc.status_code == 200
    assert hod_alloc_csc.json()["lecturer_user_id"] == lec_res["user_id"]

    # 6. Admin updates delegation policy to allow Registrar to allocate -> now Registrar succeeds
    pol = client.patch(
        f"/api/v1/institutions/{inst_id}",
        headers=_auth_header(admin_tok),
        json={"settings_json": {"delegation_policy": {"course_allocation_roles": ["institution_admin", "hod", "registrar"]}}},
    )
    assert pol.status_code == 200
    reg_alloc_ok = client.patch(
        f"/api/v1/institutions/{inst_id}/academic/courses/{c_mth['id']}",
        headers=_auth_header(reg_tok),
        json={"lecturer_user_id": lec_res["user_id"]},
    )
    assert reg_alloc_ok.status_code == 200

    # 7. Assistant chat endpoint (built-in fallback)
    chat = client.post(
        "/api/v1/assistant/chat",
        headers=_auth_header(hod_tok),
        json={"message": "How do I allocate a course?", "current_tab": "academic"},
    )
    assert chat.status_code == 200, chat.text
    assert chat.json()["mode"] == "builtin"
    assert "Delegation" in chat.json()["reply"] or "Settings" in chat.json()["reply"]

    # 8. Self-service account deletion + re-registration with same email
    del_me = client.delete("/api/v1/auth/me", headers=_auth_header(admin_tok))
    assert del_me.status_code == 200, del_me.text
    re_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "del_admin@uni.edu",
            "password": "NewPassword123!",
            "full_name": "Uni Admin Reborn",
            "role": "institution_admin",
        },
    )
    assert re_reg.status_code == 201, re_reg.text
