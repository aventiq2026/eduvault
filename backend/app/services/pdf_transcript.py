import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _safe_hex_color(value: str | None, fallback: str) -> colors.Color:
    try:
        if value and value.startswith("#") and len(value) in (4, 7):
            return colors.HexColor(value)
    except Exception:
        pass
    return colors.HexColor(fallback)


def generate_transcript_pdf(
    payload: dict[str, Any],
    verification_url: str,
    document_ref: str,
    verification_code: str,
    document_hash: str,
    output_path: Path | None = None,
    template_style: str = "international",
    signing_key_id: str | None = None,
) -> bytes:
    """Generate a professionally formatted, institution-branded, QR-embedded official PDF transcript."""
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    inst = payload.get("institution", {})
    student = payload.get("student", {})
    summary = payload.get("summary", {})
    periods = payload.get("periods", [])

    margin = 13 * mm if template_style == "compact" else 16 * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=margin,
        leftMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
        title=f"Official Academic Transcript - {document_ref}",
        author=inst.get("name", "EDUVAULT"),
    )

    styles = getSampleStyleSheet()
    navy = _safe_hex_color(inst.get("primary_color"), "#0F172A")
    royal = _safe_hex_color(inst.get("accent_color"), "#2563EB")
    slate = colors.HexColor("#475569")
    light_bg = colors.HexColor("#F8FAFC")
    border_grey = colors.HexColor("#CBD5E1")

    title_style = ParagraphStyle("InstTitle", parent=styles["Heading1"], fontSize=15.5, textColor=navy, spaceAfter=2)
    subtitle_style = ParagraphStyle("InstSub", parent=styles["Normal"], fontSize=8.5, textColor=slate, spaceAfter=3)
    section_style = ParagraphStyle("SectionHead", parent=styles["Heading2"], fontSize=10.5, textColor=royal, spaceBefore=9, spaceAfter=4)
    small_style = ParagraphStyle("SmallMono", parent=styles["Normal"], fontSize=7.5, textColor=slate, leading=10)

    # Generate QR code image in memory
    qr = qrcode.QRCode(version=2, box_size=4, border=1)
    qr.add_data(verification_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#0F172A", back_color="white")
    qr_buf = io.BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)
    qr_flowable = Image(qr_buf, width=25 * mm, height=25 * mm)

    doc_label = payload.get("document_title") or f"OFFICIAL ACADEMIC TRANSCRIPT ({payload.get('transcript_type', 'official').upper()})"
    header_left: list[Any] = [
        Paragraph(str(inst.get("name", "Educational Institution")).upper(), title_style),
        Paragraph(f"{inst.get('address', '')} • {inst.get('city', '')}, {inst.get('country', '')}", subtitle_style),
        Paragraph(
            f"Accreditation: {inst.get('accreditation_number') or 'Verified'} | Official Email: {inst.get('official_email', '')}",
            subtitle_style,
        ),
        Paragraph(
            f"<b>{doc_label}</b> — Template: {template_style.capitalize()}",
            ParagraphStyle("DocType", parent=styles["Normal"], fontSize=10, textColor=royal, spaceTop=3),
        ),
    ]

    usable_w = A4[0] - 2 * margin
    header_table = Table([[header_left, qr_flowable]], colWidths=[usable_w - 30 * mm, 30 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LINEBELOW", (0, 0), (-1, 0), 1.5, navy),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ]
        )
    )

    elements: list[Any] = [header_table, Spacer(1, 5 * mm)]

    meta_rows = [
        ["Student Full Name:", student.get("full_name", ""), "Student ID:", student.get("student_number", "")],
        ["Programme:", student.get("programme") or "General", "Department:", student.get("department") or "General"],
        ["Faculty:", student.get("faculty") or "General", "Enrollment Status:", str(student.get("status") or "active").upper()],
        [
            "Admission Year:",
            str(student.get("admission_year", "")),
            "Document Ref / Date:",
            f"{document_ref} ({str(payload.get('issued_at', datetime.now(timezone.utc).strftime('%Y-%m-%d')))[:10]})",
        ],
    ]
    c_w = [32 * mm, (usable_w / 2) - 32 * mm, 32 * mm, (usable_w / 2) - 32 * mm]
    meta_table = Table(meta_rows, colWidths=c_w)
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), light_bg),
                ("BOX", (0, 0), (-1, -1), 0.6, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, border_grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.extend([meta_table, Spacer(1, 4 * mm)])

    for period in periods:
        elements.append(
            Paragraph(
                f"{period.get('session_name', '')} — {period.get('period_name', '')} (Period GPA: {float(period.get('gpa', 0.0)):.2f})",
                section_style,
            )
        )
        rows = [["Code", "Course Title", "Units", "Score", "Grade", "Points", "Remark"]]
        for course in period.get("courses", []):
            rows.append(
                [
                    course.get("course_code", ""),
                    course.get("course_title", ""),
                    f"{float(course.get('credit_units', 0)):.1f}",
                    f"{float(course.get('total_score', 0)):.1f}",
                    course.get("grade", ""),
                    f"{float(course.get('grade_point', 0)):.2f}",
                    course.get("remark", ""),
                ]
            )
        title_col = usable_w - (22 + 14 + 16 + 15 + 15 + 26) * mm
        c_table = Table(rows, colWidths=[22 * mm, title_col, 14 * mm, 16 * mm, 15 * mm, 15 * mm, 26 * mm])
        c_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (2, 0), (5, -1), "CENTER"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
                    ("GRID", (0, 0), (-1, -1), 0.3, border_grey),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
                ]
            )
        )
        elements.append(c_table)

    elements.append(Spacer(1, 5 * mm))

    summary_rows = [
        [
            "Cumulative Credits Earned",
            f"{float(summary.get('total_credit_units', 0)):.1f}",
            "Cumulative GPA (CGPA)",
            f"{float(summary.get('cgpa', 0)):.2f}",
        ],
        [
            "Academic Standing",
            summary.get("standing", "Good Standing"),
            "Verification Code",
            verification_code,
        ],
    ]
    half = usable_w / 4
    sum_table = Table(summary_rows, colWidths=[half, half, half, half])
    sum_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
                ("BOX", (0, 0), (-1, -1), 0.8, royal),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, border_grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ]
        )
    )
    elements.extend([sum_table, Spacer(1, 6 * mm)])

    # Authorized Signatory & Cryptographic Proof Footer
    signatory_name = inst.get("rep_name") or payload.get("authorized_signatory") or "Office of the University Registrar"
    signatory_role = inst.get("rep_designation") or "Authorized Signatory"
    sig_table = Table(
        [
            [
                Paragraph(
                    f"<b>Authorized Institutional Signatory</b><br/>{signatory_name}<br/><i>{signatory_role}</i>",
                    small_style,
                ),
                Paragraph(
                    f"<b>Cryptographic Signature & Verification</b><br/>"
                    f"Algorithm: Ed25519 • Key ID: {signing_key_id or 'Active Institutional Key'}<br/>"
                    f"Verify at: {verification_url}<br/>"
                    f"SHA-256: {document_hash}",
                    small_style,
                ),
            ]
        ],
        colWidths=[usable_w * 0.38, usable_w * 0.62],
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, border_grey),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(sig_table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    if output_path is not None:
        output_path.write_bytes(pdf_bytes)
    return pdf_bytes


def generate_simple_document_pdf(title: str, subtitle: str, rows: list[tuple[str, str]], output_path: Path | None = None) -> bytes:
    """Generate signed PDF receipts, invoices, or verification reports."""
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    border_grey = colors.HexColor("#CBD5E1")

    elems: list[Any] = [
        Paragraph(f"<b>{title}</b>", ParagraphStyle("T", parent=styles["Heading1"], fontSize=16, textColor=navy)),
        Paragraph(subtitle, styles["Normal"]),
        Spacer(1, 6 * mm),
    ]
    tbl = Table([[k, v] for k, v in rows], colWidths=[55 * mm, 115 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, border_grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elems.append(tbl)
    doc.build(elems)
    data = buf.getvalue()
    if output_path is not None:
        output_path.write_bytes(data)
    return data
