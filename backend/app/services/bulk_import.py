import csv
import io
from typing import Any
from openpyxl import load_workbook


def parse_tabular_file(filename: str, content: bytes) -> list[dict[str, Any]]:
    """Parse CSV or XLSX upload into a list of normalized lowercase-key dicts."""
    lower = filename.lower()
    rows: list[dict[str, Any]] = []
    if lower.endswith(".xlsx"):
        wb = load_workbook(filename=io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers = [str(h or "").strip().lower().replace(" ", "_") for h in next(it, [])]
        for raw_row in it:
            if not any(cell is not None and str(cell).strip() != "" for cell in raw_row):
                continue
            row_dict = {headers[i]: (raw_row[i] if i < len(raw_row) else None) for i in range(len(headers)) if headers[i]}
            rows.append(row_dict)
    else:
        text = content.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for raw in reader:
            cleaned = {
                str(k or "").strip().lower().replace(" ", "_"): (v.strip() if isinstance(v, str) else v)
                for k, v in raw.items()
                if k
            }
            if any(val for val in cleaned.values()):
                rows.append(cleaned)
    return rows


def validate_student_import_rows(
    rows: list[dict[str, Any]],
    existing_numbers: set[str],
) -> dict[str, Any]:
    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_numbers: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        student_number = str(row.get("student_number") or row.get("matric_number") or row.get("id") or "").strip()
        full_name = str(row.get("full_name") or row.get("name") or "").strip()
        email = str(row.get("email") or "").strip().lower()
        row_errors: list[str] = []

        if not student_number:
            row_errors.append("Missing student_number")
        elif student_number in existing_numbers:
            row_errors.append(f"Duplicate in database: {student_number}")
        elif student_number in seen_numbers:
            row_errors.append(f"Duplicate in uploaded file: {student_number}")

        if not full_name:
            row_errors.append("Missing full_name")
        if not email or "@" not in email:
            row_errors.append("Invalid or missing email")

        if row_errors:
            errors.append({"row": idx, "student_number": student_number, "errors": row_errors})
        else:
            seen_numbers.add(student_number)
            valid_rows.append(
                {
                    "student_number": student_number,
                    "full_name": full_name,
                    "email": email,
                    "current_level": str(row.get("current_level") or row.get("level") or row.get("class") or "100"),
                    "admission_year": int(row.get("admission_year") or 2025),
                    "gender": str(row.get("gender") or "") or None,
                    "faculty_code": str(row.get("faculty_code") or row.get("faculty") or row.get("section_code") or "").strip().upper() or None,
                    "department_code": str(row.get("department_code") or row.get("department") or row.get("stream_code") or "").strip().upper() or None,
                    "programme_code": str(row.get("programme_code") or row.get("programme") or "").strip().upper() or None,
                }
            )

    return {
        "total_rows": len(rows),
        "valid_count": len(valid_rows),
        "error_count": len(errors),
        "valid_rows": valid_rows,
        "errors": errors,
    }
