"""
accounts/validators.py
Custom validators for ACT-specific formats.
"""

import re
from django.core.exceptions import ValidationError


def validate_student_id(value):
    """
    ACT Student ID format: NNN/PROGRAM-BATCH/YEAR
    Examples:
        001/BSC-B1/2022
        041/BSC-B2/2023
        007/MSC-B1/2024
        003/PHD-B1/2021
    """
    pattern = r"^\d{3}/(BSC|MSC|PHD)-B[1-9]\d?/\d{4}$"
    if not re.match(pattern, value):
        raise ValidationError(
            "Student ID must follow ACT format: "
            "NNN/PROGRAM-BX/YYYY (e.g. 001/BSC-B1/2022). "
            "Valid programs: BSC, MSC, PHD."
        )

    # Validate year is reasonable
    year = int(value.split("/")[-1])
    from django.utils import timezone
    current_year = timezone.now().year
    if year < 2015 or year > current_year + 1:
        raise ValidationError(
            f"Year in Student ID must be between 2015 and {current_year + 1}."
        )