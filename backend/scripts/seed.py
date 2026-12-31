"""Controlled development & demo seed script for EDUVAULT.
Run: python -m scripts.seed (from backend/ directory)
Never run with demo credentials in production.
"""
from datetime import datetime, timezone
from app.core.crypto import generate_ed25519_keypair
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.academic import AcademicResult, GuardianLink, Student
from app.models.billing import SubscriptionPlan
from app.models.credential import Organization
from app.models.institution import (
    AcademicPeriod,
    AcademicSession,
    Course,
    Department,
    Faculty,
    GradingScheme,
    Institution,
    InstitutionSigningKey,
    Programme,
)
from app.models.user import InstitutionMembership, User
from app.services.grading import DEFAULT_GLOBAL_4_SCALE, evaluate_score


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # 1. Subscription Plans (separate Secondary / K-12 tiers vs Higher Institution tiers)
        plans = [
            ("sec_starter_monthly", "Secondary Starter", "institution", "secondary", "monthly", 29.0, 500, None,
             ["Up to 500 students", "Term result processing & report cards", "Parent & student portals", "Standard support"]),
            ("sec_pro_monthly", "Secondary Professional", "institution", "secondary", "monthly", 69.0, 2000, None,
             ["Up to 2,000 students", "Signed PDF transcripts & QR codes", "Guardian invites & analytics", "Priority support"]),
            ("sec_enterprise_yearly", "Secondary Annual", "institution", "secondary", "yearly", 690.0, None, None,
             ["Unlimited students", "Custom school branding", "Bulk CSV/XLSX import & API access", "Dedicated support"]),
            ("inst_starter_monthly", "Starter", "institution", "higher_ed", "monthly", 99.0, 500, None,
             ["Up to 500 students", "Result processing & approvals", "Student portal access", "Standard support"]),
            ("inst_pro_monthly", "Professional", "institution", "higher_ed", "monthly", 299.0, 5000, None,
             ["Up to 5,000 students", "Signed PDF transcripts & QR codes", "Parent/Guardian portal", "Priority support"]),
            ("inst_enterprise_yearly", "Enterprise", "institution", "higher_ed", "yearly", 4990.0, None, None,
             ["Unlimited students", "Custom white-label branding", "Bulk migration & API integrations", "Dedicated SLA"]),
            ("student_official_transcript", "Official Transcript Delivery", "student", None, "pay_as_you_go", 15.0, None, None,
             ["Digitally signed official PDF", "QR & hash verification", "Unlimited sharing links"]),
            ("employer_payg", "Employer Pay-As-You-Go", "employer", None, "pay_as_you_go", 10.0, None, 1,
             ["Single candidate verification", "Signed verification report", "Audit receipt"]),
            ("employer_monthly", "Employer Growth Plan", "employer", None, "monthly", 149.0, None, 50,
             ["Up to 50 verifications/month", "Team recruitment seats", "Bulk PDF verification"]),
        ]
        for code, name, target, inst_tier, interval, price, slim, vlim, feats in plans:
            existing_plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.code == code).first()
            if not existing_plan:
                db.add(
                    SubscriptionPlan(
                        code=code,
                        name=name,
                        target_type=target,
                        institution_tier=inst_tier,
                        billing_interval=interval,
                        price_amount=price,
                        currency="USD",
                        student_limit=slim,
                        verification_limit=vlim,
                        features_json=feats,
                    )
                )
            elif existing_plan.institution_tier is None and inst_tier is not None:
                existing_plan.institution_tier = inst_tier

        # 2. Platform Super Admin
        super_admin = db.query(User).filter(User.email == "superadmin@eduvault.org").first()
        if not super_admin:
            super_admin = User(
                email="superadmin@eduvault.org",
                password_hash=hash_password("SuperAdmin123!"),
                full_name="EDUVAULT Platform Administrator",
                role="super_admin",
            )
            db.add(super_admin)
            db.flush()

        # 3. Sample Institution & Users
        inst_admin = db.query(User).filter(User.email == "admin@meridian.edu").first()
        if not inst_admin:
            inst_admin = User(
                email="admin@meridian.edu",
                password_hash=hash_password("Institution123!"),
                full_name="Dr. Elena Vance",
                role="institution_admin",
            )
            db.add(inst_admin)
            db.flush()

        inst = db.query(Institution).filter(Institution.slug == "meridian-international-university").first()
        if not inst:
            inst = Institution(
                name="Meridian International University",
                slug="meridian-international-university",
                category="University",
                country="United Kingdom",
                state_region="London",
                city="London",
                address="120 Academic Way, Bloomsbury, London",
                website="https://meridian.edu.example",
                official_email="registrar@meridian.edu",
                phone="+44 20 7946 0100",
                accreditation_number="UK-HE-90421",
                rep_name="Dr. Elena Vance",
                rep_designation="University Registrar",
                status="approved",
                approved_by=super_admin.id,
                approved_at=datetime.now(timezone.utc),
                currency="USD",
            )
            db.add(inst)
            db.flush()

            db.add(InstitutionMembership(user_id=inst_admin.id, institution_id=inst.id, role="institution_admin", permissions_json=["*"]))
            key_id, pub_pem, enc_priv = generate_ed25519_keypair()
            db.add(InstitutionSigningKey(institution_id=inst.id, key_id=key_id, public_key_pem=pub_pem, encrypted_private_key=enc_priv))
            db.add(GradingScheme(institution_id=inst.id, name="Global 4.0 GPA Scale", scale_type="gpa_4", max_point=4.0, pass_mark=50.0, rules_json=DEFAULT_GLOBAL_4_SCALE, is_default=True))

            fac = Faculty(institution_id=inst.id, name="Faculty of Engineering & Computing", code="FEC")
            db.add(fac)
            db.flush()
            dept = Department(institution_id=inst.id, faculty_id=fac.id, name="Computer Science", code="CSC")
            db.add(dept)
            db.flush()
            prog = Programme(institution_id=inst.id, department_id=dept.id, name="B.Sc. Computer Science", code="BSCS", degree_type="B.Sc.", duration_years=4, min_credits_graduation=120)
            db.add(prog)
            db.flush()

            lecturer = User(email="lecturer@meridian.edu", password_hash=hash_password("Lecturer123!"), full_name="Prof. Marcus Sterling", role="lecturer")
            db.add(lecturer)
            db.flush()
            db.add(InstitutionMembership(user_id=lecturer.id, institution_id=inst.id, role="lecturer"))

            c1 = Course(institution_id=inst.id, department_id=dept.id, programme_id=prog.id, code="CSC301", title="Algorithms & Data Structures", credit_units=4.0, level="300", lecturer_user_id=lecturer.id)
            c2 = Course(institution_id=inst.id, department_id=dept.id, programme_id=prog.id, code="CSC305", title="Distributed Systems", credit_units=3.0, level="300", lecturer_user_id=lecturer.id)
            c3 = Course(institution_id=inst.id, department_id=dept.id, programme_id=prog.id, code="CSC309", title="Applied Cryptography", credit_units=3.0, level="300", lecturer_user_id=lecturer.id)
            db.add_all([c1, c2, c3])
            db.flush()

            sess = AcademicSession(institution_id=inst.id, name="2025/2026", is_current=True)
            db.add(sess)
            db.flush()
            p1 = AcademicPeriod(institution_id=inst.id, session_id=sess.id, name="First Semester", period_type="semester", order_index=1, is_current=True)
            db.add(p1)
            db.flush()

            stu_user = User(email="student@meridian.edu", password_hash=hash_password("Student123!"), full_name="Amara Okafor", role="student")
            db.add(stu_user)
            db.flush()
            db.add(InstitutionMembership(user_id=stu_user.id, institution_id=inst.id, role="student"))

            stu = Student(
                institution_id=inst.id,
                user_id=stu_user.id,
                student_number="MIU/2023/00412",
                full_name="Amara Okafor",
                email="student@meridian.edu",
                faculty_id=fac.id,
                department_id=dept.id,
                programme_id=prog.id,
                current_level="300",
                admission_year=2023,
            )
            db.add(stu)
            db.flush()

            for course, ca, exam in [(c1, 28.0, 64.0), (c2, 26.0, 58.0), (c3, 29.0, 61.0)]:
                total = ca + exam
                g, gp, rem = evaluate_score(total, DEFAULT_GLOBAL_4_SCALE)
                db.add(
                    AcademicResult(
                        institution_id=inst.id,
                        student_id=stu.id,
                        course_id=course.id,
                        session_id=sess.id,
                        period_id=p1.id,
                        ca_score=ca,
                        exam_score=exam,
                        total_score=total,
                        grade=g,
                        grade_point=gp,
                        credit_units=course.credit_units,
                        remark=rem,
                        attendance_pct=96.0,
                        status="published",
                        published_at=datetime.now(timezone.utc),
                    )
                )

            parent_user = User(email="parent@eduvault.org", password_hash=hash_password("Parent123!"), full_name="Chidi Okafor", role="parent")
            db.add(parent_user)
            db.flush()
            db.add(
                GuardianLink(
                    student_id=stu.id,
                    guardian_user_id=parent_user.id,
                    relationship="parent",
                    invite_code="GRD-DEMO2026",
                    status="active",
                    authorized_at=datetime.now(timezone.utc),
                )
            )

            emp_user = User(email="recruiter@globaltech.org", password_hash=hash_password("Employer123!"), full_name="Sarah Jenkins", role="employer")
            db.add(emp_user)
            db.flush()
            db.add(
                Organization(
                    owner_user_id=emp_user.id,
                    name="GlobalTech Engineering Ltd",
                    org_type="employer",
                    country="United States",
                    website="https://globaltech.org",
                    official_email="hr@globaltech.org",
                    is_verified=True,
                )
            )

        # Ensure multi-faculty & multi-department structure exists on Meridian International University
        if inst:
            fec = db.query(Faculty).filter(Faculty.institution_id == inst.id, Faculty.code == "FEC").first()
            sess = db.query(AcademicSession).filter(AcademicSession.institution_id == inst.id, AcademicSession.name == "2025/2026").first()
            p1 = db.query(AcademicPeriod).filter(AcademicPeriod.institution_id == inst.id, AcademicPeriod.session_id == sess.id).first() if sess else None
            lecturer = db.query(User).filter(User.email == "lecturer@meridian.edu").first()

            if fec and not db.query(Department).filter(Department.institution_id == inst.id, Department.code == "CYB").first():
                cyb_dept = Department(institution_id=inst.id, faculty_id=fec.id, name="Cybersecurity & Software Systems", code="CYB")
                db.add(cyb_dept)
                db.flush()
                cyb_prog = Programme(
                    institution_id=inst.id,
                    department_id=cyb_dept.id,
                    name="B.Sc. Cybersecurity Engineering",
                    code="BSCY",
                    degree_type="B.Sc.",
                    duration_years=4,
                    min_credits_graduation=120,
                )
                db.add(cyb_prog)
                db.flush()
                cyb_course = Course(
                    institution_id=inst.id,
                    department_id=cyb_dept.id,
                    programme_id=cyb_prog.id,
                    code="CYB201",
                    title="Network Defense & Incident Response",
                    credit_units=4.0,
                    level="200",
                    lecturer_user_id=lecturer.id if lecturer else None,
                )
                db.add(cyb_course)
                db.flush()
                stu2 = Student(
                    institution_id=inst.id,
                    student_number="MIU/2024/00891",
                    full_name="Liam Chen",
                    email="liam.chen@meridian.edu",
                    faculty_id=fec.id,
                    department_id=cyb_dept.id,
                    programme_id=cyb_prog.id,
                    current_level="200",
                    admission_year=2024,
                )
                db.add(stu2)
                db.flush()
                if sess and p1:
                    g, gp, rem = evaluate_score(88.0, DEFAULT_GLOBAL_4_SCALE)
                    db.add(
                        AcademicResult(
                            institution_id=inst.id,
                            student_id=stu2.id,
                            course_id=cyb_course.id,
                            session_id=sess.id,
                            period_id=p1.id,
                            ca_score=28.0,
                            exam_score=60.0,
                            total_score=88.0,
                            grade=g,
                            grade_point=gp,
                            credit_units=4.0,
                            remark=rem,
                            status="published",
                            published_at=datetime.now(timezone.utc),
                        )
                    )

            if not db.query(Faculty).filter(Faculty.institution_id == inst.id, Faculty.code == "FBE").first():
                fbe = Faculty(institution_id=inst.id, name="Faculty of Business & Economics", code="FBE")
                db.add(fbe)
                db.flush()
                eco_dept = Department(institution_id=inst.id, faculty_id=fbe.id, name="Economics & Quantitative Finance", code="ECO")
                db.add(eco_dept)
                db.flush()
                eco_prog = Programme(
                    institution_id=inst.id,
                    department_id=eco_dept.id,
                    name="B.Sc. Economics & Finance",
                    code="BSEF",
                    degree_type="B.Sc.",
                    duration_years=4,
                    min_credits_graduation=120,
                )
                db.add(eco_prog)
                db.flush()
                eco_course = Course(
                    institution_id=inst.id,
                    department_id=eco_dept.id,
                    programme_id=eco_prog.id,
                    code="ECO302",
                    title="International Macroeconomics",
                    credit_units=3.0,
                    level="300",
                    lecturer_user_id=lecturer.id if lecturer else None,
                )
                db.add(eco_course)
                db.flush()
                stu3 = Student(
                    institution_id=inst.id,
                    student_number="MIU/2023/00540",
                    full_name="Sofia Martinez",
                    email="sofia.martinez@meridian.edu",
                    faculty_id=fbe.id,
                    department_id=eco_dept.id,
                    programme_id=eco_prog.id,
                    current_level="300",
                    admission_year=2023,
                )
                db.add(stu3)
                db.flush()
                if sess and p1:
                    g, gp, rem = evaluate_score(91.0, DEFAULT_GLOBAL_4_SCALE)
                    db.add(
                        AcademicResult(
                            institution_id=inst.id,
                            student_id=stu3.id,
                            course_id=eco_course.id,
                            session_id=sess.id,
                            period_id=p1.id,
                            ca_score=29.0,
                            exam_score=62.0,
                            total_score=91.0,
                            grade=g,
                            grade_point=gp,
                            credit_units=3.0,
                            remark=rem,
                            status="published",
                            published_at=datetime.now(timezone.utc),
                        )
                    )

        # 4. Sample Secondary School (demonstrating School Sections -> Streams -> Classes -> Subjects -> Term Standings)
        sec_admin = db.query(User).filter(User.email == "principal@royalcrest.edu").first()
        if not sec_admin:
            sec_admin = User(
                email="principal@royalcrest.edu",
                password_hash=hash_password("Principal123!"),
                full_name="Mrs. Grace Adeyemi",
                role="institution_admin",
            )
            db.add(sec_admin)
            db.flush()

        sec_inst = db.query(Institution).filter(Institution.slug == "royal-crest-secondary-school").first()
        if not sec_inst:
            sec_inst = Institution(
                name="Royal Crest Secondary School",
                slug="royal-crest-secondary-school",
                category="Secondary School",
                country="Nigeria",
                state_region="Lagos",
                city="Lagos",
                address="14 Victoria Crest Avenue, Ikoyi, Lagos",
                official_email="registry@royalcrest.edu",
                phone="+234 803 555 0190",
                accreditation_number="NG-SEC-44102",
                rep_name="Mrs. Grace Adeyemi",
                rep_designation="Principal",
                status="approved",
                approved_by=super_admin.id,
                approved_at=datetime.now(timezone.utc),
                currency="NGN",
            )
            db.add(sec_inst)
            db.flush()
            db.add(InstitutionMembership(user_id=sec_admin.id, institution_id=sec_inst.id, role="institution_admin", permissions_json=["*"]))
            s_kid, s_pub, s_priv = generate_ed25519_keypair()
            db.add(InstitutionSigningKey(institution_id=sec_inst.id, key_id=s_kid, public_key_pem=s_pub, encrypted_private_key=s_priv))
            db.add(GradingScheme(institution_id=sec_inst.id, name="Secondary Standard Scale", scale_type="gpa_4", max_point=4.0, pass_mark=50.0, rules_json=DEFAULT_GLOBAL_4_SCALE, is_default=True))

            sr_sec = Faculty(institution_id=sec_inst.id, name="Senior Secondary Section", code="SSS")
            jr_sec = Faculty(institution_id=sec_inst.id, name="Junior Secondary Section", code="JSS")
            db.add_all([sr_sec, jr_sec])
            db.flush()

            sci_stream = Department(institution_id=sec_inst.id, faculty_id=sr_sec.id, name="Science Stream", code="SCI")
            arts_stream = Department(institution_id=sec_inst.id, faculty_id=sr_sec.id, name="Humanities & Arts Stream", code="ART")
            gen_stream = Department(institution_id=sec_inst.id, faculty_id=jr_sec.id, name="General Junior Stream", code="JGEN")
            db.add_all([sci_stream, arts_stream, gen_stream])
            db.flush()

            sec_sess = AcademicSession(institution_id=sec_inst.id, name="2025/2026", is_current=True)
            db.add(sec_sess)
            db.flush()
            t1 = AcademicPeriod(institution_id=sec_inst.id, session_id=sec_sess.id, name="First Term", period_type="term", order_index=1, is_current=True)
            t2 = AcademicPeriod(institution_id=sec_inst.id, session_id=sec_sess.id, name="Second Term", period_type="term", order_index=2, is_current=False)
            t3 = AcademicPeriod(institution_id=sec_inst.id, session_id=sec_sess.id, name="Third Term", period_type="term", order_index=3, is_current=False)
            db.add_all([t1, t2, t3])
            db.flush()

            mth = Course(institution_id=sec_inst.id, department_id=sci_stream.id, code="MTH201", title="Further Mathematics", credit_units=1.0, level="SS 2")
            phy = Course(institution_id=sec_inst.id, department_id=sci_stream.id, code="PHY201", title="Physics", credit_units=1.0, level="SS 2")
            db.add_all([mth, phy])
            db.flush()

            ss_stu = Student(
                institution_id=sec_inst.id,
                student_number="RCSS/2024/104",
                full_name="Toluwalase Ogunleye",
                email="tolu.ogunleye@royalcrest.edu",
                faculty_id=sr_sec.id,
                department_id=sci_stream.id,
                current_level="SS 2",
                admission_year=2024,
            )
            db.add(ss_stu)
            db.flush()
            for subj, ca, ex in [(mth, 34.0, 59.0), (phy, 31.0, 56.0)]:
                tot = ca + ex
                g, gp, rem = evaluate_score(tot, DEFAULT_GLOBAL_4_SCALE)
                db.add(
                    AcademicResult(
                        institution_id=sec_inst.id,
                        student_id=ss_stu.id,
                        course_id=subj.id,
                        session_id=sec_sess.id,
                        period_id=t1.id,
                        ca_score=ca,
                        exam_score=ex,
                        total_score=tot,
                        grade=g,
                        grade_point=gp,
                        credit_units=1.0,
                        remark=rem,
                        status="published",
                        published_at=datetime.now(timezone.utc),
                    )
                )

        # Ensure Exam Officer, scoped Lecturer assignments, and live workflow stages exist on Meridian International University
        if inst:
            if inst.currency != "GBP":
                inst.currency = "GBP"
            eo_uni = db.query(User).filter(User.email == "examofficer@meridian.edu").first()
            if not eo_uni:
                eo_uni = User(
                    email="examofficer@meridian.edu",
                    password_hash=hash_password("ExamOfficer123!"),
                    full_name="Dr. Victor Halley",
                    role="exam_officer",
                )
                db.add(eo_uni)
                db.flush()
            if not db.query(InstitutionMembership).filter(
                InstitutionMembership.user_id == eo_uni.id, InstitutionMembership.institution_id == inst.id
            ).first():
                db.add(InstitutionMembership(user_id=eo_uni.id, institution_id=inst.id, role="exam_officer"))

            econ_lec = db.query(User).filter(User.email == "econ.lecturer@meridian.edu").first()
            if not econ_lec:
                econ_lec = User(
                    email="econ.lecturer@meridian.edu",
                    password_hash=hash_password("Lecturer123!"),
                    full_name="Dr. Hannah Brooks",
                    role="lecturer",
                )
                db.add(econ_lec)
                db.flush()
                db.add(InstitutionMembership(user_id=econ_lec.id, institution_id=inst.id, role="lecturer"))

            # Scope ECO302 to Economics lecturer so CS lecturer only sees Engineering/CS courses
            eco_crs = db.query(Course).filter(Course.institution_id == inst.id, Course.code == "ECO302").first()
            if eco_crs and eco_crs.lecturer_user_id != econ_lec.id:
                eco_crs.lecturer_user_id = econ_lec.id

            # Ensure Second Semester exists with 1 submitted score (for Exam Officer) and 1 draft score (for Lecturer)
            sess_uni = db.query(AcademicSession).filter(AcademicSession.institution_id == inst.id, AcademicSession.name == "2025/2026").first()
            if sess_uni:
                p2 = db.query(AcademicPeriod).filter(AcademicPeriod.session_id == sess_uni.id, AcademicPeriod.name == "Second Semester").first()
                if not p2:
                    p2 = AcademicPeriod(
                        institution_id=inst.id,
                        session_id=sess_uni.id,
                        name="Second Semester",
                        period_type="semester",
                        order_index=2,
                        is_current=False,
                    )
                    db.add(p2)
                    db.flush()
                amara = db.query(Student).filter(Student.institution_id == inst.id, Student.student_number == "MIU/2023/00412").first()
                csc301 = db.query(Course).filter(Course.institution_id == inst.id, Course.code == "CSC301").first()
                csc305 = db.query(Course).filter(Course.institution_id == inst.id, Course.code == "CSC305").first()
                if amara and csc301 and not db.query(AcademicResult).filter(
                    AcademicResult.student_id == amara.id, AcademicResult.course_id == csc301.id, AcademicResult.period_id == p2.id
                ).first():
                    g, gp, rem = evaluate_score(86.0, DEFAULT_GLOBAL_4_SCALE)
                    db.add(
                        AcademicResult(
                            institution_id=inst.id,
                            student_id=amara.id,
                            course_id=csc301.id,
                            session_id=sess_uni.id,
                            period_id=p2.id,
                            ca_score=26.0,
                            exam_score=60.0,
                            total_score=86.0,
                            grade=g,
                            grade_point=gp,
                            credit_units=csc301.credit_units,
                            remark=rem,
                            status="submitted",
                        )
                    )
                if amara and csc305 and not db.query(AcademicResult).filter(
                    AcademicResult.student_id == amara.id, AcademicResult.course_id == csc305.id, AcademicResult.period_id == p2.id
                ).first():
                    g, gp, rem = evaluate_score(79.0, DEFAULT_GLOBAL_4_SCALE)
                    db.add(
                        AcademicResult(
                            institution_id=inst.id,
                            student_id=amara.id,
                            course_id=csc305.id,
                            session_id=sess_uni.id,
                            period_id=p2.id,
                            ca_score=24.0,
                            exam_score=55.0,
                            total_score=79.0,
                            grade=g,
                            grade_point=gp,
                            credit_units=csc305.credit_units,
                            remark=rem,
                            status="draft",
                        )
                    )

        # Ensure Exam Officer & Subject Teacher exist on Royal Crest Secondary School
        if sec_inst:
            eo_sec = db.query(User).filter(User.email == "exams@royalcrest.edu").first()
            if not eo_sec:
                eo_sec = User(
                    email="exams@royalcrest.edu",
                    password_hash=hash_password("ExamOfficer123!"),
                    full_name="Mr. Segun Adeleke",
                    role="exam_officer",
                )
                db.add(eo_sec)
                db.flush()
                db.add(InstitutionMembership(user_id=eo_sec.id, institution_id=sec_inst.id, role="exam_officer"))

            sec_teacher = db.query(User).filter(User.email == "teacher@royalcrest.edu").first()
            if not sec_teacher:
                sec_teacher = User(
                    email="teacher@royalcrest.edu",
                    password_hash=hash_password("Lecturer123!"),
                    full_name="Mr. David Nwosu",
                    role="lecturer",
                )
                db.add(sec_teacher)
                db.flush()
                db.add(InstitutionMembership(user_id=sec_teacher.id, institution_id=sec_inst.id, role="lecturer"))
            mth_subj = db.query(Course).filter(Course.institution_id == sec_inst.id, Course.code == "MTH201").first()
            if mth_subj and not mth_subj.lecturer_user_id:
                mth_subj.lecturer_user_id = sec_teacher.id

        # 5. Sample Postgraduate University registering Amara with a DIFFERENT institutional email (ready to test Claim & Link!)
        pg_inst = db.query(Institution).filter(Institution.slug == "cambridge-institute-advanced-studies").first()
        if not pg_inst:
            pg_inst = Institution(
                name="Cambridge Institute of Advanced Studies",
                slug="cambridge-institute-advanced-studies",
                category="University",
                country="United Kingdom",
                state_region="East of England",
                city="Cambridge",
                address="8 Trinity Lane, Cambridge",
                official_email="graduate.registry@cambridge-ias.ac.uk",
                phone="+44 1223 555 0140",
                accreditation_number="UK-PG-77210",
                rep_name="Prof. Alistair Finch",
                rep_designation="Dean of Postgraduate Studies",
                status="approved",
                approved_by=super_admin.id,
                approved_at=datetime.now(timezone.utc),
                currency="GBP",
            )
            db.add(pg_inst)
            db.flush()
            db.add(InstitutionMembership(user_id=inst_admin.id, institution_id=pg_inst.id, role="registrar"))
            p_kid, p_pub, p_priv = generate_ed25519_keypair()
            db.add(InstitutionSigningKey(institution_id=pg_inst.id, key_id=p_kid, public_key_pem=p_pub, encrypted_private_key=p_priv))
            db.add(GradingScheme(institution_id=pg_inst.id, name="Postgraduate 4.0 Scale", scale_type="gpa_4", max_point=4.0, pass_mark=50.0, rules_json=DEFAULT_GLOBAL_4_SCALE, is_default=True))

            pg_fac = Faculty(institution_id=pg_inst.id, name="School of Artificial Intelligence", code="SAI")
            db.add(pg_fac)
            db.flush()
            pg_dept = Department(institution_id=pg_inst.id, faculty_id=pg_fac.id, name="Machine Intelligence & Robotics", code="MIR")
            db.add(pg_dept)
            db.flush()
            pg_prog = Programme(
                institution_id=pg_inst.id,
                department_id=pg_dept.id,
                name="M.Sc. Artificial Intelligence",
                code="MSAI",
                degree_type="M.Sc.",
                duration_years=1,
                min_credits_graduation=60,
            )
            db.add(pg_prog)
            db.flush()
            pg_sess = AcademicSession(institution_id=pg_inst.id, name="2027/2028", is_current=True)
            db.add(pg_sess)
            db.flush()
            pg_p1 = AcademicPeriod(institution_id=pg_inst.id, session_id=pg_sess.id, name="Michaelmas Semester", period_type="semester", order_index=1, is_current=True)
            db.add(pg_p1)
            db.flush()
            pg_crs = Course(institution_id=pg_inst.id, department_id=pg_dept.id, programme_id=pg_prog.id, code="MAI701", title="Deep Learning & Foundation Models", credit_units=6.0, level="Postgraduate")
            db.add(pg_crs)
            db.flush()

            # Registered by graduate school using a brand-new .ac.uk email (user_id=None until student claims it!)
            pg_stu = Student(
                institution_id=pg_inst.id,
                user_id=None,
                student_number="CIAS/MSC/2027/019",
                full_name="Amara Okafor",
                email="amara.okafor@cambridge-ias.ac.uk",
                faculty_id=pg_fac.id,
                department_id=pg_dept.id,
                programme_id=pg_prog.id,
                current_level="Postgraduate",
                admission_year=2027,
            )
            db.add(pg_stu)
            db.flush()
            g, gp, rem = evaluate_score(94.0, DEFAULT_GLOBAL_4_SCALE)
            db.add(
                AcademicResult(
                    institution_id=pg_inst.id,
                    student_id=pg_stu.id,
                    course_id=pg_crs.id,
                    session_id=pg_sess.id,
                    period_id=pg_p1.id,
                    ca_score=30.0,
                    exam_score=64.0,
                    total_score=94.0,
                    grade=g,
                    grade_point=gp,
                    credit_units=6.0,
                    remark=rem,
                    status="published",
                    published_at=datetime.now(timezone.utc),
                )
            )

        db.commit()
        print("EDUVAULT development seed completed successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
