"""
accounts/validators.py
ACT-RMS Student ID validators for the four supported programs.
"""

import re
from django.core.exceptions import ValidationError


def validate_student_id(value):
    """
    Format: NNN/PROGRAM-BX/YYYY

    Valid programs:
      BSC-CS  — Bachelor of Science in Computer Science
      BSC-BA  — Bachelor of Business Administration
      MSC-CS  — Master of Science in Computer Science
      MSC-BA  — Master of Business Administration

    Examples:
      001/BSC-CS-B1/2022
      041/BSC-BA-B2/2023
      007/MSC-CS-B1/2024
    """
    pattern = r"^\d{3}/(BSC-CS|BSC-BA|MSC-CS|MSC-BA)-B[1-9]\d?/\d{4}$"
    if not re.match(pattern, value):
        raise ValidationError(
            "Student ID must follow ACT format: NNN/PROGRAM-BX/YYYY\n"
            "Valid programs: BSC-CS, BSC-BA, MSC-CS, MSC-BA\n"
            "Example: 001/BSC-CS-B1/2022"
        )
    year = int(value.split("/")[-1])
    from django.utils import timezone
    current_year = timezone.now().year
    if year < 2015 or year > current_year + 1:
        raise ValidationError(
            f"Year in Student ID must be between 2015 and {current_year + 1}."
        )


def get_program_type_from_id(student_id: str) -> str | None:
    """Return 'bsc_cs', 'bsc_ba', 'msc_cs', 'msc_ba', or None."""
    if not student_id:
        return None
    parts = student_id.split("/")
    if len(parts) < 2:
        return None
    prog = parts[1]
    if prog.startswith("BSC-CS"):
        return "bsc_cs"
    if prog.startswith("BSC-BA"):
        return "bsc_ba"
    if prog.startswith("MSC-CS"):
        return "msc_cs"
    if prog.startswith("MSC-BA"):
        return "msc_ba"
    return None


def get_department_code_from_id(student_id: str) -> str | None:
    """Return 'CS' or 'BA' from a Student ID."""
    prog = get_program_type_from_id(student_id)
    if prog in ("bsc_cs", "msc_cs"):
        return "CS"
    if prog in ("bsc_ba", "msc_ba"):
        return "BA"
    return None