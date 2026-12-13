from typing import Any

DEFAULT_GLOBAL_4_SCALE: dict[str, Any] = {
    "bands": [
        {"min": 90, "max": 100, "grade": "A", "point": 4.0, "remark": "Distinction"},
        {"min": 80, "max": 89.99, "grade": "A-", "point": 3.7, "remark": "Excellent"},
        {"min": 75, "max": 79.99, "grade": "B+", "point": 3.3, "remark": "Very Good"},
        {"min": 70, "max": 74.99, "grade": "B", "point": 3.0, "remark": "Good"},
        {"min": 60, "max": 69.99, "grade": "C", "point": 2.0, "remark": "Satisfactory"},
        {"min": 50, "max": 59.99, "grade": "D", "point": 1.0, "remark": "Pass"},
        {"min": 0, "max": 49.99, "grade": "F", "point": 0.0, "remark": "Fail"},
    ],
    "classifications": [
        {"min_cgpa": 3.7, "label": "First Class / Summa Cum Laude"},
        {"min_cgpa": 3.3, "label": "Second Class Upper / Magna Cum Laude"},
        {"min_cgpa": 2.7, "label": "Second Class Lower / Cum Laude"},
        {"min_cgpa": 2.0, "label": "Pass / Good Standing"},
        {"min_cgpa": 0.0, "label": "Academic Probation"},
    ],
    "repeat_policy": "highest",
}


def evaluate_score(
    total_score: float,
    rules_json: dict[str, Any] | None = None,
    special_status: str | None = None,
) -> tuple[str, float, str]:
    """Return (grade, grade_point, remark) using institution-configured rules."""
    if special_status:
        code = special_status.upper()
        labels = {
            "INC": ("INC", 0.0, "Incomplete"),
            "W": ("W", 0.0, "Withdrawn"),
            "DEF": ("DEF", 0.0, "Deferred"),
            "RESIT": ("RESIT", 0.0, "Resit Required"),
        }
        if code in labels:
            return labels[code]

    rules = rules_json if rules_json and rules_json.get("bands") else DEFAULT_GLOBAL_4_SCALE
    bands = sorted(rules["bands"], key=lambda b: float(b["min"]), reverse=True)
    clamped = max(0.0, min(100.0, float(total_score)))
    for band in bands:
        if float(band["min"]) <= clamped <= float(band["max"]) + 0.01:
            return str(band["grade"]), float(band["point"]), str(band.get("remark", ""))
    last = bands[-1]
    return str(last["grade"]), float(last["point"]), str(last.get("remark", "Fail"))


def calculate_gpa(
    results: list[dict[str, Any]],
    repeat_policy: str = "highest",
) -> dict[str, Any]:
    """Calculate GPA/CGPA honoring special statuses (W/INC/DEF excluded) and repeat policy."""
    # Group by course_id to apply repeat policy if multiple attempts exist
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in results:
        if row.get("special_status") in {"W", "INC", "DEF"}:
            continue
        cid = str(row.get("course_id", id(row)))
        grouped.setdefault(cid, []).append(row)

    effective_rows: list[dict[str, Any]] = []
    for _cid, attempts in grouped.items():
        if len(attempts) == 1:
            effective_rows.append(attempts[0])
        elif repeat_policy == "latest":
            effective_rows.append(attempts[-1])
        elif repeat_policy == "average":
            avg_gp = sum(float(a["grade_point"]) for a in attempts) / len(attempts)
            merged = dict(attempts[-1])
            merged["grade_point"] = avg_gp
            effective_rows.append(merged)
        else:  # highest
            effective_rows.append(max(attempts, key=lambda a: float(a["grade_point"])))

    total_units = sum(float(r["credit_units"]) for r in effective_rows)
    total_points = sum(float(r["credit_units"]) * float(r["grade_point"]) for r in effective_rows)
    gpa = round(total_points / total_units, 2) if total_units > 0 else 0.0
    return {
        "total_credit_units": round(total_units, 2),
        "total_grade_points": round(total_points, 2),
        "gpa": gpa,
        "courses_counted": len(effective_rows),
    }


def classify_standing(cgpa: float, rules_json: dict[str, Any] | None = None) -> str:
    rules = rules_json if rules_json and rules_json.get("classifications") else DEFAULT_GLOBAL_4_SCALE
    classes = sorted(rules["classifications"], key=lambda c: float(c["min_cgpa"]), reverse=True)
    for item in classes:
        if cgpa >= float(item["min_cgpa"]):
            return str(item["label"])
    return "Academic Standing Pending"
