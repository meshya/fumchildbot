import pytest

from fumchild.services.student_id import (
    InvalidStudentNumberError,
    circular_distance,
    normalize_digits,
    parse_entry_year,
    parse_student_number,
)


def test_normalize_persian_and_arabic_digits() -> None:
    assert normalize_digits(" ۴۰۲۱۲۳۴۵۶ ") == "402123456"
    assert normalize_digits("٤٠٣١٢٣٩٩") == "40312399"


@pytest.mark.parametrize(
    ("student_number", "expected_year"),
    [
        ("40012345", 1400),
        ("40112345", 1401),
        ("40212345", 1402),
        ("40512345", 1405),
        ("39912345", 1399),
        ("09912345", 1399),
        ("99123456", 1399),
        ("98123456", 1398),
        ("10112345", 101),
    ],
)
def test_parse_entry_year_ordering(student_number: str, expected_year: int) -> None:
    assert parse_entry_year(student_number) == expected_year


def test_legacy_cohort_older_than_modern_cohort() -> None:
    assert parse_entry_year("99123456") < parse_entry_year("40012345")
    assert parse_entry_year("39912345") < parse_entry_year("40012345")
    assert parse_entry_year("40112345") < parse_entry_year("40212345")


def test_parse_student_number_extracts_last_two_digits() -> None:
    parsed = parse_student_number("۴۰۳۱۲۳۰۰")
    assert parsed.student_number == "40312300"
    assert parsed.entry_year == 1403
    assert parsed.last_two_digits == 0

    parsed_99 = parse_student_number("40112399")
    assert parsed_99.last_two_digits == 99


@pytest.mark.parametrize("bad_input", ["", "abc", "401-1234", "40112", "4" * 20])
def test_parse_student_number_rejects_invalid(bad_input: str) -> None:
    with pytest.raises(InvalidStudentNumberError):
        parse_student_number(bad_input, min_length=6, max_length=15)


def test_circular_distance_wraparound() -> None:
    assert circular_distance(0, 99) == 1
    assert circular_distance(0, 97) == 3
    assert circular_distance(0, 99) < circular_distance(0, 97)
    assert circular_distance(99, 0) == 1
    assert circular_distance(5, 96) == 9
    assert circular_distance(0, 50) == 50
    assert circular_distance(42, 42) == 0
