from dataclasses import dataclass

_DIGIT_TRANSLATION = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
    "01234567890123456789",
)


class InvalidStudentNumberError(ValueError):
    """Raised when a submitted student number fails format validation."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class ParsedStudentNumber:
    """Normalized student ID with extracted entry year and last two digits."""

    student_number: str
    entry_year: int
    last_two_digits: int


def normalize_digits(raw: str) -> str:
    """Convert Persian/Arabic-Indic numerals to ASCII digits and strip whitespace."""
    return raw.strip().translate(_DIGIT_TRANSLATION)


def parse_entry_year(student_number: str) -> int:
    """Extract comparable numeric entry year from the student number prefix.

    Lower numeric values represent older cohorts:
    - ``380..499`` -> Solar Hijri ``1380..1499`` (e.g., ``401...`` -> ``1401``)
    - ``080..099`` -> Solar Hijri ``1380..1399`` (e.g., ``099...`` -> ``1399``)
    - ``85..99`` (2-digit legacy 90s prefix like ``99123456``) -> ``1385..1399``
    - Any other 3-digit prefix -> integer value of the first 3 digits directly.
    """
    if len(student_number) < 3 or not student_number.isdigit():
        raise InvalidStudentNumberError(
            "invalid_format",
            "Student number must contain at least 3 ASCII digits.",
        )

    prefix3 = int(student_number[:3])
    prefix2 = int(student_number[:2])

    if 380 <= prefix3 <= 499:
        return 1000 + prefix3
    if 80 <= prefix3 <= 99:
        return 1300 + prefix3
    if 85 <= prefix2 <= 99:
        return 1300 + prefix2
    return prefix3


def parse_student_number(
    raw: str,
    *,
    min_length: int = 6,
    max_length: int = 15,
) -> ParsedStudentNumber:
    """Validate and parse a raw student number string."""
    normalized = normalize_digits(raw)
    if not normalized or not (normalized.isascii() and normalized.isdigit()):
        raise InvalidStudentNumberError(
            "not_digits",
            "Student number must contain digits only.",
        )
    if not (min_length <= len(normalized) <= max_length):
        raise InvalidStudentNumberError(
            "invalid_length",
            f"Student number length must be between {min_length} and {max_length} digits.",
        )

    entry_year = parse_entry_year(normalized)
    last_two_digits = int(normalized[-2:])
    return ParsedStudentNumber(
        student_number=normalized,
        entry_year=entry_year,
        last_two_digits=last_two_digits,
    )


def circular_distance(a: int, b: int) -> int:
    """Compute circular distance on the 00..99 ring (e.g. 99 to 00 is 1)."""
    diff = abs(a - b) % 100
    return min(diff, 100 - diff)
